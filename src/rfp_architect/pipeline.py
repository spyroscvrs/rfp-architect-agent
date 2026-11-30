from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Iterable

from .architecture import (
    architecture_model_to_json,
    build_assumptions,
    build_coverage_rows,
    build_diagram_specs,
    build_slide_specs,
    load_architecture_model,
    render_assumptions_markdown,
    render_coverage_matrix_markdown,
    render_slide_pack_markdown,
    render_visual_plan_markdown,
    run_red_team_rewrite,
    save_architecture_model,
    write_diagram_artifacts,
)
from .extraction import (
    MarkItDownExtractor,
    extract_requirements,
    load_documents,
    read_text_document,
    write_extracted_artifacts,
)
from .models import (
    AnalysisResult,
    CATEGORY_DEFINITIONS,
    CoverageRow,
    DocumentRecord,
    LATER_PHASE_OUTPUT_ATTRS,
    MARKITDOWN_SUFFIXES,
    PHASE_METADATA,
    PHASE_SEQUENCE,
    PhaseRunResult,
    RedFlag,
    Requirement,
    SpecialistPass,
    TEXT_SUFFIXES,
)
from .workflow import (
    approve_current_phase,
    load_workflow_status,
    next_phase_after,
    save_workflow_status,
    workflow_next_steps,
    workflow_status_path_for,
)
from .workspace import output_paths_for_workspace, workspace_is_initialized


def analyze_workspace(workspace: Path, title: str | None = None) -> AnalysisResult:
    workspace = Path(workspace)
    if not workspace_is_initialized(workspace):
        raise RuntimeError(f"Run doctor {workspace} before analyze so the workspace is created in the doctor phase.")
    extracted_dir = workspace / "working" / "extracted"
    reset_later_phase_outputs(workspace)

    documents = load_documents(workspace / "inputs" / "raw")
    write_extracted_artifacts(documents, extracted_dir)
    requirements = extract_requirements(documents)
    specialist_passes = build_specialist_pass_sequence()
    red_flags = build_preparation_red_flags(documents, requirements)

    output_paths = output_paths_for_workspace(workspace)
    requirements_path = output_paths["requirements_path"]
    architecture_model_path = output_paths["architecture_model_path"]
    assumptions_path = output_paths["assumptions_path"]
    slide_pack_path = output_paths["slide_pack_path"]
    visual_plan_path = output_paths["visual_plan_path"]
    traceability_path = output_paths["traceability_path"]
    coverage_matrix_path = output_paths["coverage_matrix_path"]
    diagram_specs_path = output_paths["diagram_specs_path"]
    specialist_sequence_path = output_paths["specialist_sequence_path"]
    red_flags_path = output_paths["red_flags_path"]
    red_team_findings_path = output_paths["red_team_findings_path"]
    workflow_status_path = output_paths["workflow_status_path"]
    copilot_runbook_path = output_paths["copilot_runbook_path"]
    extraction_review_path = output_paths["extraction_review_path"]

    manifest_path = extracted_dir / "documents.json"
    manifest_path.write_text(json.dumps([document.public_dict() for document in documents], indent=2), encoding="utf-8")
    extraction_review_path.write_text(render_extraction_review(documents), encoding="utf-8")
    specialist_sequence_path.write_text(render_specialist_pass_sequence(specialist_passes), encoding="utf-8")
    red_flags_path.write_text(render_red_flags(red_flags), encoding="utf-8")
    workflow_status_path.write_text(
        json.dumps(
            build_workflow_status(
                title=title or workspace.name,
                workspace=workspace,
                documents=documents,
                requirements=requirements,
                red_flags=red_flags,
            ),
            indent=2,
        ),
        encoding="utf-8",
    )
    copilot_runbook_path.write_text(
        render_copilot_runbook(
            title=title or workspace.name,
            workspace=workspace,
            documents=documents,
            requirements=requirements,
            specialist_passes=specialist_passes,
        ),
        encoding="utf-8",
    )

    return AnalysisResult(
        workspace=workspace,
        requirements_path=requirements_path,
        architecture_model_path=architecture_model_path,
        assumptions_path=assumptions_path,
        slide_pack_path=slide_pack_path,
        visual_plan_path=visual_plan_path,
        traceability_path=traceability_path,
        coverage_matrix_path=coverage_matrix_path,
        diagram_specs_path=diagram_specs_path,
        specialist_sequence_path=specialist_sequence_path,
        red_flags_path=red_flags_path,
        red_team_findings_path=red_team_findings_path,
        workflow_status_path=workflow_status_path,
        copilot_runbook_path=copilot_runbook_path,
        extraction_review_path=extraction_review_path,
    )


def load_documents_from_manifest(workspace: Path) -> list[DocumentRecord]:
    manifest_path = workspace / "working" / "extracted" / "documents.json"
    if not manifest_path.exists():
        raise RuntimeError(f"Run analyze {workspace} first so extracted evidence exists before phase execution.")
    try:
        payload = json.loads(manifest_path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise RuntimeError(
            f"Extracted document manifest is invalid JSON: {manifest_path}. Re-run analyze to rebuild it or restore a valid file."
        ) from exc
    documents: list[DocumentRecord] = []
    for item in payload:
        documents.append(
            DocumentRecord(
                path=str(item.get("path", "")),
                suffix=str(item.get("suffix", "")),
                status=str(item.get("status", "placeholder")),
                content=str(item.get("content", "")),
                extraction_method=str(item.get("extraction_method", "unknown")),
                artifact_path=str(item.get("artifact_path")) if item.get("artifact_path") else None,
                structured_artifact_path=str(item.get("structured_artifact_path")) if item.get("structured_artifact_path") else None,
            )
        )
    return documents


def traceability_payload(requirements: Iterable[Requirement]) -> list[dict[str, str]]:
    return [
        {
            "req_id": requirement.req_id,
            "kind": requirement.kind,
            "category": requirement.category,
            "text": requirement.text,
            "source_path": requirement.source_path,
            "source_excerpt": requirement.source_excerpt,
        }
        for requirement in requirements
    ]


def reset_later_phase_outputs(workspace: Path) -> None:
    output_paths = output_paths_for_workspace(workspace)
    for attr in LATER_PHASE_OUTPUT_ATTRS:
        path = output_paths[attr]
        if path.exists():
            path.unlink()
    diagrams_dir = workspace / "outputs" / "diagrams"
    if diagrams_dir.exists():
        for file_path in diagrams_dir.iterdir():
            if file_path.is_file():
                file_path.unlink()


def build_visual_plan(requirements: list[Requirement]) -> tuple[str, list[tuple[str, str]]]:
    categories = unique_requirement_categories(requirements)
    recommendations: list[tuple[str, str]] = []
    if "architecture" in categories:
        recommendations.append(("target-state-architecture", "Target-State Solution Architecture"))
        recommendations.append(("deployment-topology", "Deployment and Environment Topology"))
    if "integration" in categories:
        recommendations.append(("integration-landscape", "Integration Landscape"))
        recommendations.append(("interface-sequence", "Interface Sequence Flow"))
        recommendations.append(("data-flow", "Data Flow and Handoffs"))
    if "security" in categories:
        recommendations.append(("security-zones", "Security Zones and Trust Boundaries"))
    if "migration" in categories:
        recommendations.append(("migration-waves", "Migration and Cutover Waves"))
    if "dependency" in categories or "delivery" in categories:
        recommendations.append(("dependency-map", "Delivery Dependencies"))
        recommendations.append(("responsibility-matrix", "Responsibility Matrix"))
    unique_recommendations: list[tuple[str, str]] = []
    seen: set[str] = set()
    for slug, title in recommendations:
        if slug in seen:
            continue
        seen.add(slug)
        unique_recommendations.append((slug, title))
    lines = [
        "Visual Plan\n",
        "Status: Phase 5 runtime-created scaffold.",
        "",
        "Recommended diagram set:",
    ]
    if not unique_recommendations:
        lines.append("- No strong technical diagram recommendation was inferred yet.")
    for slug, title in unique_recommendations:
        lines.append(f"- {title} ({slug})")
    lines.append("")
    lines.append("Rules:")
    lines.append("- grow the diagram set with the RFP size and technical density")
    lines.append("- use more than one diagram family when justified")
    lines.append("- use plain text labels only: no <br> and no inline HTML")
    return "\n".join(lines).strip() + "\n", unique_recommendations


def sanitize_diagram_label(text: str) -> str:
    cleaned = re.sub(r"<[^>]+>", " ", text)
    cleaned = cleaned.replace("\n", " ").replace("\r", " ")
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    return cleaned


def diagram_mermaid_for(slug: str, title: str) -> str:
    safe_title = sanitize_diagram_label(title)
    diagrams = {
        "target-state-architecture": f"graph TD\n    Client[Client Channels] --> API[Experience/API Layer]\n    API --> Services[Core Services]\n    Services --> Data[Shared Data Services]\n    Services --> Integrations[Enterprise Integrations]\n    Integrations --> External[Client Systems]\n    note1[{safe_title}]",
        "deployment-topology": f"graph TD\n    Dev[Dev Environment] --> Test[Test Environment]\n    Test --> Stage[Staging Environment]\n    Stage --> Prod[Production Environment]\n    Prod --> Obs[Monitoring and Operations]\n    note1[{safe_title}]",
        "integration-landscape": f"graph LR\n    Solution[Solution Platform] --> ERP[ERP]\n    Solution --> CRM[CRM]\n    Solution --> IAM[Identity]\n    Solution --> Reporting[Reporting]\n    note1[{safe_title}]",
        "interface-sequence": f"sequenceDiagram\n    participant Client\n    participant Platform\n    participant Integration\n    participant External\n    Client->>Platform: Request\n    Platform->>Integration: Orchestrate call\n    Integration->>External: Invoke interface\n    External-->>Integration: Response\n    Integration-->>Platform: Normalized payload\n    Platform-->>Client: Outcome",
        "data-flow": f"flowchart LR\n    Source[Source Systems] --> Ingest[Ingestion Layer]\n    Ingest --> Transform[Transformation and Validation]\n    Transform --> Core[Core Platform]\n    Core --> Reporting[Reporting and Analytics]\n    note1[{safe_title}]",
        "security-zones": f"graph TD\n    User[User Zone] --> Edge[Edge and Access Control]\n    Edge --> App[Application Zone]\n    App --> Data[Data Zone]\n    App --> Audit[Audit and Monitoring]\n    note1[{safe_title}]",
        "migration-waves": f"flowchart LR\n    Wave1[Wave 1 Baseline] --> Wave2[Wave 2 Core Migration]\n    Wave2 --> Wave3[Wave 3 Integration Cutover]\n    Wave3 --> Wave4[Wave 4 Stabilization]\n    note1[{safe_title}]",
        "dependency-map": f"graph TD\n    Architecture[Architecture Decisions] --> Build[Build Workstream]\n    Build --> Testing[Testing Workstream]\n    Build --> Integrations[Integration Workstream]\n    Testing --> Cutover[Cutover Readiness]\n    Integrations --> Cutover\n    note1[{safe_title}]",
        "responsibility-matrix": f"flowchart TD\n    Vendor[Vendor Team] --> Design[Architecture and Design]\n    Client[Client Team] --> Access[Access and SME Inputs]\n    Shared[Shared Ownership] --> Testing[Integration Testing]\n    Shared --> Cutover[Cutover Coordination]\n    note1[{safe_title}]",
    }
    return diagrams.get(slug, f"flowchart TD\n    A[{safe_title}] --> B[Details to be refined]")


def write_diagram_scaffolds(diagrams_dir: Path, requirements: list[Requirement]) -> list[Path]:
    diagrams_dir.mkdir(parents=True, exist_ok=True)
    _, recommendations = build_visual_plan(requirements)
    created: list[Path] = []
    for index, (slug, title) in enumerate(recommendations, start=1):
        path = diagrams_dir / f"{index:02d}-{slug}.md"
        content = "\n".join([
            f"# {sanitize_diagram_label(title)}",
            "",
            "```mermaid",
            diagram_mermaid_for(slug, title),
            "```",
            "",
            "Notes:",
            "- Plain text labels only.",
            "- Refine technical detail in Phase 5.",
        ]) + "\n"
        path.write_text(content, encoding="utf-8")
        created.append(path)
    return created


def run_phase(workspace: Path, phase: str) -> PhaseRunResult:
    workspace = Path(workspace)
    status = load_workflow_status(workspace)
    if status.get("user_confirmation_required"):
        raise RuntimeError("Current phase is still awaiting explicit approval. Run approve-phase before executing the next phase.")
    expected_phase = status.get("next_phase")
    if phase != expected_phase:
        raise RuntimeError(f"Phase {phase} is not currently unlocked. Expected next phase: {expected_phase}.")

    documents = load_documents_from_manifest(workspace)
    requirements = extract_requirements(documents)
    output_paths = output_paths_for_workspace(workspace)
    created_paths: list[Path] = []
    model_title = status.get("title")
    approved_title = model_title if isinstance(model_title, str) and model_title.strip() else workspace.name

    if phase == "phase_2_requirement_framing":
        architecture_model = architecture_model_to_json(approved_title, requirements)
        output_paths["requirements_path"].write_text(render_requirements(requirements), encoding="utf-8")
        output_paths["traceability_path"].write_text(json.dumps(traceability_payload(requirements), indent=2), encoding="utf-8")
        save_architecture_model(output_paths["architecture_model_path"], architecture_model)
        created_paths.extend([output_paths["requirements_path"], output_paths["traceability_path"], output_paths["architecture_model_path"]])
    elif phase == "phase_3_assumptions":
        architecture_model = load_architecture_model(output_paths["architecture_model_path"])
        build_assumptions(architecture_model)
        output_paths["assumptions_path"].write_text(render_assumptions_markdown(architecture_model), encoding="utf-8")
        save_architecture_model(output_paths["architecture_model_path"], architecture_model)
        created_paths.append(output_paths["assumptions_path"])
    elif phase == "phase_4_storyboard_and_slides":
        architecture_model = load_architecture_model(output_paths["architecture_model_path"])
        build_slide_specs(architecture_model)
        output_paths["slide_pack_path"].write_text(render_slide_pack_markdown(architecture_model), encoding="utf-8")
        save_architecture_model(output_paths["architecture_model_path"], architecture_model)
        created_paths.append(output_paths["slide_pack_path"])
    elif phase == "phase_5_visuals_and_diagrams":
        architecture_model = load_architecture_model(output_paths["architecture_model_path"])
        build_diagram_specs(architecture_model)
        output_paths["visual_plan_path"].write_text(render_visual_plan_markdown(architecture_model), encoding="utf-8")
        save_architecture_model(output_paths["architecture_model_path"], architecture_model)
        created_paths.append(output_paths["visual_plan_path"])
        created_paths.extend(write_diagram_artifacts(workspace / "outputs" / "diagrams", architecture_model))
    elif phase == "phase_6_red_team_and_revision":
        architecture_model = load_architecture_model(output_paths["architecture_model_path"])
        current_slide_pack_text = output_paths["slide_pack_path"].read_text(encoding="utf-8") if output_paths["slide_pack_path"].exists() else None
        architecture_model, findings_report, rewrite_applied = run_red_team_rewrite(architecture_model, current_slide_pack_text=current_slide_pack_text)
        output_paths["red_team_findings_path"].write_text(findings_report, encoding="utf-8")
        if rewrite_applied or not output_paths["slide_pack_path"].exists():
            output_paths["slide_pack_path"].write_text(render_slide_pack_markdown(architecture_model), encoding="utf-8")
        output_paths["visual_plan_path"].write_text(render_visual_plan_markdown(architecture_model), encoding="utf-8")
        coverage_rows = build_coverage_rows(architecture_model)
        output_paths["coverage_matrix_path"].write_text(render_coverage_matrix_markdown(coverage_rows), encoding="utf-8")
        save_architecture_model(output_paths["architecture_model_path"], architecture_model)
        created_paths.extend(
            [
                output_paths["red_team_findings_path"],
                output_paths["slide_pack_path"],
                output_paths["visual_plan_path"],
                output_paths["coverage_matrix_path"],
            ]
        )
        created_paths.extend(write_diagram_artifacts(workspace / "outputs" / "diagrams", architecture_model))
    else:
        raise RuntimeError(f"Unsupported phase: {phase}")

    phase_meta = PHASE_METADATA[phase]
    status["current_phase"] = phase
    status["current_agent"] = phase_meta["agent"]
    status["current_agent_role"] = phase_meta["role"]
    status["user_confirmation_required"] = True
    status["phase_state"] = "completed_pending_approval"
    completed_value = status.get("completed_phases", [])
    completed_phases = list(completed_value) if isinstance(completed_value, list) else []
    if phase not in completed_phases:
        completed_phases.append(phase)
    status["completed_phases"] = completed_phases
    next_phase = next_phase_after(phase)
    status["next_phase"] = next_phase
    status["allowed_actions"] = ["approve-phase"]
    status["next_steps"] = workflow_next_steps(phase, next_phase, awaiting_approval=True)
    save_workflow_status(workspace, status)
    return PhaseRunResult(phase=phase, created_paths=created_paths, workflow_status_path=workflow_status_path_for(workspace))


def build_pending_coverage_matrix(requirements: list[Requirement]) -> list[CoverageRow]:
    return [
        CoverageRow(
            req_id=requirement.req_id,
            requirement=requirement.text,
            category=requirement.category,
            status="pending copilot drafting",
            evidence="Pending Copilot drafting",
        )
        for requirement in requirements
    ]


def build_specialist_pass_sequence() -> list[SpecialistPass]:
    return [
        SpecialistPass(1, "phase_1_workspace_and_extraction_review", "Workflow Conductor", "Atlas", "Gate the workspace before specialist drafting starts.", ["working/extracted/documents.json", "working/extracted/*.md", "working/extracted/*.json", "outputs/review/extraction-review.md", "outputs/review/red-flags.md", "outputs/review/workflow-status.json"], "Go/no-go for editor-driven drafting"),
        SpecialistPass(2, "phase_2_requirement_framing", "Requirements Analyst", "Scribe", "Validate extracted asks, themes, and ambiguities.", ["working/extracted/documents.json", "working/extracted/*.md", "working/extracted/*.json", "outputs/review/extraction-review.md"], "Requirement coverage and extraction quality"),
        SpecialistPass(3, "phase_2_requirement_framing", "Implied Requirements Analyst", "Signal", "Surface hidden asks, implied requirements, and response implications.", ["working/extracted/*.md", "working/extracted/*.json", "outputs/requirements.md", "outputs/traceability.json"], "Hidden requirements and proposal implications"),
        SpecialistPass(4, "phase_3_assumptions", "Assumptions Guardian", "Shield", "Draft protective assumptions and remove non-protective items.", ["working/extracted/*.md", "working/extracted/*.json", "outputs/requirements.md", "outputs/traceability.json", "outputs/assumptions.md"], "Protective assumptions with clear reasoning"),
        SpecialistPass(5, "phase_4_storyboard_and_slides", "Storyboard Architect", "Arc", "Shape the response narrative before slide wording is finalized.", ["outputs/requirements.md", "outputs/assumptions.md", "outputs/traceability.json", "outputs/review/copilot-runbook.md"], "Persuasive deck arc and must-have slides"),
        SpecialistPass(6, "phase_4_storyboard_and_slides", "Slide Strategist", "Forge", "Draft response-ready slide content.", ["outputs/requirements.md", "outputs/assumptions.md", "outputs/slide-pack.md"], "Sharper titles, messages, and bullets"),
        SpecialistPass(7, "phase_5_visuals_and_diagrams", "Visual Strategist", "Lens", "Select the right mix of visuals and supporting diagrams.", ["working/extracted/*.md", "working/extracted/*.json", "outputs/requirements.md", "outputs/slide-pack.md", "outputs/review/copilot-runbook.md"], "Purposeful visual variety across the response"),
        SpecialistPass(8, "phase_5_visuals_and_diagrams", "Diagram Architect", "Vector", "Generate and refine the diagram set in markdown form.", ["working/extracted/*.md", "working/extracted/*.json", "outputs/visual-plan.md", "outputs/diagrams/*.md"], "Only justified visuals with the right type"),
        SpecialistPass(9, "phase_6_red_team_and_revision", "Coverage Mapper", "Ledger", "Verify every requirement has an answer path.", ["outputs/requirements.md", "outputs/slide-pack.md", "outputs/coverage-matrix.md"], "Requirement-to-slide coverage mapping"),
        SpecialistPass(10, "phase_6_red_team_and_revision", "Response Red Team", "Anvil", "Challenge unsupported claims, weak slides, and missing evidence.", ["working/extracted/documents.json", "working/extracted/*.md", "working/extracted/*.json", "outputs/slide-pack.md", "outputs/visual-plan.md", "outputs/review/red-flags.md"], "Prioritized issues and risks"),
        SpecialistPass(11, "phase_6_red_team_and_revision", "Red-Flag Auditor", "Beacon", "Summarize blockers and non-blocking risks before human review.", ["outputs/coverage-matrix.md", "outputs/review/red-flags.md", "outputs/traceability.json"], "Clear blockers and warnings for the pursuit team"),
        SpecialistPass(12, "phase_6_red_team_and_revision", "Workflow Conductor", "Atlas", "Perform the final readiness gate before human sign-off.", ["outputs/review/workflow-status.json", "outputs/review/copilot-runbook.md", "outputs/review/red-flags.md"], "Final editor-driven readiness judgment"),
    ]


def build_preparation_red_flags(documents: list[DocumentRecord], requirements: list[Requirement]) -> list[RedFlag]:
    flags: list[RedFlag] = []
    placeholders = [document for document in documents if document.status != "extracted"]
    for document in placeholders:
        flags.append(
            RedFlag(
                severity="blocking",
                title="MarkItDown extraction gap",
                detail=f"{Path(document.path).name} could not be extracted. Add a reviewed sidecar text artifact or fix local extraction before trusting the drafting workspace.",
            )
        )

    if documents and not requirements:
        flags.append(
            RedFlag(
                severity="warning",
                title="No candidate requirements extracted",
                detail="The workspace has extracted evidence, but no explicit candidate requirements were detected. Copilot should review the extracted artifacts manually before drafting response content.",
            )
        )

    return flags


def build_workflow_status(
    *,
    title: str,
    workspace: Path,
    documents: list[DocumentRecord],
    requirements: list[Requirement],
    red_flags: list[RedFlag],
) -> dict[str, object]:
    return {
        "title": title,
        "workspace": str(workspace),
        "workflow_mode": "vscode-copilot",
        "proposal_drafting_status": "segmented_editor_workflow",
        "current_phase": "phase_1_workspace_and_extraction_review",
        "current_agent": "Atlas",
        "current_agent_role": "Workflow Conductor",
        "phase_state": "completed_pending_approval",
        "completed_phases": ["phase_1_workspace_and_extraction_review"],
        "approved_phases": [],
        "next_phase": "phase_2_requirement_framing",
        "allowed_actions": ["approve-phase"],
        "user_confirmation_required": True,
        "extracted_document_count": len(documents),
        "candidate_requirement_count": len(requirements),
        "blocking_red_flag_count": sum(1 for flag in red_flags if flag.severity == "blocking"),
        "warning_red_flag_count": sum(1 for flag in red_flags if flag.severity != "blocking"),
        "next_steps": workflow_next_steps(
            "phase_1_workspace_and_extraction_review",
            "phase_2_requirement_framing",
            awaiting_approval=True,
        ),
    }


def category_definition(category: str) -> dict[str, object] | None:
    for definition in CATEGORY_DEFINITIONS:
        if definition["name"] == category:
            return definition
    return None


def unique_requirement_categories(requirements: list[Requirement]) -> list[str]:
    seen: set[str] = set()
    ordered: list[str] = []
    for requirement in requirements:
        if requirement.category in seen:
            continue
        seen.add(requirement.category)
        ordered.append(requirement.category)
    return ordered


def estimate_target_slide_count(requirements: list[Requirement]) -> int:
    categories = unique_requirement_categories(requirements)
    explicit_count = sum(1 for item in requirements if item.kind == "explicit")
    implied_count = sum(1 for item in requirements if item.kind == "implied")
    target = 7 + len(categories) + max(0, explicit_count - 3) // 2 + max(0, implied_count)
    return max(8, min(18, target))


def estimate_target_assumption_count(requirements: list[Requirement]) -> int:
    categories = unique_requirement_categories(requirements)
    explicit_count = sum(1 for item in requirements if item.kind == "explicit")
    target = 6 + len(categories) + max(0, explicit_count - 2) // 2
    return max(8, min(16, target))


def build_technical_slide_outline(requirements: list[Requirement]) -> list[dict[str, str]]:
    categories = unique_requirement_categories(requirements)
    outlines: list[dict[str, str]] = [
        {
            "title": "Executive Summary",
            "focus": "State the technical response, target outcomes, and why the proposed solution approach is credible.",
            "visual": "None",
        },
        {
            "title": "Client Technical Drivers and Scope",
            "focus": "Summarize the extracted technology, integration, security, delivery, and migration drivers without repeating raw RFP wording.",
            "visual": "None",
        },
        {
            "title": "Solution Architecture Overview",
            "focus": "Explain the proposed target-state architecture, service boundaries, and how the solution addresses the core technical objectives.",
            "visual": "architecture diagram",
        },
    ]

    if "integration" in categories or "architecture" in categories:
        outlines.append(
            {
                "title": "Integration Architecture",
                "focus": "Describe integration patterns, interface responsibilities, API approach, and how the platform connects to surrounding systems.",
                "visual": "integration diagram",
            }
        )
        outlines.append(
            {
                "title": "Data and Interface Flows",
                "focus": "Show how data moves across core systems, what critical interfaces exist, and where orchestration or transformation is needed.",
                "visual": "sequence diagram",
            }
        )

    if "security" in categories or "architecture" in categories:
        outlines.append(
            {
                "title": "Security Architecture and Controls",
                "focus": "Cover identity, access control, auditability, environment separation, and the control posture required by the client context.",
                "visual": "heat map",
            }
        )

    outlines.append(
        {
            "title": "Development and Delivery Approach",
            "focus": "Explain engineering approach, development lifecycle, solution build method, testing cadence, and delivery governance from a technical perspective.",
            "visual": "roadmap",
        }
    )
    outlines.append(
        {
            "title": "Environment, DevOps, and Release Architecture",
            "focus": "Describe environment strategy, CI/CD expectations, deployment controls, and release-management mechanics needed for safe implementation.",
            "visual": "workflow diagram",
        }
    )

    if "migration" in categories or "dependency" in categories:
        outlines.append(
            {
                "title": "Migration and Transition Strategy",
                "focus": "Address migration scope, cutover planning, coexistence, and transition sequencing in technical terms.",
                "visual": "workflow diagram",
            }
        )

    if "dependency" in categories or "delivery" in categories:
        outlines.append(
            {
                "title": "Dependencies and Sequencing",
                "focus": "Identify system, environment, interface, and workstream dependencies that affect build and deployment sequencing.",
                "visual": "dependency map",
            }
        )

    outlines.append(
        {
            "title": "Testing, Quality Engineering, and Acceptance",
            "focus": "Define technical testing coverage, integration proving, quality controls, and what must be validated before acceptance.",
            "visual": "None",
        }
    )
    outlines.append(
        {
            "title": "Assumptions and Open Technical Points",
            "focus": "Capture the assumptions, unresolved technical questions, and information gaps that still affect architecture and delivery confidence.",
            "visual": "None",
        }
    )

    target = estimate_target_slide_count(requirements)
    deep_dive_pool = [
        {
            "title": "Service Decomposition and Platform Components",
            "focus": "Break down the major platform components, responsibilities, and the rationale for their separation.",
            "visual": "architecture diagram",
        },
        {
            "title": "Integration Contracts and API Strategy",
            "focus": "Describe API styles, contract ownership, error-handling, and interface governance expectations.",
            "visual": "integration diagram",
        },
        {
            "title": "Non-Functional Architecture",
            "focus": "Address resilience, scale, recoverability, observability, and runtime operational expectations.",
            "visual": "architecture diagram",
        },
        {
            "title": "Operational Support and Handover",
            "focus": "Explain technical support boundaries, monitoring expectations, release handover, and production readiness criteria.",
            "visual": "operating model view",
        },
    ]

    seen_titles = {item["title"] for item in outlines}
    for candidate in deep_dive_pool:
        if len(outlines) >= target:
            break
        if candidate["title"] in seen_titles:
            continue
        outlines.append(candidate)
        seen_titles.add(candidate["title"])
    return outlines[:target]


def render_assumptions_scaffold(requirements: list[Requirement]) -> str:
    lines = [
        "Assumptions\n",
        "Status: Copilot drafting required.",
        "",
        "Use GitHub Copilot in VS Code to draft a protective assumptions list after reviewing:",
        "- working/extracted/documents.json",
        "- working/extracted/*.md",
        "- outputs/requirements.md",
        "",
        "Keep each item in this format:",
        "- Assumption: ...",
        "  Reasoning: ...",
        "",
        "What good looks like:",
        "- protective assumptions only",
        "- no invented client facts",
        "- explicit reasoning tied to missing information, dependencies, security, migration, or delivery uncertainty",
        "- technical and delivery assumptions first; avoid commercial filler unless the user explicitly asks for it",
        "",
    ]
    lines.append(f"Target assumption count: {estimate_target_assumption_count(requirements)}")
    lines.append("")
    lines.append("Minimum technical assumption buckets to cover:")
    lines.append("- Environment and infrastructure readiness")
    lines.append("- Integration and interface readiness")
    lines.append("- Security and identity prerequisites")
    lines.append("- Migration and cutover readiness")
    lines.append("- Data quality and information readiness")
    lines.append("- Testing and quality engineering")
    lines.append("- Non-functional and operational targets")
    lines.append("- Delivery governance, SMEs, and decision turnaround")
    lines.append("")
    categories = unique_requirement_categories(requirements)
    if categories:
        lines.append("Priority assumption areas to cover:")
        for category in categories:
            if category == "integration":
                lines.append("- integration dependencies, interface ownership, and API readiness")
            elif category == "security":
                lines.append("- access model, identity assumptions, audit expectations, and control scope")
            elif category == "delivery":
                lines.append("- roadmap assumptions, stakeholder availability, and decision turnaround")
            elif category == "migration":
                lines.append("- current-state data quality, source extracts, and cutover readiness")
            elif category == "governance":
                lines.append("- governance cadence, sign-off authority, and operating-model clarity")
            elif category == "architecture":
                lines.append("- hosting constraints, NFR targets, resilience expectations, and scale assumptions")
            elif category == "dependency":
                lines.append("- upstream/downstream workstream readiness and sequencing dependencies")
        lines.append("")
    return "\n".join(lines).strip() + "\n"


def render_slide_pack_scaffold(requirements: list[Requirement]) -> str:
    slide_outline = build_technical_slide_outline(requirements)
    lines = [
        "Slide Pack - Technical Copilot Drafting Workspace\n",
        "This file is a drafting scaffold, not a finished vendor response.",
        "",
        "Use GitHub Copilot to turn the extracted evidence into a response-ready deck.",
        "Every substantive slide should explain how the vendor will address the requirement or concern.",
        "Technology focus: favor solution architecture, integration, security, environments, engineering, testing, migration, and delivery mechanics over pricing or procurement material unless the user explicitly asks otherwise.",
        "",
        "Wording rules:",
        "- Avoid default first-person phrasing such as we, our, or we'll unless the user explicitly wants that tone.",
        "- Prefer consulting-firm response wording such as 'The proposed approach', 'The response addresses', or 'Delivery will'.",
        "- Use bullets only where they improve scan value.",
        "- Keep short prose or speaker-ready text where explanation is clearer than bullets.",
        "- Show how the requirement is addressed, not just what the client asked for.",
        "",
        f"Target slide count: {estimate_target_slide_count(requirements)}",
        "",
        "Suggested technical slide sequence:",
        "",
    ]
    for index, slide in enumerate(slide_outline, start=1):
        lines.append(f"Slide {index}: {slide['title']}")
        lines.append(f"  Focus: {slide['focus']}")
        lines.append(f"  Visual: {slide['visual']}")
        lines.append("  Drafting form: default to short prose or speaker-ready text; use bullets only if they improve scan value.")
        lines.append("  Drafting note: make the content response-ready, technically specific, and phrased like a consulting-firm response rather than generic bid filler.")
        lines.append("")
    lines.append("Review rule: if the client material is vague, prefer discovery and clarification slides over premature architecture commitments.")
    return "\n".join(lines).strip() + "\n"


def render_visual_plan_scaffold(requirements: list[Requirement]) -> str:
    lines = [
        "Visual Plan - Copilot Visual Planning Workspace\n",
        "Use this file to decide where visuals help the response and where text-only slides are stronger.",
        "",
    ]
    categories = unique_requirement_categories(requirements)
    if not categories:
        lines.append("No candidate requirements were extracted yet, so no visuals are recommended automatically.\n")
        return "\n".join(lines)
    lines.append("Candidate visuals by category:")
    for category in categories:
        definition = category_definition(category)
        if definition is None:
            continue
        lines.append(f"- {category}: {definition['suggested_visual']}")
    lines.append("")
    lines.append("Visual planning rules:")
    lines.append("- use visuals only where they improve decision value")
    lines.append("- keep executive summary slides message-led when possible")
    lines.append("- keep every generated diagram in markdown with Mermaid fenced blocks")
    return "\n".join(lines).strip() + "\n"


def render_extraction_review(documents: list[DocumentRecord]) -> str:
    lines = [
        "Extraction Review\n",
        "Use this review bundle before any specialist drafting begins.",
        "",
        "Read order:",
        "1. working/extracted/documents.json",
        "2. each extracted markdown artifact in order",
        "3. each extracted structured json artifact when tables or structure matter",
        "",
        "Document checklist:",
    ]
    if not documents:
        lines.append("- No source files were found under inputs/raw.")
    for index, document in enumerate(documents, start=1):
        artifact = Path(document.artifact_path or "").name if document.artifact_path else "not-written"
        structured = Path(document.structured_artifact_path or "").name if document.structured_artifact_path else "none"
        preview = next((line.strip() for line in document.content.splitlines() if line.strip()), "")[:160]
        lines.append(f"- {index}. {Path(document.path).name}")
        lines.append(f"  - extraction method: {document.extraction_method}")
        lines.append(f"  - markdown artifact: {artifact}")
        lines.append(f"  - structured artifact: {structured}")
        lines.append(f"  - status: {document.status}")
        if preview:
            lines.append(f"  - preview: {preview}")
    lines.append("")
    lines.append("Review rules:")
    lines.append("- do not summarize requirements before reading the extracted markdown artifacts")
    lines.append("- if structured json exists, use it for tables, lists, and document hierarchy")
    lines.append("- if any file remained a placeholder, carry it forward as a blocker or warning")
    return "\n".join(lines).strip() + "\n"


def render_copilot_runbook(
    *,
    title: str,
    workspace: Path,
    documents: list[DocumentRecord],
    requirements: list[Requirement],
    specialist_passes: list[SpecialistPass],
) -> str:
    lines = [
        "Copilot Runbook\n",
        f"Workspace: {workspace}",
        f"Title: {title}",
        "",
        "This repo is operated with GitHub Copilot inside VS Code.",
        "Do not configure provider credentials or a repo-local AI bridge.",
        "Choose the organization-approved model in the Copilot UI and use this runbook.",
        "",
        "Segmentation rule:",
        "- Do not run the full end-to-end flow from one vague prompt.",
        "- Complete one phase, report the result, then stop after this phase.",
        "- Wait for explicit user approval before starting the next phase.",
        "- Agent activation banner: every specialist response must start by announcing the active agent and phase.",
        "",
        "Artifacts to review first:",
        "- working/extracted/documents.json",
        "- working/extracted/*.md",
        "- working/extracted/*.json",
        "- outputs/review/extraction-review.md",
        "- outputs/review/red-flags.md",
        "",
        f"Extracted documents in this run: {len(documents)}",
        f"Candidate requirements detected: {len(requirements)}",
        "",
        "Phase 1 - Workspace and extraction review",
        "Lead agent: Atlas / Workflow Conductor",
        "Prompt:",
        "Announce the active agent, review the extracted artifacts, confirm the workspace structure, and summarize any extraction gaps or blockers. Stop after this phase.",
        "Files expected in this phase:",
        "- working/extracted/documents.json",
        "- working/extracted/*.md",
        "- working/extracted/*.json",
        "- outputs/review/extraction-review.md",
        "- outputs/review/red-flags.md",
        "- outputs/review/workflow-status.json",
        "Exit rule: ask the user for explicit approval before moving to Phase 2.",
        "",
        "Phase 2 - Requirement framing",
        "Lead agents: Scribe / Requirements Analyst, then Signal / Implied Requirements Analyst",
        "Prompt:",
        "Announce the active agent, create outputs/requirements.md and outputs/traceability.json from the extracted evidence, then summarize the explicit requirements, implied requirements, and technical drivers. Stop after this phase.",
        "Files to review or refine in this phase:",
        "- outputs/requirements.md",
        "- outputs/traceability.json",
        "Exit rule: ask the user for explicit approval before moving to Phase 3.",
        "",
        "Phase 3 - Assumptions only",
        "Lead agent: Shield / Assumptions Guardian",
        "Prompt:",
        "Announce the active agent, create outputs/assumptions.md, and draft a rich technical assumptions set focused on architecture, integration, security, environments, testing, migration, and delivery prerequisites. Stop after this phase.",
        "Primary file to improve in this phase:",
        "- outputs/assumptions.md",
        "Exit rule: ask the user for explicit approval before moving to Phase 4.",
        "",
        "Phase 4 - Storyboard and slide drafting",
        "Lead agents: Arc / Storyboard Architect, then Forge / Slide Strategist",
        "Prompt:",
        "Announce the active agent, create outputs/slide-pack.md, and draft a richer technology-focused slide pack that scales with the RFP size. Favor solution architecture, integration, security, engineering, deployment, migration, and development approach. Prefer consulting-firm response wording over default first-person language, and use bullets only where they improve scan value. Stop after this phase.",
        "Primary file to improve in this phase:",
        "- outputs/slide-pack.md",
        "Exit rule: ask the user for explicit approval before moving to Phase 5.",
        "",
        "Phase 5 - Visuals and diagrams",
        "Lead agents: Lens / Visual Strategist, then Vector / Diagram Architect",
        "Prompt:",
        "Announce the active agent, create outputs/visual-plan.md, and draft a diagram set that grows with the RFP size. Use more than one diagram family when justified and keep labels plain text only: no <br>, no inline HTML, no decorative markup. Stop after this phase.",
        "Primary files to improve in this phase:",
        "- outputs/visual-plan.md",
        "- outputs/diagrams/*.md",
        "Exit rule: ask the user for explicit approval before moving to Phase 6.",
        "",
        "Phase 6 - Red-team and revision",
        "Lead agents: Ledger / Coverage Mapper, Anvil / Response Red Team, then Beacon / Red-Flag Auditor",
        "Prompt:",
        "Announce the active agent, create outputs/coverage-matrix.md if missing, red-team the current response pack, identify weak or generic technical content, revise the draft, and then stop after this phase.",
        "Files to review and revise in this phase:",
        "- outputs/assumptions.md",
        "- outputs/slide-pack.md",
        "- outputs/visual-plan.md",
        "- outputs/coverage-matrix.md",
        "- outputs/review/red-flags.md",
        "",
        "Specialist order:",
    ]
    for item in specialist_passes:
        lines.append(f"- Step {item.step}: {item.agent} — {item.purpose}")
    lines.append("")
    lines.append("Output expectation:")
    lines.append("- final slide content should read like a vendor response")
    lines.append("- implied concerns must be surfaced, not buried")
    lines.append("- unsupported claims must be challenged before sign-off")
    return "\n".join(lines).strip() + "\n"


def render_requirements(requirements: Iterable[Requirement]) -> str:
    lines = ["Requirements\n"]
    requirements = list(requirements)
    if not requirements:
        lines.append("No explicit requirement sentences were extracted.\n")
        return "\n".join(lines)

    explicit = [item for item in requirements if item.kind == "explicit"]
    implied = [item for item in requirements if item.kind == "implied"]
    for heading, items in (("Explicit requirements", explicit), ("Implied requirements", implied)):
        if not items:
            continue
        lines.append(heading)
        lines.append("")
        for requirement in items:
            lines.append(f"{requirement.req_id} | {requirement.kind} | {requirement.category} | {requirement.text}")
            lines.append(f"  Source: {requirement.source_path}")
            lines.append("")
    return "\n".join(lines).strip() + "\n"


def render_coverage_matrix(rows: Iterable[CoverageRow]) -> str:
    lines = ["Coverage Matrix\n"]
    rows = list(rows)
    if not rows:
        lines.append("No extracted requirements were available to map.\n")
        return "\n".join(lines)
    for row in rows:
        lines.append(f"{row.req_id} | {row.category} | {row.status} | {row.evidence}")
        lines.append(f"  Requirement: {row.requirement}")
        lines.append("")
    return "\n".join(lines).strip() + "\n"


def render_specialist_pass_sequence(passes: Iterable[SpecialistPass]) -> str:
    lines = ["Specialist Pass Sequence\n"]
    for item in passes:
        lines.append(f"Step {item.step}: {item.persona} / {item.agent}")
        lines.append(f"Phase: {item.phase}")
        lines.append(f"Purpose: {item.purpose}")
        lines.append(f"Artifacts reviewed: {', '.join(item.artifacts_reviewed)}")
        lines.append(f"Output focus: {item.output_focus}")
        lines.append("")
    return "\n".join(lines).strip() + "\n"


def render_red_flags(flags: Iterable[RedFlag]) -> str:
    flags = list(flags)
    lines = ["Red-Flag Report\n"]
    if not flags:
        lines.append("No blocking red flags were detected in this preparation run.\n")
        return "\n".join(lines)
    blocking = [flag for flag in flags if flag.severity == "blocking"]
    warnings = [flag for flag in flags if flag.severity != "blocking"]
    if blocking:
        lines.append("Blocking red flags:")
        for flag in blocking:
            lines.append(f"- {flag.title}: {flag.detail}")
        lines.append("")
    else:
        lines.append("No blocking red flags were detected in this preparation run.")
        lines.append("")
    if warnings:
        lines.append("Warnings:")
        for flag in warnings:
            lines.append(f"- {flag.title}: {flag.detail}")
        lines.append("")
    return "\n".join(lines).strip() + "\n"
