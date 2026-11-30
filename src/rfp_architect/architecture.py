from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Iterable

from .models import CoverageRow, Requirement

SUMMARY_TITLES = {"Executive Summary", "Client Technical Drivers and Scope"}
KNOWN_SYSTEM_PATTERNS = [
    (r"\berp\b", "ERP", "external"),
    (r"\bcrm\b", "CRM", "external"),
    (r"\bidentity\b|\biam\b|\bsso\b", "Identity Platform", "external"),
    (r"\breporting\b|\banalytics\b", "Reporting Platform", "external"),
    (r"\bwms\b|warehouse management", "WMS", "external"),
    (r"audit", "Audit Services", "supporting"),
]
WEAK_PHRASES = ("best practices", "leverage", "world-class", "seamless", "robust")


def requirement_to_dict(requirement: Requirement) -> dict[str, str]:
    return {
        "req_id": requirement.req_id,
        "kind": requirement.kind,
        "category": requirement.category,
        "text": requirement.text,
        "source_path": requirement.source_path,
        "source_excerpt": requirement.source_excerpt,
    }


def architecture_model_to_json(title: str, requirements: Iterable[Requirement]) -> dict[str, object]:
    requirement_dicts = [requirement_to_dict(requirement) for requirement in requirements]
    systems = infer_systems(requirement_dicts)
    integrations = infer_integrations(requirement_dicts, systems)
    environments = infer_environments(requirement_dicts)
    controls = infer_controls(requirement_dicts)
    dependencies = infer_dependencies(requirement_dicts)
    return {
        "title": title,
        "requirements": requirement_dicts,
        "systems": systems,
        "integrations": integrations,
        "environments": environments,
        "controls": controls,
        "dependencies": dependencies,
        "assumptions": [],
        "slides": [],
        "diagram_specs": [],
    }


def load_architecture_model(path: Path) -> dict[str, object]:
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise RuntimeError(f"Architecture model is invalid JSON: {path}. Re-run phase 2 or restore a valid file.") from exc
    if not isinstance(payload, dict):
        raise RuntimeError(f"Architecture model payload must be an object: {path}")
    return payload


def save_architecture_model(path: Path, model: dict[str, object]) -> Path:
    path.write_text(json.dumps(model, indent=2), encoding="utf-8")
    return path


def infer_systems(requirements: list[dict[str, str]]) -> list[dict[str, str]]:
    systems = {"solution-platform": {"id": "solution-platform", "name": "Solution Platform", "kind": "internal", "reason": "Core response platform"}}
    architecture_needed = any(item.get("category") == "architecture" for item in requirements)
    if architecture_needed:
        systems["experience-api-layer"] = {"id": "experience-api-layer", "name": "Experience/API Layer", "kind": "internal", "reason": "Required to expose business capabilities"}
        systems["core-services"] = {"id": "core-services", "name": "Core Services", "kind": "internal", "reason": "Implied by target-state solution architecture"}
        systems["shared-data-services"] = {"id": "shared-data-services", "name": "Shared Data Services", "kind": "internal", "reason": "Supports shared information and controls"}

    for requirement in requirements:
        lowered = requirement.get("text", "").lower()
        for pattern, label, kind in KNOWN_SYSTEM_PATTERNS:
            if re.search(pattern, lowered):
                systems[slug(label)] = {"id": slug(label), "name": label, "kind": kind, "reason": requirement.get("req_id", "")}
    return list(systems.values())


def infer_integrations(requirements: list[dict[str, str]], systems: list[dict[str, str]]) -> list[dict[str, str]]:
    external_systems = [system for system in systems if system["name"] != "Solution Platform" and system["kind"] != "internal"]
    integrations: list[dict[str, str]] = []
    for requirement in requirements:
        if requirement.get("category") not in {"integration", "architecture", "security"}:
            continue
        lowered = requirement.get("text", "").lower()
        method = "APIs" if "api" in lowered else "Managed interface"
        matched_targets = [system["name"] for system in external_systems if system["name"].lower().split()[0] in lowered or system["name"].lower() in lowered]
        if not matched_targets and requirement.get("category") == "integration":
            matched_targets = [system["name"] for system in external_systems]
        for target in matched_targets:
            integrations.append(
                {
                    "name": f"{target} integration",
                    "source": "Solution Platform",
                    "target": target,
                    "method": method,
                    "reason": requirement.get("req_id", ""),
                }
            )
    if not integrations and external_systems:
        integrations.append(
            {
                "name": "Enterprise integration",
                "source": "Solution Platform",
                "target": external_systems[0]["name"],
                "method": "Managed interface",
                "reason": "Defaulted from approved architecture model",
            }
        )
    return dedupe_dicts(integrations, key_fields=("source", "target", "method"))


def infer_environments(requirements: list[dict[str, str]]) -> list[dict[str, str]]:
    lowered = " ".join(item.get("text", "").lower() for item in requirements)
    environment_names = []
    if any(token in lowered for token in ("environment", "deployment", "release", "devops", "production")):
        environment_names.extend(["Development", "Test", "Production"])
    elif requirements:
        environment_names.extend(["Delivery Environment", "Production"])
    return [{"name": name, "reason": "Approved architecture environment model"} for name in environment_names]


def infer_controls(requirements: list[dict[str, str]]) -> list[dict[str, str]]:
    controls: list[dict[str, str]] = []
    for requirement in requirements:
        lowered = requirement.get("text", "").lower()
        req_id = requirement.get("req_id", "")
        if "role-based" in lowered or "access control" in lowered:
            controls.append({"name": "Role-Based Access Control", "reason": req_id})
        if "audit" in lowered:
            controls.append({"name": "Audit Logging", "reason": req_id})
        if "identity" in lowered or "sso" in lowered:
            controls.append({"name": "Identity Federation", "reason": req_id})
    return dedupe_dicts(controls, key_fields=("name",))


def infer_dependencies(requirements: list[dict[str, str]]) -> list[dict[str, str]]:
    dependencies: list[dict[str, str]] = []
    for requirement in requirements:
        lowered = requirement.get("text", "").lower()
        req_id = requirement.get("req_id", "")
        if "dependency" in lowered or requirement.get("category") == "dependency":
            dependencies.append({"name": "Upstream/downstream workstream readiness", "reason": req_id})
        if "delivery" in lowered or "roadmap" in lowered:
            dependencies.append({"name": "Delivery roadmap approvals", "reason": req_id})
        if "migration" in lowered or "cutover" in lowered:
            dependencies.append({"name": "Migration and cutover readiness", "reason": req_id})
    return dedupe_dicts(dependencies, key_fields=("name",))


def build_assumptions(model: dict[str, object]) -> list[dict[str, object]]:
    requirements = as_requirement_dicts(model)
    categories = {item.get("category", "general") for item in requirements}
    assumptions: list[dict[str, object]] = [
        {
            "assumption": "Client subject-matter experts, integration owners, and security stakeholders will be available within the agreed review windows.",
            "reasoning": "The phased response depends on timely clarification and sign-off across architecture, integration, and control topics.",
            "linked_requirement_ids": req_ids_for_categories(requirements, {"delivery", "governance", "dependency"}),
        },
        {
            "assumption": "Non-functional targets, access constraints, and environment policies will be validated during mobilisation before final implementation commitments are baselined.",
            "reasoning": "The extracted material indicates technical intent, but the final design still depends on confirmed operating constraints and service levels.",
            "linked_requirement_ids": req_ids_for_categories(requirements, {"architecture", "security", "migration"}),
        },
    ]
    if "integration" in categories:
        assumptions.append(
            {
                "assumption": "Authoritative interface specifications and endpoint ownership will be confirmed before detailed integration build starts.",
                "reasoning": "The response can define the integration approach, but delivery accuracy still depends on confirmed system contracts and ownership boundaries.",
                "linked_requirement_ids": req_ids_for_categories(requirements, {"integration"}),
            }
        )
    if "migration" in categories:
        assumptions.append(
            {
                "assumption": "Source data quality, migration extracts, and cutover readiness criteria will be agreed before final migration sequencing is locked.",
                "reasoning": "Migration credibility depends on validated source readiness rather than on assumption-driven timing alone.",
                "linked_requirement_ids": req_ids_for_categories(requirements, {"migration"}),
            }
        )
    model["assumptions"] = assumptions
    return assumptions


def render_assumptions_markdown(model: dict[str, object]) -> str:
    assumptions = list(model.get("assumptions") or build_assumptions(model))
    lines = ["Assumptions\n"]
    for item in assumptions:
        lines.append(f"- Assumption: {item['assumption']}")
        lines.append(f"  Reasoning: {item['reasoning']}")
        linked = ", ".join(item.get("linked_requirement_ids") or [])
        if linked:
            lines.append(f"  Linked requirement IDs: {linked}")
        lines.append("")
    return "\n".join(lines).strip() + "\n"


def build_slide_specs(model: dict[str, object], *, rewritten: bool = False) -> list[dict[str, object]]:
    requirements = as_requirement_dicts(model)
    assumptions = list(model.get("assumptions") or build_assumptions(model))
    systems = [item["name"] for item in list(model.get("systems") or [])]
    integrations = list(model.get("integrations") or [])
    controls = [item["name"] for item in list(model.get("controls") or [])]
    environments = [item["name"] for item in list(model.get("environments") or [])]
    dependencies = [item["name"] for item in list(model.get("dependencies") or [])]

    slides: list[dict[str, object]] = []

    slides.append(
        slide_spec(
            1,
            "Executive Summary",
            "Technical response priorities and delivery confidence",
            "Position the response as a technically credible path that addresses the core client outcomes.",
            [item["req_id"] for item in requirements],
            "None",
            prose(
                "The proposed approach aligns the target-state architecture, enterprise integrations, control posture, and delivery sequencing around the extracted client priorities. "
                "The response focuses on technical credibility first: architecture structure, interface clarity, control coverage, and delivery realism are all addressed before detailed implementation planning is finalised."
            ),
        )
    )

    slides.append(
        slide_spec(
            2,
            "Client Technical Drivers and Scope",
            "What the extracted evidence shows the response must solve",
            "Summarise the technical scope and response priorities without repeating the RFP verbatim.",
            [item["req_id"] for item in requirements],
            "None",
            bullets([
                f"Architecture direction: {summarise_requirement_categories(requirements, {'architecture'})}",
                f"Integration scope: {summarise_requirement_categories(requirements, {'integration'})}",
                f"Control expectations: {summarise_requirement_categories(requirements, {'security'})}",
                f"Delivery and transition priorities: {summarise_requirement_categories(requirements, {'delivery', 'dependency', 'migration'})}",
            ]),
        )
    )

    architecture_req_ids = req_ids_for_categories(requirements, {"architecture"})
    if architecture_req_ids:
        system_phrase = readable_join(systems[:5]) or "the approved solution components"
        env_phrase = readable_join(environments) or "the agreed delivery environments"
        slides.append(
            slide_spec(
                len(slides) + 1,
                "Solution Architecture Response",
                "Target-state structure and technical operating model",
                "Explain how the target-state architecture addresses the client architecture requirement.",
                architecture_req_ids,
                "architecture diagram",
                prose(
                    f"The proposed approach structures the response around {system_phrase}, with clear service boundaries and deployment responsibilities across {env_phrase}. "
                    "This addresses the target-state requirement by defining an implementation shape that can absorb future change without weakening operational control or delivery sequencing."
                ),
            )
        )

    integration_req_ids = req_ids_for_categories(requirements, {"integration"})
    if integration_req_ids:
        integration_targets = readable_join([item["target"] for item in integrations]) or "the surrounding enterprise systems"
        slides.append(
            slide_spec(
                len(slides) + 1,
                "Integration Response",
                "How the solution connects to surrounding enterprise platforms",
                "Describe how the response will handle enterprise integration credibly and safely.",
                integration_req_ids,
                "integration diagram",
                prose(
                    f"The response addresses the integration requirement by treating {integration_targets} as explicit interface domains with owned contracts, controlled data exchange, and clear integration accountability. "
                    "Delivery will prioritise API-led connectivity where available, with interface governance and sequencing defined before detailed build commitments are made."
                ),
            )
        )

    security_req_ids = req_ids_for_categories(requirements, {"security"})
    if security_req_ids:
        control_phrase = readable_join(controls) or "the required security controls"
        slides.append(
            slide_spec(
                len(slides) + 1,
                "Security and Control Response",
                "Control posture, access model, and auditability",
                "Show how the response addresses control expectations with concrete technical measures.",
                security_req_ids,
                "security-zones",
                prose(
                    f"The proposed approach addresses the control requirement through {control_phrase}, environment separation, and explicit accountability for operational monitoring. "
                    "This keeps the security position grounded in implementable controls rather than in generic assurance language."
                ),
            )
        )

    delivery_req_ids = req_ids_for_categories(requirements, {"delivery", "dependency"})
    if delivery_req_ids:
        slides.append(
            slide_spec(
                len(slides) + 1,
                "Delivery and Sequencing Response",
                "How the workstreams will be sequenced and governed",
                "Translate roadmap and dependency requirements into a delivery response the client can trust.",
                delivery_req_ids,
                "dependency map",
                bullets([f"{item}" for item in dependencies] or ["Delivery sequencing will be aligned to architecture, integration, and testing readiness."]),
            )
        )

    migration_req_ids = req_ids_for_categories(requirements, {"migration"})
    if migration_req_ids or environments:
        linked = migration_req_ids or req_ids_for_categories(requirements, {"architecture", "delivery"})
        slides.append(
            slide_spec(
                len(slides) + 1,
                "Migration and Environment Response",
                "Environment readiness, transition, and release control",
                "Address migration and environment-readiness expectations as part of the response strategy.",
                linked,
                "workflow diagram",
                prose(
                    f"Delivery will stage implementation across {readable_join(environments) or 'the agreed environments'} and align migration decisions to tested cutover criteria, validated data readiness, and controlled release governance. "
                    "This keeps the transition plan technically realistic rather than presentation-only."
                ),
            )
        )

    assumption_req_ids = sorted({req_id for item in assumptions for req_id in item.get("linked_requirement_ids") or []})
    slides.append(
        slide_spec(
            len(slides) + 1,
            "Assumptions and Open Technical Points",
            "Conditions that still need confirmation for a final commitment",
            "Protect the response by making unresolved technical dependencies explicit.",
            assumption_req_ids,
            "None",
            bullets([item["assumption"] for item in assumptions[:5]]),
        )
    )

    if rewritten:
        for slide in slides:
            slide["content"] = strengthen_slide_content(slide)
            slide["red_team_rewritten"] = True

    model["slides"] = slides
    return slides


def slide_spec(number: int, title: str, subtitle: str, response_intent: str, linked_requirement_ids: list[str], visual: str, content: dict[str, object]) -> dict[str, object]:
    return {
        "slide_number": number,
        "title": title,
        "subtitle": subtitle,
        "response_intent": response_intent,
        "linked_requirement_ids": list(dict.fromkeys(linked_requirement_ids)),
        "visual": visual,
        **content,
    }


def prose(text: str) -> dict[str, object]:
    return {"content_type": "prose", "content": text.strip()}


def bullets(items: list[str]) -> dict[str, object]:
    filtered = [item.strip() for item in items if item and item.strip()]
    return {"content_type": "bullets", "content": filtered}


def strengthen_slide_content(slide: dict[str, object]) -> object:
    if slide.get("content_type") == "bullets":
        bullets_content = [str(item) for item in slide.get("content") or []]
        if len(bullets_content) > 3:
            return bullets_content[:3]
        return bullets_content
    content_text = str(slide.get("content") or "")
    if not content_text.startswith("The proposed approach") and not content_text.startswith("Delivery will") and not content_text.startswith("The response addresses"):
        return f"The proposed approach {content_text[:1].lower() + content_text[1:]}"
    return content_text


def render_slide_pack_markdown(model: dict[str, object]) -> str:
    slides = list(model.get("slides") or build_slide_specs(model))
    lines = [
        "Slide Pack - RFP Response Draft\n",
        "This file is generated from the approved architecture model and is intended to be refined in VS Code without losing traceability.",
        "",
        "Wording rules:",
        "- Avoid default first-person phrasing such as we, our, or we'll unless the user explicitly wants that tone.",
        "- Prefer consulting-firm response wording such as 'The proposed approach', 'The response addresses', or 'Delivery will'.",
        "- Use bullets only where they improve scan value.",
        "- Keep short prose or speaker-ready text where explanation is clearer than bullets.",
        "",
    ]
    for slide in slides:
        lines.append(f"## Slide {slide['slide_number']}: {slide['title']}")
        lines.append(f"Subtitle: {slide['subtitle']}")
        lines.append(f"RFP response intent: {slide['response_intent']}")
        linked = ", ".join(slide.get("linked_requirement_ids") or []) or "None"
        lines.append(f"Linked requirement IDs: {linked}")
        lines.append(f"Recommended visual: {slide['visual']}")
        lines.append("")
        lines.append("Content:")
        if slide.get("content_type") == "bullets":
            for item in slide.get("content") or []:
                lines.append(f"- {item}")
        else:
            lines.append(str(slide.get("content") or ""))
        lines.append("")
    return "\n".join(lines).strip() + "\n"


def build_diagram_specs(model: dict[str, object]) -> list[dict[str, object]]:
    systems = list(model.get("systems") or [])
    integrations = list(model.get("integrations") or [])
    environments = list(model.get("environments") or [])
    controls = list(model.get("controls") or [])
    dependencies = list(model.get("dependencies") or [])
    requirements = as_requirement_dicts(model)

    specs: list[dict[str, object]] = []

    if systems:
        node_map = {slug(item["name"]): {"id": slug(item["name"]), "label": item["name"]} for item in systems}
        edges = []
        for integration in integrations:
            source = slug(integration["source"])
            target = slug(integration["target"])
            if source in node_map and target in node_map:
                edges.append(
                    {
                        "source": source,
                        "target": target,
                        "source_label": integration["source"],
                        "target_label": integration["target"],
                        "label": integration.get("method", "Interface"),
                    }
                )
        specs.append({"slug": "target-state-architecture", "title": "Target-State Solution Architecture", "direction": "LR", "nodes": list(node_map.values()), "edges": edges or chain_edges(list(node_map))})

    if integrations:
        integration_nodes: dict[str, dict[str, str]] = {}
        integration_edges: list[dict[str, str]] = []
        for integration in integrations:
            for endpoint in (integration["source"], integration["target"]):
                integration_nodes[slug(endpoint)] = {"id": slug(endpoint), "label": endpoint}
            integration_edges.append(
                {
                    "source": slug(integration["source"]),
                    "target": slug(integration["target"]),
                    "source_label": integration["source"],
                    "target_label": integration["target"],
                    "label": integration.get("method", "Interface"),
                }
            )
        specs.append({"slug": "integration-landscape", "title": "Integration Landscape", "direction": "LR", "nodes": list(integration_nodes.values()), "edges": integration_edges})

    if controls:
        control_nodes = [{"id": "solution-platform", "label": "Solution Platform"}, {"id": "shared-data-services", "label": "Shared Data Services"}]
        control_nodes.extend({"id": slug(item["name"]), "label": item["name"]} for item in controls)
        control_edges = [{"source": slug(item["name"]), "target": "solution-platform", "label": "Control"} for item in controls]
        specs.append({"slug": "security-zones", "title": "Security Zones and Trust Boundaries", "direction": "TD", "nodes": dedupe_nodes(control_nodes), "edges": control_edges})

    if environments:
        env_nodes = [{"id": slug(item["name"]), "label": item["name"]} for item in environments]
        specs.append({"slug": "deployment-topology", "title": "Deployment and Environment Topology", "direction": "LR", "nodes": env_nodes, "edges": chain_edges([node["id"] for node in env_nodes])})

    if dependencies:
        dep_nodes = [{"id": slug(item["name"]), "label": item["name"]} for item in dependencies]
        specs.append({"slug": "dependency-map", "title": "Delivery Dependencies", "direction": "TD", "nodes": dep_nodes, "edges": chain_edges([node["id"] for node in dep_nodes])})

    if not specs and requirements:
        specs.append(
            {
                "slug": "response-landscape",
                "title": "Response Landscape",
                "direction": "TD",
                "nodes": [{"id": slug(item["req_id"]), "label": item["category"].title()} for item in requirements],
                "edges": chain_edges([slug(item["req_id"]) for item in requirements]),
            }
        )

    model["diagram_specs"] = specs
    return specs


def render_visual_plan_markdown(model: dict[str, object]) -> str:
    specs = list(model.get("diagram_specs") or build_diagram_specs(model))
    lines = [
        "Visual Plan\n",
        "Status: Evidence-driven diagram planning generated from the approved architecture model.",
        "",
        "Diagram spec source: outputs/diagrams/diagram-specs.json",
        "",
        "Recommended diagram set:",
    ]
    for spec in specs:
        lines.append(f"- {spec['title']} ({spec['slug']})")
    lines.append("")
    lines.append("Rules:")
    lines.append("- use more than one diagram family when justified")
    lines.append("- use approved plain text labels only: no <br> and no inline HTML")
    lines.append("- keep diagram content tied to systems, integrations, environments, controls, and dependencies recorded in the approved architecture model")
    return "\n".join(lines).strip() + "\n"


def write_diagram_artifacts(diagrams_dir: Path, model: dict[str, object]) -> list[Path]:
    diagrams_dir.mkdir(parents=True, exist_ok=True)
    for existing_markdown in diagrams_dir.glob("*.md"):
        existing_markdown.unlink()
    specs = list(model.get("diagram_specs") or build_diagram_specs(model))
    created: list[Path] = []
    specs_path = diagrams_dir / "diagram-specs.json"
    specs_path.write_text(json.dumps(specs, indent=2), encoding="utf-8")
    created.append(specs_path)
    for index, spec in enumerate(specs, start=1):
        path = diagrams_dir / f"{index:02d}-{spec['slug']}.md"
        mermaid = render_mermaid_from_spec(spec)
        path.write_text(
            "\n".join(
                [
                    f"# {spec['title']}",
                    "",
                    "```mermaid",
                    mermaid,
                    "```",
                    "",
                    "Notes:",
                    "- Diagram generated from approved architecture-model.json.",
                    "- Plain text labels only.",
                ]
            )
            + "\n",
            encoding="utf-8",
        )
        created.append(path)
    return created


def render_mermaid_from_spec(spec: dict[str, object]) -> str:
    direction = spec.get("direction", "TD")
    lines = [f"graph {direction}"]
    nodes = spec.get("nodes") or []
    edges = spec.get("edges") or []
    for node in nodes:
        lines.append(f"    {node['id']}[{sanitize_label(str(node['label']))}]")
    for edge in edges:
        label = sanitize_label(str(edge.get("label") or ""))
        connector = f" -->|{label}| " if label else " --> "
        lines.append(f"    {edge['source']}{connector}{edge['target']}")
    return "\n".join(lines)


def build_coverage_rows(model: dict[str, object]) -> list[CoverageRow]:
    requirements = as_requirement_dicts(model)
    slides = list(model.get("slides") or [])
    rows: list[CoverageRow] = []
    for requirement in requirements:
        req_id = requirement["req_id"]
        linked_slides = [slide for slide in slides if req_id in slide.get("linked_requirement_ids", [])]
        if not linked_slides:
            status = "not covered"
        elif all("assumption" in slide["title"].lower() for slide in linked_slides):
            status = "assumption-based"
        elif any(slide["title"] not in SUMMARY_TITLES for slide in linked_slides):
            status = "covered"
        else:
            status = "partial"
        slide_refs = "; ".join(f"Slide {slide['slide_number']}: {slide['title']}" for slide in linked_slides) or "No mapped slide"
        rows.append(
            CoverageRow(
                req_id=req_id,
                requirement=requirement["text"],
                category=requirement["category"],
                status=status,
                evidence=slide_refs,
            )
        )
    return rows


def render_coverage_matrix_markdown(rows: Iterable[CoverageRow]) -> str:
    rows = list(rows)
    lines = ["Coverage Matrix\n"]
    if not rows:
        lines.append("No extracted requirements were available to map.\n")
        return "\n".join(lines)
    for row in rows:
        lines.append(f"{row.req_id} | {row.category} | {row.status} | {row.evidence}")
        lines.append(f"  Requirement: {row.requirement}")
        lines.append(f"  Slide references: {row.evidence}")
        lines.append("")
    return "\n".join(lines).strip() + "\n"


def run_red_team_rewrite(model: dict[str, object], current_slide_pack_text: str | None = None) -> tuple[dict[str, object], str, bool]:
    current_slide_pack_text = current_slide_pack_text or ""
    findings: list[str] = []
    rewrite_applied = False
    if current_slide_pack_text:
        lowered = current_slide_pack_text.lower()
        if any(phrase in lowered for phrase in WEAK_PHRASES) or "we will" in lowered:
            findings.append("Existing slide-pack wording was generic or first-person and was regenerated from the approved architecture model.")
            rewrite_applied = True
        if "linked requirement ids:" not in lowered or "rfp response intent:" not in lowered:
            findings.append("Existing slide-pack structure lacked requirement traceability and was regenerated with explicit slide-to-requirement mapping.")
            rewrite_applied = True
    else:
        findings.append("Slide-pack output was missing and was regenerated from the approved architecture model.")
        rewrite_applied = True

    if rewrite_applied:
        slides = build_slide_specs(model, rewritten=True)
        model["slides"] = slides
        findings.append("Rewrite actions applied: regenerated slide content, refreshed diagram specs, and rebuilt coverage from the approved architecture model.")
    else:
        if not model.get("slides"):
            model["slides"] = build_slide_specs(model)
        findings.append("No slide-pack rewrite was required; existing editor-authored slide content was preserved while diagrams and coverage were refreshed from the approved architecture model.")

    specs = build_diagram_specs(model)
    model["diagram_specs"] = specs
    coverage_rows = build_coverage_rows(model)
    findings.append(f"Coverage outcome after rewrite: {sum(1 for row in coverage_rows if row.status == 'covered')} covered, {sum(1 for row in coverage_rows if row.status == 'partial')} partial, {sum(1 for row in coverage_rows if row.status == 'assumption-based')} assumption-based, {sum(1 for row in coverage_rows if row.status == 'not covered')} not covered.")
    report = "Red-Team Rewrite Findings\n\n" + "\n".join(f"- {item}" for item in findings) + "\n"
    return model, report, rewrite_applied


def as_requirement_dicts(model: dict[str, object]) -> list[dict[str, str]]:
    payload = model.get("requirements") or []
    return [item for item in payload if isinstance(item, dict)]


def req_ids_for_categories(requirements: list[dict[str, str]], categories: set[str]) -> list[str]:
    return [item["req_id"] for item in requirements if item.get("category") in categories]


def summarise_requirement_categories(requirements: list[dict[str, str]], categories: set[str]) -> str:
    matched = [item["text"] for item in requirements if item.get("category") in categories]
    if not matched:
        return "No extracted driver recorded"
    if len(matched) == 1:
        return matched[0]
    return "; ".join(matched[:2])


def readable_join(items: list[str]) -> str:
    items = [item for item in items if item]
    if not items:
        return ""
    if len(items) == 1:
        return items[0]
    if len(items) == 2:
        return f"{items[0]} and {items[1]}"
    return ", ".join(items[:-1]) + f", and {items[-1]}"


def dedupe_dicts(items: list[dict[str, str]], key_fields: tuple[str, ...]) -> list[dict[str, str]]:
    seen: set[tuple[str, ...]] = set()
    unique: list[dict[str, str]] = []
    for item in items:
        key = tuple(str(item.get(field, "")) for field in key_fields)
        if key in seen:
            continue
        seen.add(key)
        unique.append(item)
    return unique


def dedupe_nodes(nodes: list[dict[str, str]]) -> list[dict[str, str]]:
    seen: set[str] = set()
    unique: list[dict[str, str]] = []
    for node in nodes:
        if node["id"] in seen:
            continue
        seen.add(node["id"])
        unique.append(node)
    return unique


def chain_edges(node_ids: list[str]) -> list[dict[str, str]]:
    edges: list[dict[str, str]] = []
    for source, target in zip(node_ids, node_ids[1:]):
        edges.append({"source": source, "target": target, "label": "Flow"})
    return edges


def sanitize_label(text: str) -> str:
    cleaned = re.sub(r"<[^>]+>", " ", text)
    cleaned = cleaned.replace("\n", " ").replace("\r", " ")
    return re.sub(r"\s+", " ", cleaned).strip()


def slug(text: str) -> str:
    value = re.sub(r"[^a-zA-Z0-9]+", "-", text).strip("-").lower()
    return value or "item"
