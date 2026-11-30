import json
import os
import re
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from rfp_architect.cli import doctor_payload
from rfp_architect.pipeline import analyze_workspace
from rfp_architect.workspace import init_workspace


def make_agentic_ai_callable() -> tuple[dict[str, int], object]:
    state = {"slide_calls": 0}

    def payload_text(payload: dict[str, object]) -> str:
        documents = payload.get("documents", [])
        if not isinstance(documents, list):
            return ""
        parts = []
        for item in documents:
            if not isinstance(item, dict):
                continue
            parts.append(str(item.get("evidence_excerpt") or ""))
        return "\n".join(parts)

    def sentence_match(text: str, pattern: str, fallback: str) -> str:
        match = re.search(pattern, text, flags=re.IGNORECASE)
        if not match:
            return fallback
        sentence = match.group(0).strip()
        return sentence[:1].upper() + sentence[1:]

    def build_requirements(text: str) -> list[dict[str, str]]:
        lowered = text.lower()
        requirements: list[dict[str, str]] = []

        def add(kind: str, category: str, sentence: str, source_excerpt: str | None = None) -> None:
            requirements.append(
                {
                    "kind": kind,
                    "category": category,
                    "text": sentence,
                    "source_excerpt": source_excerpt or sentence,
                }
            )

        if any(token in lowered for token in ("target-state", "target state", "architecture", "solution shape", "landscape")):
            add("explicit", "architecture", sentence_match(text, r"[^.\n]*target-state[^.\n]*|[^.\n]*architecture[^.\n]*", "The vendor must provide a target-state solution architecture."))
        if any(token in lowered for token in ("integrate", "integration", "api", "erp", "crm", "pms", "finance")):
            if all(token in lowered for token in ("pms", "crm", "finance")):
                add("explicit", "integration", "The solution must integrate with PMS, CRM, and finance systems.")
            else:
                add("explicit", "integration", sentence_match(text, r"[^.\n]*(integrat[^.\n]*|api[^.\n]*|erp[^.\n]*|crm[^.\n]*)", "The solution should integrate with the client's ERP and CRM platforms through available APIs."))
        if any(token in lowered for token in ("role-based access control", "audit logging", "security", "auditability")):
            add("explicit", "security", sentence_match(text, r"[^.\n]*(role-based[^.\n]*|audit[^.\n]*|security[^.\n]*)", "The proposed platform must support role-based access control and audit logging."))
        if any(token in lowered for token in ("dependency map", "dependencies", "sequencing", "workstream")):
            add("explicit", "dependency", sentence_match(text, r"[^.\n]*(dependency[^.\n]*|sequencing[^.\n]*)", "We require a clear dependency map across systems, workstreams, and delivery milestones."))
        if any(token in lowered for token in ("phased", "roadmap", "milestone", "deployment approach", "transition plan")):
            add("explicit", "delivery", sentence_match(text, r"[^.\n]*(phased[^.\n]*|roadmap[^.\n]*|milestone[^.\n]*|transition[^.\n]*)", "The vendor must provide a phased transition plan."))
        if any(token in lowered for token in ("governance", "decision-making", "team collaboration", "training")):
            add("explicit", "governance", sentence_match(text, r"[^.\n]*(governance[^.\n]*|decision-making[^.\n]*|team collaboration[^.\n]*|training[^.\n]*)", "The vendor should describe governance, decision-making, and team collaboration during delivery."))
        if any(token in lowered for token in ("migration", "cutover", "current data", "current-state")):
            add("explicit", "migration", sentence_match(text, r"[^.\n]*(migration[^.\n]*|cutover[^.\n]*|current[^.\n]*data[^.\n]*)", "The solution should support migration of current data sets."))
        if any(token in lowered for token in ("emphasis", "operational resilience", "future acquisitions", "24x7", "multi-property")):
            add(
                "implied",
                "architecture",
                sentence_match(text, r"[^.\n]*(emphasis[^.\n]*|resilience[^.\n]*|future acquisitions[^.\n]*|24x7[^.\n]*|multi-property[^.\n]*)", "Operational resilience and future acquisitions need a scalable multi-property architecture."),
            )
        return requirements

    def build_assumptions(text: str) -> list[dict[str, str]]:
        lowered = text.lower()
        assumptions = []

        def add(statement: str, reasoning: str) -> None:
            assumptions.append({"statement": statement, "reasoning": reasoning})

        if any(token in lowered for token in ("integrate", "integration", "api", "erp", "crm", "pms", "finance")):
            add("Required third-party systems, APIs, and interfaces are available, documented, and accessible for integration.", "The response can only commit to the described integration approach if the referenced platforms expose the necessary interfaces and access methods.")
            add("Client SMEs will confirm current-state interfaces and data ownership before solution design is finalized.", "Integration scope and migration sequencing depend on validated source-system responsibilities.")
        if any(token in lowered for token in ("security", "audit", "role-based", "identity", "auditability")):
            add("Client security, identity, and access requirements will be confirmed in enough detail to validate the final control design.", "The proposal can describe a security approach now, but detailed implementation depends on confirmed policies, access patterns, and approval processes.")
        if any(token in lowered for token in ("migration", "cutover", "current data", "current-state")):
            add("The client will provide current-state documentation, data extracts, and access to knowledgeable SMEs needed to validate migration scope and transition planning.", "Migration design depends on understanding the current-state estate, data condition, and operational dependencies before delivery commitments can be finalized.")
        if any(token in lowered for token in ("phased", "roadmap", "milestone", "dependency", "transition")):
            add("Client stakeholders will provide timely access to SMEs, decisions, and supporting information needed to shape the phased delivery plan.", "A realistic delivery roadmap depends on validating scope, dependencies, and sequencing with the people who own the current estate and target priorities.")
        if any(token in lowered for token in ("reporting", "analytics", "dashboard", "kpi")):
            add("Client reporting definitions, KPI ownership, and source-system data mappings will be confirmed before finalizing the reporting design.", "Reporting commitments depend on agreeing which measures matter, where source data lives, and how business definitions should be interpreted.")
        if any(token in lowered for token in ("24x7", "24/7", "availability", "resilience", "future acquisitions", "multi-property", "geographies")):
            add("Service volumes, availability targets, regional constraints, and recovery expectations will be confirmed before the non-functional design is finalized.", "The proposal can describe the operating shape, but resilient architecture decisions depend on agreed non-functional targets and scale assumptions.")
            add("Availability, recovery, and rollout expectations will be agreed before final architecture commitments are locked.", "Resilience and acquisition-readiness require confirmed non-functional expectations.")
        if any(token in lowered for token in ("modern", "better guest experience", "scale with us", "over time")):
            add("The client will confirm the target operating outcomes, priority user journeys, and success measures during early discovery.", "High-level aspiration language needs clarification before detailed scope, architecture depth, and delivery commitments can be finalized.")
        add("Required environments, connectivity paths, and test-data arrangements will be made available in line with the delivery plan.", "Solution validation and integration delivery depend on timely access to the right environments, network routes, and representative test data.")
        add("Acceptance criteria, scope boundaries, and sign-off responsibilities will be agreed during early discovery and design.", "Delivery commitments are safer when completion conditions and approval responsibilities are explicit rather than inferred from high-level RFP wording.")
        if any(token in lowered for token in ("support", "operations", "training", "service desk")):
            add("The future support model, service levels, and client operational ownership split will be confirmed before transition planning is locked.", "Training, operations, and 24x7 service expectations affect handover scope, run-book design, and post-go-live responsibilities.")
        add("The final hosting and deployment model will be confirmed during discovery and aligned to client standards.", "The documents analyzed in this run do not define enough hosting detail to lock the solution to one runtime pattern without introducing avoidable delivery risk.")
        return assumptions

    def build_storyline(current: dict[str, object]) -> list[dict[str, str]]:
        implications = current.get("response_implications", []) if isinstance(current, dict) else []
        lead = "how we will address the client concerns and response value"
        if isinstance(implications, list) and implications:
            lead = str(implications[0])
        return [
            {"title": "Executive Summary", "purpose": f"Lead with {lead.lower()}.", "priority": "primary"},
            {"title": "Solution Response", "purpose": "Show how we will address the client requirements and concerns.", "priority": "primary"},
            {"title": "Delivery Confidence", "purpose": "Show how we will deliver, govern, and de-risk the work.", "priority": "supporting"},
        ]

    def build_slides(current: dict[str, object], stage: str, feedback: str, lowered_text: str) -> list[dict[str, object]]:
        requirements = current.get("requirements", []) if isinstance(current, dict) else []
        implied_requirements = current.get("implied_requirements", []) if isinstance(current, dict) else []
        categories = {item.get("category") for item in requirements if isinstance(item, dict)}
        implied_text = " ".join(str(item.get("text") or "") for item in implied_requirements if isinstance(item, dict)).lower()
        slides = [
            {
                "title": "Executive Summary",
                "message": "Our approach addresses the client concerns with a vendor-led response plan and proposal value.",
                "bullets": [
                    "We will deliver a resilient platform foundation for current operations and future acquisitions" if "acquisition" in implied_text or "resilience" in implied_text else "We will deliver an outcome-led response to the client priorities",
                    "Our approach integrates core platforms and addresses the main client concern areas" if "integration" in categories else "Our approach pairs clear response structure with proposal-safe assumptions",
                ],
                "visual": None,
            }
        ]
        if any(token in lowered_text for token in ("modern", "better guest experience", "scale with us", "over time")):
            slides.append({
                "title": "Discovery and Clarification Plan",
                "message": "We will start with discovery to clarify the vague client asks before locking solution commitments.",
                "bullets": [
                    "We will clarify target outcomes, priority journeys, and success measures with the client team",
                    "Our approach turns high-level aspirations into scoped architecture and delivery decisions",
                ],
                "visual": None,
            })
        if "architecture" in categories or "acquisition" in implied_text or "resilience" in implied_text:
            title = "Acquisition-Ready Solution Architecture" if stage == "revision" or "acquisition" in feedback.lower() or "resilience" in feedback.lower() else "Proposed Solution Architecture"
            slides.append({
                "title": title,
                "message": "We will address resilience and growth through a scalable architecture approach." if "acquisition" in title.lower() else "We will deliver the recommended target-state solution shape.",
                "bullets": [
                    "We will use regional platform services to isolate property onboarding from core redesign" if "acquisition" in title.lower() else "We will deliver a target-state platform architecture aligned to the client priorities",
                    "Our approach uses shared integration and security layers to reduce acquisition lead time" if "acquisition" in title.lower() else "Our approach uses reusable building blocks to support scalability and resilience",
                ],
                "visual": "architecture diagram",
            })
        if "integration" in categories:
            slides.append({"title": "Integration Approach", "message": "We will address the integration requirement through a controlled cross-platform design.", "bullets": ["We will integrate PMS, CRM, finance, and surrounding platforms through a governed interface layer" if any(token in lowered_text for token in ["pms", "finance"]) else "We will integrate the client estate through a governed interface layer"], "visual": "integration diagram"})
        if "security" in categories:
            slides.append({"title": "Security and Controls", "message": "We will address auditability and control concerns through explicit security design.", "bullets": ["We will implement role-based access control, auditability, and governance checkpoints"], "visual": "heat map"})
        if "dependency" in categories:
            slides.append({"title": "Dependencies and Sequencing", "message": "We will manage the dependencies that shape delivery and sequencing decisions.", "bullets": ["We will manage cross-system dependencies and readiness sequencing"], "visual": "dependency map"})
        if "delivery" in categories:
            slides.append({"title": "Delivery Roadmap", "message": "We will address delivery risk through a phased implementation approach.", "bullets": ["We will deliver a phased transition plan with clear milestones and dependencies"], "visual": "roadmap"})
        if "governance" in categories:
            slides.append({"title": "Governance and Delivery Model", "message": "We will keep delivery on track through clear governance and collaboration.", "bullets": ["We will run governance, training, and team collaboration with explicit decision ownership"], "visual": None})
        return slides

    def build_visual_strategy(current: dict[str, object], lowered_text: str) -> dict[str, object]:
        slides = current.get("slides", []) if isinstance(current, dict) else []
        response_implications = current.get("response_implications", []) if isinstance(current, dict) else []
        slide_visuals = []
        supplemental = []
        themes = [str(item) for item in response_implications] if isinstance(response_implications, list) else []
        for slide in slides:
            if not isinstance(slide, dict):
                continue
            title = str(slide.get("title") or "")
            visual = slide.get("visual")
            if title == "Executive Summary":
                slide_visuals.append({"title": title, "visual": "None", "rationale": "Keep the opening slide message-led."})
            elif visual:
                slide_visuals.append({"title": title, "visual": str(visual), "rationale": "Use a fit-for-purpose visual rather than a generic picture."})
            else:
                slide_visuals.append({"title": title, "visual": "None", "rationale": "Narrative-only slide."})
        if any(token in lowered_text for token in ("resilience", "future acquisitions", "multi-property")):
            supplemental.append({"title": "Capability Growth Map", "visual": "capability map", "purpose": "Show how the platform supports expansion and property onboarding.", "filename_hint": "capability-growth-map"})
        if any(token in lowered_text for token in ("governance", "team collaboration", "decision-making")):
            supplemental.append({"title": "Operating Model View", "visual": "operating model view", "purpose": "Show delivery governance and ownership structure.", "filename_hint": "operating-model-view"})
        if any(token in lowered_text for token in ("integration", "api", "erp", "crm", "pms", "finance")):
            supplemental.append({"title": "Interface Sequence", "visual": "sequence diagram", "purpose": "Show cross-system interaction for a key operational flow.", "filename_hint": "interface-sequence"})
        return {"slide_visuals": slide_visuals, "supplemental_diagrams": supplemental, "visual_themes": themes}

    def mermaid_for_visual(title: str, visual: str) -> str:
        visual = visual.lower()
        if "sequence" in visual:
            body = "sequenceDiagram\n  participant User\n  participant Platform\n  participant Core\n  User->>Platform: Submit request\n  Platform->>Core: Orchestrate processing\n  Core-->>Platform: Return outcome\n  Platform-->>User: Confirm response"
        elif "capability map" in visual:
            body = "mindmap\n  root((Growth Platform))\n    Onboarding\n    Shared Services\n    Resilience\n    Reporting"
        elif "operating model" in visual or "responsibility" in visual:
            body = "flowchart LR\n  Steer[Steering Group] --> PMO[Programme Office]\n  PMO --> Workstreams[Delivery Workstreams]\n  Workstreams --> Operations[Client Operations]"
        elif "dependency" in visual:
            body = "flowchart TD\n  Scope[Scope confirmation] --> Design[Target-state design]\n  Design --> Integration[Interface alignment]\n  Integration --> Build[Build and configuration]\n  Build --> Cutover[Cutover readiness]"
        elif "roadmap" in visual or "transition" in visual:
            body = "gantt\n  title Delivery Roadmap\n  dateFormat YYYY-MM-DD\n  section Discovery\n  Confirm scope and assumptions :done, a1, 2027-01-01, 14d\n  section Delivery\n  Build and validate solution :a2, after a1, 28d"
        elif "heat map" in visual:
            body = "flowchart LR\n  Access[Access Controls] --> Audit[Auditability]\n  Audit --> Governance[Governance]\n  Governance --> Review[Review Cadence]"
        else:
            body = "flowchart LR\n  Channels[Client Channels] --> Integration[Shared Integration Layer]\n  Integration --> Core[Core Platform Services]\n  Core --> Data[(Operational Data)]"
        return f"# {title}\n\n```mermaid\n{body}\n```\n"

    def build_coverage(current: dict[str, object]) -> list[dict[str, str]]:
        requirements = [item for item in current.get("requirements", []) if isinstance(item, dict)]
        slides = [item for item in current.get("slides", []) if isinstance(item, dict)]
        rows = []
        for index, requirement in enumerate(requirements, start=1):
            category = str(requirement.get("category") or "general")
            evidence = "No mapped slide"
            status = "not covered"
            for slide_number, slide in enumerate(slides, start=1):
                title = str(slide.get("title") or "").lower()
                if category in title or (category == "architecture" and "solution architecture" in title) or (category == "delivery" and "roadmap" in title) or (category == "governance" and "governance" in title) or (category == "integration" and "integration" in title) or (category == "security" and "security" in title) or (category == "dependency" and "dependenc" in title):
                    evidence = f"Slide {slide_number}"
                    status = "covered"
                    break
            rows.append({"req_id": f"REQ-{index:03d}", "requirement": str(requirement.get("text") or ""), "category": category, "status": status, "evidence": evidence})
        return rows

    def fake_ai(payload: dict[str, object]) -> dict[str, object]:
        task = payload["task"]
        current = payload.get("current", {}) if isinstance(payload.get("current"), dict) else {}
        text = payload_text(payload)
        lowered = text.lower()
        if task == "requirements_analyst":
            requirements = build_requirements(text)
            ambiguities = ["No explicit NFR targets were supplied."] if any(token in lowered for token in ("resilience", "24x7", "future acquisitions")) else []
            if any(token in lowered for token in ("modern", "better guest experience", "scale with us", "over time")):
                ambiguities.append("The client goals are stated at a high level and need discovery-based clarification before detailed commitments are credible.")
            return {"requirements": requirements, "themes": sorted({item["category"] for item in requirements}), "ambiguities": ambiguities}
        if task == "implied_requirements_analyst":
            implied_requirements = []
            if any(token in lowered for token in ("emphasis", "resilience", "future acquisitions", "24x7")):
                implied_requirements.append({"category": "architecture", "text": "Operational resilience and future acquisitions need a scalable multi-property architecture.", "source_excerpt": "Client wording emphasizes resilience and future growth."})
            if any(token in lowered for token in ("auditability", "audit", "role-based")):
                implied_requirements.append({"category": "security", "text": "The response should make control, auditability, and governance visibly credible.", "source_excerpt": "Client wording highlights auditability and access control."})
            implications = []
            if implied_requirements:
                implications.append("Make the hidden client concerns explicit in the response storyline and slide content.")
            return {"implied_requirements": implied_requirements, "response_implications": implications}
        if task == "assumptions_guardian":
            return {"assumptions": build_assumptions(text)}
        if task == "storyboard_architect":
            return {"storyline": build_storyline(current), "narrative_summary": "Lead with client priorities, then show solution fit and delivery confidence."}
        if task == "slide_strategist":
            state["slide_calls"] += 1
            return {"slides": build_slides(current, str(payload.get("stage") or "initial"), str(payload.get("feedback") or ""), lowered), "notes": ["Slide draft generated."]}
        if task == "visual_strategist":
            return build_visual_strategy(current, lowered)
        if task == "diagram_architect":
            visual_strategy = current.get("visual_strategy", {}) if isinstance(current, dict) else {}
            slide_visuals = visual_strategy.get("slide_visuals", []) if isinstance(visual_strategy, dict) else []
            supplemental = visual_strategy.get("supplemental_diagrams", []) if isinstance(visual_strategy, dict) else []
            slides = []
            for item in slide_visuals:
                if not isinstance(item, dict):
                    continue
                slides.append({"title": str(item.get("title") or ""), "visual": None if str(item.get("visual") or "").lower() == "none" else item.get("visual")})
            diagram_specs = []
            for item in [*slide_visuals, *supplemental]:
                if not isinstance(item, dict):
                    continue
                title = str(item.get("title") or "").strip()
                visual = str(item.get("visual") or "").strip()
                if not title or not visual or visual.lower() == "none":
                    continue
                filename_hint = str(item.get("filename_hint") or "").strip()
                if not filename_hint:
                    if visual == "architecture diagram":
                        filename_hint = "acquisition-ready-architecture" if "acquisition-ready" in title.lower() else "target-architecture"
                    elif visual == "integration diagram":
                        filename_hint = "integration-view"
                    elif visual == "roadmap":
                        filename_hint = "delivery-roadmap"
                    elif visual == "dependency map":
                        filename_hint = "dependency-map"
                    else:
                        filename_hint = title.lower().replace(" ", "-")
                diagram_specs.append({"filename": f"{filename_hint}.md", "title": title, "visual": visual, "content": mermaid_for_visual(title, visual)})
            return {"slides": slides, "diagram_specs": diagram_specs}
        if task == "coverage_mapper":
            return {"coverage_rows": build_coverage(current)}
        if task == "response_red_team":
            slide_titles = " ".join(str(item.get("title") or "") for item in current.get("slides", []) if isinstance(item, dict)).lower()
            if ("future acquisitions" in lowered or "resilience" in lowered) and "acquisition-ready" not in slide_titles:
                return {"issues": [{"severity": "warning", "title": "Client emphasis underplayed", "detail": "The architecture slide should say explicitly that it supports future acquisitions and resilient operations."}], "revision_required": True, "revision_brief": "Strengthen the architecture slide around acquisitions and resilience."}
            return {"issues": [], "revision_required": False, "revision_brief": ""}
        if task == "red_flag_auditor":
            documents = payload.get("documents", [])
            if isinstance(documents, list) and any(isinstance(item, dict) and item.get("status") != "extracted" for item in documents):
                return {"red_flags": [{"severity": "blocking", "title": "MarkItDown extraction gap", "detail": "A binary document was not extracted and the proposal should not be trusted yet."}]}
            flags = []
            if any(token in lowered for token in ("modern", "better guest experience", "scale with us", "over time")):
                flags.append({"severity": "warning", "title": "Ambiguity remains high", "detail": "The client material stays high-level, so discovery and clarification are still needed before detailed commitments should be trusted."})
            if any(token in lowered for token in ("resilience", "24x7", "future acquisitions")):
                flags.append({"severity": "warning", "title": "NFR targets pending", "detail": "Availability and recovery targets still need confirmation."})
            return {"red_flags": flags}
        if task == "workflow_conductor":
            return {
                "stage": "ready_for_human_review",
                "missing_passes": [],
                "next_artifact": "outputs/slide-pack.md",
                "ready": True,
            }
        raise AssertionError(f"Unexpected task: {task}")

    return state, fake_ai


def analyze_with_fake_ai(workspace: Path, title: str) -> tuple[object, dict[str, int]]:
    state, fake_ai = make_agentic_ai_callable()
    return analyze_workspace(workspace, title=title, ai_callable=fake_ai), state


class PipelineTests(unittest.TestCase):
    def test_doctor_reports_agentic_readiness_fields(self) -> None:
        payload = doctor_payload()

        self.assertIn("markitdown_available", payload)
        self.assertIn("ai_command_configured", payload)
        self.assertIn("agentic_runtime_ready", payload)
        self.assertIn("markitdown-local", payload["extraction_support_modes"])
        self.assertIn("native-text", payload["extraction_support_modes"])
        self.assertIn("sidecar-text", payload["extraction_support_modes"])
        self.assertTrue({".pdf", ".docx", ".xlsx", ".pptx", ".jpg", ".png", ".epub", ".msg", ".xml", ".zip"}.issubset(set(payload["markitdown_supported_suffixes"])))
        self.assertNotIn(".eml", payload["markitdown_supported_suffixes"])
        self.assertNotIn(".odt", payload["markitdown_supported_suffixes"])

    def test_init_workspace_creates_structure(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            workspace = Path(tmp) / "client-rfp"

            init_workspace(workspace)

            self.assertTrue((workspace / "inputs" / "raw").is_dir())
            self.assertTrue((workspace / "outputs").is_dir())
            self.assertTrue((workspace / "config" / "project.yaml").exists())

    def test_analyze_writes_core_outputs(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            workspace = Path(tmp) / "client-rfp"
            init_workspace(workspace)
            sample = workspace / "inputs" / "raw" / "rfp.txt"
            sample.write_text(
                """
                The vendor must provide a target-state solution architecture.
                The solution should integrate with the client's ERP and CRM platforms through available APIs.
                The proposed platform must support role-based access control and audit logging.
                We require a phased delivery roadmap and clear implementation dependencies.
                The response will be delivered as a presentation.
                """.strip(),
                encoding="utf-8",
            )

            result, _ = analyze_with_fake_ai(workspace, title="Sample Client RFP")

            self.assertTrue(result.requirements_path.exists())
            self.assertTrue(result.assumptions_path.exists())
            self.assertTrue(result.slide_pack_path.exists())
            self.assertTrue(result.visual_plan_path.exists())
            self.assertTrue(result.traceability_path.exists())
            self.assertTrue(result.coverage_matrix_path.exists())
            self.assertTrue(result.specialist_sequence_path.exists())
            self.assertTrue(result.red_flags_path.exists())

            assumptions_text = result.assumptions_path.read_text(encoding="utf-8")
            self.assertIn("Assumption:", assumptions_text)
            self.assertIn("Reasoning:", assumptions_text)
            self.assertTrue("APIs" in assumptions_text or "interfaces" in assumptions_text)

            slides_text = result.slide_pack_path.read_text(encoding="utf-8")
            self.assertIn("Slide 1", slides_text)
            self.assertIn("Visual:", slides_text)
            self.assertIn("architecture", slides_text.lower())

            visual_text = result.visual_plan_path.read_text(encoding="utf-8")
            self.assertIn("integration diagram", visual_text.lower())
            self.assertIn("roadmap", visual_text.lower())

            coverage_text = result.coverage_matrix_path.read_text(encoding="utf-8").lower()
            self.assertIn("coverage matrix", coverage_text)
            self.assertIn("covered", coverage_text)
            self.assertIn("slide 3", coverage_text)

            specialist_text = result.specialist_sequence_path.read_text(encoding="utf-8").lower()
            self.assertIn("specialist pass sequence", specialist_text)
            self.assertIn("requirements analyst", specialist_text)
            self.assertIn("response red team", specialist_text)

            red_flags_text = result.red_flags_path.read_text(encoding="utf-8").lower()
            self.assertIn("red-flag report", red_flags_text)
            self.assertIn("no blocking red flags", red_flags_text)

    def test_analyze_uses_sidecar_text_for_binary_documents(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            workspace = Path(tmp) / "client-rfp"
            init_workspace(workspace)
            binary_file = workspace / "inputs" / "raw" / "architecture.pdf"
            binary_file.write_bytes(b"%PDF-1.4 placeholder")
            sidecar = workspace / "inputs" / "raw" / "architecture.pdf.txt"
            sidecar.write_text(
                "The vendor must provide a dependency map and a target-state architecture.",
                encoding="utf-8",
            )

            result, _ = analyze_with_fake_ai(workspace, title="Sidecar Test")

            extracted = json.loads((workspace / "working" / "extracted" / "documents.json").read_text(encoding="utf-8"))
            self.assertEqual(extracted[0]["extraction_method"], "sidecar-text")
            self.assertIn("dependency map", result.slide_pack_path.read_text(encoding="utf-8").lower())

    def test_analyze_persists_markitdown_artifacts(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            workspace = Path(tmp) / "client-rfp"
            init_workspace(workspace)
            binary_file = workspace / "inputs" / "raw" / "solution.pdf"
            binary_file.write_bytes(b"%PDF-1.4 placeholder")

            with mock.patch("rfp_architect.pipeline.MarkItDownExtractor.available", new_callable=mock.PropertyMock, return_value=True):
                with mock.patch(
                    "rfp_architect.pipeline.MarkItDownExtractor.extract",
                    return_value={
                        "markdown": "# Requirements\nThe vendor must provide an integration landscape.",
                        "document_json": {
                            "backend": "markitdown",
                            "title": "Requirements",
                            "text_preview": "The vendor must provide an integration landscape.",
                            "conversion_api": "convert_local",
                            "markdown_char_count": 64,
                        },
                    },
                ):
                    analyze_with_fake_ai(workspace, title="MarkItDown Test")

            extracted = json.loads((workspace / "working" / "extracted" / "documents.json").read_text(encoding="utf-8"))
            self.assertEqual(extracted[0]["extraction_method"], "markitdown")
            artifact_path = extracted[0].get("artifact_path")
            structured_artifact_path = extracted[0].get("structured_artifact_path")
            self.assertTrue(artifact_path)
            self.assertTrue(structured_artifact_path)
            self.assertTrue(Path(artifact_path).exists())
            self.assertTrue(Path(structured_artifact_path).exists())
            self.assertIn("integration landscape", Path(artifact_path).read_text(encoding="utf-8").lower())
            structured_text = Path(structured_artifact_path).read_text(encoding="utf-8").lower()
            self.assertIn("markitdown", structured_text)
            self.assertIn("text_preview", structured_text)
            self.assertIn("convert_local", structured_text)
            self.assertIn("markdown_char_count", structured_text)

    @unittest.skipUnless(hasattr(os, "symlink"), "symlinks are not available on this platform")
    def test_analyze_blocks_files_resolving_outside_raw_root(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            workspace = Path(tmp) / "client-rfp"
            init_workspace(workspace)
            outside_file = Path(tmp) / "outside.pdf"
            outside_file.write_bytes(b"%PDF-1.4 outside")
            symlink_path = workspace / "inputs" / "raw" / "outside-link.pdf"
            symlink_path.symlink_to(outside_file)

            result, _ = analyze_with_fake_ai(workspace, title="Path Guard Test")

            extracted = json.loads((workspace / "working" / "extracted" / "documents.json").read_text(encoding="utf-8"))
            self.assertEqual(extracted[0]["extraction_method"], "path-guard")
            self.assertIn("outside inputs/raw", extracted[0]["content"].lower())

            red_flags_text = result.red_flags_path.read_text(encoding="utf-8").lower()
            self.assertIn("markitdown extraction gap", red_flags_text)

    def test_analyze_adds_security_slide(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            workspace = Path(tmp) / "client-rfp"
            init_workspace(workspace)
            sample = workspace / "inputs" / "raw" / "rfp.txt"
            sample.write_text(
                """
                The proposed platform must support role-based access control and audit logging.
                """.strip(),
                encoding="utf-8",
            )

            result, _ = analyze_with_fake_ai(workspace, title="Security Test")

            slides_text = result.slide_pack_path.read_text(encoding="utf-8")
            self.assertIn("Security and Controls", slides_text)
            self.assertIn("role-based access control", slides_text.lower())

    def test_analyze_adds_access_assumption(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            workspace = Path(tmp) / "client-rfp"
            init_workspace(workspace)
            sample = workspace / "inputs" / "raw" / "rfp.txt"
            sample.write_text(
                """
                The vendor must design the target-state platform.
                The solution should support migration of current data sets.
                """.strip(),
                encoding="utf-8",
            )

            result, _ = analyze_with_fake_ai(workspace, title="Assumption Test")

            assumptions_text = result.assumptions_path.read_text(encoding="utf-8").lower()
            self.assertIn("client will provide", assumptions_text)
            self.assertIn("current-state", assumptions_text)

    def test_analyze_adds_dependency_visual(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            workspace = Path(tmp) / "client-rfp"
            init_workspace(workspace)
            sample = workspace / "inputs" / "raw" / "rfp.txt"
            sample.write_text(
                """
                We require a clear dependency map across systems, workstreams, and delivery milestones.
                """.strip(),
                encoding="utf-8",
            )

            result, _ = analyze_with_fake_ai(workspace, title="Dependency Visual Test")

            slide_text = result.slide_pack_path.read_text(encoding="utf-8").lower()
            self.assertIn("dependency map", slide_text)
            visual_text = result.visual_plan_path.read_text(encoding="utf-8").lower()
            self.assertIn("dependency map", visual_text)

    def test_analyze_adds_architecture_for_implied_needs(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            workspace = Path(tmp) / "client-rfp"
            init_workspace(workspace)
            sample = workspace / "inputs" / "raw" / "rfp.txt"
            sample.write_text(
                """
                The client places particular emphasis on operational resilience, auditability, and support for future acquisitions.
                The response should explain how the target-state platform enables rapid onboarding of new business units.
                The vendor must provide a phased transition plan.
                """.strip(),
                encoding="utf-8",
            )

            result, _ = analyze_with_fake_ai(workspace, title="Implied Requirement Test")

            requirements_text = result.requirements_path.read_text(encoding="utf-8").lower()
            self.assertIn("operational resilience", requirements_text)
            self.assertIn("implied", requirements_text)

            slides_text = result.slide_pack_path.read_text(encoding="utf-8").lower()
            self.assertIn("solution architecture", slides_text)
            self.assertIn("future acquisitions", slides_text)

    def test_analyze_adds_governance_slide(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            workspace = Path(tmp) / "client-rfp"
            init_workspace(workspace)
            sample = workspace / "inputs" / "raw" / "rfp.txt"
            sample.write_text(
                """
                The vendor should describe governance, decision-making, and team collaboration during delivery.
                """.strip(),
                encoding="utf-8",
            )

            result, _ = analyze_with_fake_ai(workspace, title="Governance Test")

            slides_text = result.slide_pack_path.read_text(encoding="utf-8")
            self.assertIn("Governance and Delivery Model", slides_text)
            self.assertIn("Visual: None", slides_text)

    def test_analyze_generates_richer_assumptions_for_complex_rfp(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            workspace = Path(tmp) / "client-rfp"
            init_workspace(workspace)
            sample = workspace / "inputs" / "raw" / "rfp.txt"
            sample.write_text(
                """
                The vendor must provide a target-state architecture for a multi-property platform.
                The solution should integrate with PMS, CRM, finance, and identity systems.
                The response must include data migration, reporting, security controls, training, and a phased deployment approach.
                The platform should support 24x7 operations across multiple geographies.
                """.strip(),
                encoding="utf-8",
            )

            result, _ = analyze_with_fake_ai(workspace, title="Complex Assumptions Test")

            assumptions_text = result.assumptions_path.read_text(encoding="utf-8").lower()
            self.assertGreaterEqual(assumptions_text.count("assumption:"), 7)
            self.assertIn("non-functional", assumptions_text)
            self.assertIn("service volumes", assumptions_text)
            self.assertIn("acceptance", assumptions_text)

    def test_analyze_writes_markdown_diagram_specs(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            workspace = Path(tmp) / "client-rfp"
            init_workspace(workspace)
            sample = workspace / "inputs" / "raw" / "rfp.txt"
            sample.write_text(
                """
                The vendor must provide a target-state solution architecture.
                The solution should integrate with the client's ERP and CRM platforms through available APIs.
                """.strip(),
                encoding="utf-8",
            )

            analyze_with_fake_ai(workspace, title="Diagram Markdown Test")

            diagrams_dir = workspace / "outputs" / "diagrams"
            self.assertTrue((diagrams_dir / "target-architecture.md").exists())
            self.assertTrue((diagrams_dir / "integration-view.md").exists())
            self.assertFalse(list(diagrams_dir.glob("*.mmd")))
            self.assertIn("```mermaid", (diagrams_dir / "target-architecture.md").read_text(encoding="utf-8").lower())

    def test_analyze_uses_agentic_outputs(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            workspace = Path(tmp) / "client-rfp"
            init_workspace(workspace)
            sample = workspace / "inputs" / "raw" / "rfp.txt"
            sample.write_text(
                """
                The client places particular emphasis on operational resilience and support for future acquisitions.
                The solution must integrate with PMS, CRM, and finance systems.
                """.strip(),
                encoding="utf-8",
            )
            state, fake_ai = make_agentic_ai_callable()

            result = analyze_workspace(workspace, title="Agentic Test", ai_callable=fake_ai)

            slides_text = result.slide_pack_path.read_text(encoding="utf-8")
            self.assertIn("Acquisition-Ready Solution Architecture", slides_text)
            self.assertIn("future acquisitions", slides_text.lower())
            self.assertGreaterEqual(state["slide_calls"], 2)

            requirements_text = result.requirements_path.read_text(encoding="utf-8").lower()
            self.assertIn("implied requirements", requirements_text)
            self.assertIn("operational resilience", requirements_text)

            diagram_text = (workspace / "outputs" / "diagrams" / "acquisition-ready-architecture.md").read_text(encoding="utf-8")
            self.assertIn("```mermaid", diagram_text)

            agentic_run = json.loads((workspace / "outputs" / "review" / "agentic-run.json").read_text(encoding="utf-8"))
            self.assertTrue(agentic_run["enabled"])
            self.assertEqual(agentic_run["workflow_stage"], "ready_for_human_review")
            self.assertIn("response_red_team", [step["task"] for step in agentic_run["steps"]])
            self.assertIn("implied_requirements_analyst", [step["task"] for step in agentic_run["steps"]])

    def test_analyze_writes_response_ready_slides(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            workspace = Path(tmp) / "client-rfp"
            init_workspace(workspace)
            sample = workspace / "inputs" / "raw" / "rfp.txt"
            sample.write_text(
                """
                The client places particular emphasis on operational resilience, auditability, and support for future acquisitions.
                The solution must integrate with PMS, CRM, and finance systems.
                """.strip(),
                encoding="utf-8",
            )

            result, _ = analyze_with_fake_ai(workspace, title="Vendor Response Ready Test")

            slides_text = result.slide_pack_path.read_text(encoding="utf-8")
            self.assertIn("We will", slides_text)
            self.assertIn("Our approach", slides_text)
            self.assertIn("address", slides_text.lower())
            self.assertIn("client concern", slides_text.lower())

    def test_analyze_handles_vague_inputs_safely(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            workspace = Path(tmp) / "client-rfp"
            init_workspace(workspace)
            sample = workspace / "inputs" / "raw" / "rfp.txt"
            sample.write_text(
                """
                We want a more modern platform and a better guest experience.
                Please propose an approach that can scale with us over time.
                """.strip(),
                encoding="utf-8",
            )

            result, _ = analyze_with_fake_ai(workspace, title="Vague Input Test")

            slides_text = result.slide_pack_path.read_text(encoding="utf-8").lower()
            self.assertIn("discovery", slides_text)
            self.assertIn("clarify", slides_text)
            self.assertNotIn("proposed solution architecture", slides_text)

            red_flags_text = result.red_flags_path.read_text(encoding="utf-8").lower()
            self.assertIn("ambigu", red_flags_text)
            self.assertIn("warning", red_flags_text)
            self.assertNotIn("blocking red flags:\n- requirement not covered", red_flags_text)

            agentic_run = json.loads(result.agentic_run_path.read_text(encoding="utf-8"))
            self.assertTrue(agentic_run.get("ambiguities"))

    def test_analyze_records_red_team_revisions(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            workspace = Path(tmp) / "client-rfp"
            init_workspace(workspace)
            sample = workspace / "inputs" / "raw" / "rfp.txt"
            sample.write_text(
                """
                The client places particular emphasis on operational resilience and support for future acquisitions.
                The solution must integrate with PMS, CRM, and finance systems.
                """.strip(),
                encoding="utf-8",
            )
            _, fake_ai = make_agentic_ai_callable()

            analyze_workspace(workspace, title="Agentic Review Test", ai_callable=fake_ai)

            agentic_run = json.loads((workspace / "outputs" / "review" / "agentic-run.json").read_text(encoding="utf-8"))
            revisions = [step for step in agentic_run["steps"] if step["task"] == "slide_strategist" and step.get("stage") == "revision"]
            self.assertEqual(len(revisions), 1)
            self.assertIn("Strengthen the architecture slide", revisions[0]["trigger"])

    def test_analyze_flags_placeholder_documents(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            workspace = Path(tmp) / "client-rfp"
            init_workspace(workspace)
            binary_file = workspace / "inputs" / "raw" / "unparsed.pdf"
            binary_file.write_bytes(b"%PDF-1.4 placeholder")

            result, _ = analyze_with_fake_ai(workspace, title="Red Flag Test")

            red_flags_text = result.red_flags_path.read_text(encoding="utf-8").lower()
            self.assertIn("blocking red flags", red_flags_text)
            self.assertIn("unparsed.pdf", red_flags_text)
            self.assertIn("markitdown extraction", red_flags_text)

    def test_agents_directory_contains_personas(self) -> None:
        agents_dir = Path(__file__).resolve().parent.parent / "agents"
        expected = {
            "rfp-architect.md",
            "requirements-analyst.md",
            "implied-requirements-analyst.md",
            "assumptions-guardian.md",
            "storyboard-architect.md",
            "slide-strategist.md",
            "visual-strategist.md",
            "diagram-architect.md",
            "response-red-team.md",
            "coverage-mapper.md",
            "workflow-conductor.md",
            "red-flag-auditor.md",
        }

        self.assertTrue(expected.issubset({path.name for path in agents_dir.glob('*.md')}))

    def test_agents_define_behavior_contracts(self) -> None:
        agents_dir = Path(__file__).resolve().parent.parent / "agents"
        expected_sections = {
            "rfp-architect.md": ["Mandatory operating sequence", "Output contract", "Quality gates"],
            "requirements-analyst.md": ["Inputs to review", "Output contract", "Quality gates"],
            "implied-requirements-analyst.md": ["Inputs to review", "Output contract", "Quality gates"],
            "assumptions-guardian.md": ["Required output style", "Output contract", "Quality gates"],
            "storyboard-architect.md": ["Inputs to review", "Output contract", "Quality gates"],
            "slide-strategist.md": ["Inputs to review", "Output contract", "Quality gates"],
            "visual-strategist.md": ["Inputs to review", "Output contract", "Quality gates"],
            "diagram-architect.md": ["Allowed visual types", "Output contract", "Quality gates"],
            "response-red-team.md": ["Inputs to review", "Output contract", "Quality gates"],
            "coverage-mapper.md": ["Inputs to review", "Output contract", "Quality gates"],
            "workflow-conductor.md": ["Inputs to review", "Output contract", "Quality gates"],
            "red-flag-auditor.md": ["Inputs to review", "Output contract", "Quality gates"],
        }

        for filename, markers in expected_sections.items():
            content = (agents_dir / filename).read_text(encoding="utf-8")
            for marker in markers:
                self.assertIn(marker, content, msg=f"{filename} missing {marker}")

    def test_agents_define_non_overlapping_boundaries(self) -> None:
        agents_dir = Path(__file__).resolve().parent.parent / "agents"
        boundary_markers = {
            "requirements-analyst.md": ["Leave implied or hidden asks to Implied Requirements Analyst"],
            "implied-requirements-analyst.md": ["explicit requirement already captured elsewhere", "contextual detail that should not become a requirement"],
            "storyboard-architect.md": ["leave bullet wording and visual choice to downstream specialists"],
            "slide-strategist.md": ["do not choose the diagram family"],
            "visual-strategist.md": ["Do not draft the actual diagram source"],
            "coverage-mapper.md": ["Do not rewrite slide content or invent new requirements in this pass."],
            "response-red-team.md": ["Do not re-extract requirements and do not act as the final go/no-go gate."],
            "red-flag-auditor.md": ["Do not rewrite content; this pass only judges readiness and flags blockers or warnings."],
        }

        for filename, markers in boundary_markers.items():
            content = (agents_dir / filename).read_text(encoding="utf-8")
            for marker in markers:
                self.assertIn(marker, content, msg=f"{filename} missing non-overlap marker {marker}")

    def test_analyze_keeps_content_only_slides(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            workspace = Path(tmp) / "client-rfp"
            init_workspace(workspace)
            sample = workspace / "inputs" / "raw" / "rfp.txt"
            sample.write_text(
                """
                The response should include an executive summary, proposal assumptions, and governance approach.
                The vendor should describe delivery methodology and team collaboration model.
                """.strip(),
                encoding="utf-8",
            )

            result, _ = analyze_with_fake_ai(workspace, title="Content Only Test")

            slides_text = result.slide_pack_path.read_text(encoding="utf-8")
            self.assertIn("Visual: None", slides_text)

    def test_analyze_requires_ai_command_or_callable(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            workspace = Path(tmp) / "client-rfp"
            init_workspace(workspace)
            sample = workspace / "inputs" / "raw" / "rfp.txt"
            sample.write_text("The vendor must provide a target-state solution architecture.", encoding="utf-8")

            with self.assertRaises(RuntimeError):
                analyze_workspace(workspace, title="AI Required Test")


if __name__ == "__main__":
    unittest.main()
