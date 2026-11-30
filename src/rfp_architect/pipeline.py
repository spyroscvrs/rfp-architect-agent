from __future__ import annotations

import csv
import json
import re
from dataclasses import dataclass
from html import unescape
from pathlib import Path
from typing import Iterable

from .workspace import output_paths_for_workspace, workspace_is_initialized

TEXT_SUFFIXES = {
    ".txt",
    ".md",
    ".csv",
    ".json",
    ".yaml",
    ".yml",
    ".html",
    ".htm",
    ".vtt",
}

MARKITDOWN_SUFFIXES = {
    ".pdf",
    ".docx",
    ".doc",
    ".pptx",
    ".ppt",
    ".xlsx",
    ".xls",
    ".png",
    ".jpg",
    ".jpeg",
    ".epub",
    ".msg",
    ".xml",
    ".zip",
}

REQUIREMENT_PATTERNS = [
    r"\bmust\b",
    r"\bshall\b",
    r"\brequired\b",
    r"\brequire\b",
    r"\bshould\b",
    r"\bneed(?:s|ed)?\b",
    r"\bexpects?\b",
]

NON_REQUIREMENT_HINTS = (
    "response will be delivered",
    "this proposal",
    "our response",
)

PRIORITY_SIGNAL_PATTERNS = [
    r"\bemphasis\b",
    r"\bimportant\b",
    r"\bcritical\b",
    r"\bpriority\b",
    r"\bkey focus\b",
    r"\bfocus area\b",
    r"\bstrategic objective\b",
    r"\bevaluation criterion\b",
]

CATEGORY_DEFINITIONS = [
    {
        "name": "dependency",
        "keywords": ("dependency map", "dependencies", "dependency", "sequencing", "workstream"),
        "coverage_tokens": ("dependenc",),
        "suggested_visual": "dependency map",
        "starter_slide": "Dependencies and Sequencing",
    },
    {
        "name": "delivery",
        "keywords": ("roadmap", "phase", "delivery milestone", "timeline", "milestone"),
        "coverage_tokens": ("roadmap", "delivery", "phase"),
        "suggested_visual": "roadmap",
        "starter_slide": "Delivery Roadmap",
    },
    {
        "name": "integration",
        "keywords": ("integration", "api", "interface", "erp", "crm", "integrate"),
        "coverage_tokens": ("integration",),
        "suggested_visual": "integration diagram",
        "starter_slide": "Integration Approach",
    },
    {
        "name": "security",
        "keywords": ("security", "access control", "audit", "auditability", "identity", "compliance", "role-based"),
        "coverage_tokens": ("security", "control"),
        "suggested_visual": "heat map",
        "starter_slide": "Security and Controls",
    },
    {
        "name": "migration",
        "keywords": ("migration", "cutover", "legacy", "current-state", "current state", "data migration"),
        "coverage_tokens": ("migration", "cutover", "transition"),
        "suggested_visual": "workflow diagram",
        "starter_slide": "Migration and Transition",
    },
    {
        "name": "architecture",
        "keywords": (
            "architecture",
            "target-state",
            "target state",
            "landscape",
            "resilience",
            "high availability",
            "scalability",
            "future acquisition",
            "future acquisitions",
            "onboarding",
            "24x7",
        ),
        "coverage_tokens": ("architecture", "landscape"),
        "suggested_visual": "architecture diagram",
        "starter_slide": "Proposed Solution Architecture",
    },
    {
        "name": "governance",
        "keywords": ("governance", "team", "collaboration", "decision-making", "operating model", "training", "support model"),
        "coverage_tokens": ("governance", "operating model", "team"),
        "suggested_visual": "operating model view",
        "starter_slide": "Governance and Delivery Model",
    },
]


@dataclass(slots=True)
class DocumentRecord:
    path: str
    suffix: str
    status: str
    content: str
    extraction_method: str
    artifact_path: str | None = None
    structured_artifact_path: str | None = None
    structured_content: dict[str, object] | None = None

    def public_dict(self) -> dict[str, object]:
        return {
            "path": self.path,
            "suffix": self.suffix,
            "status": self.status,
            "content": self.content,
            "extraction_method": self.extraction_method,
            "artifact_path": self.artifact_path,
            "structured_artifact_path": self.structured_artifact_path,
        }


@dataclass(slots=True)
class Requirement:
    req_id: str
    kind: str
    category: str
    text: str
    source_path: str
    source_excerpt: str


@dataclass(slots=True)
class CoverageRow:
    req_id: str
    requirement: str
    category: str
    status: str
    evidence: str


@dataclass(slots=True)
class SpecialistPass:
    step: int
    phase: str
    agent: str
    persona: str
    purpose: str
    artifacts_reviewed: list[str]
    output_focus: str


@dataclass(slots=True)
class RedFlag:
    severity: str
    title: str
    detail: str


@dataclass(slots=True)
class AnalysisResult:
    workspace: Path
    requirements_path: Path
    assumptions_path: Path
    slide_pack_path: Path
    visual_plan_path: Path
    traceability_path: Path
    coverage_matrix_path: Path
    specialist_sequence_path: Path
    red_flags_path: Path
    workflow_status_path: Path
    copilot_runbook_path: Path
    extraction_review_path: Path


class MarkItDownExtractor:
    def __init__(self) -> None:
        self._converter = None
        try:
            from markitdown import MarkItDown  # type: ignore
        except Exception:
            MarkItDown = None  # type: ignore

        if MarkItDown is not None:
            try:
                self._converter = MarkItDown(enable_plugins=False)
            except Exception:
                self._converter = None

    @property
    def available(self) -> bool:
        return self._converter is not None

    def extract(self, path: Path) -> dict[str, object] | None:
        if not self._converter:
            return None
        try:
            result = self._converter.convert_local(path.resolve())
            markdown = str(
                getattr(result, "markdown", None)
                or getattr(result, "text_content", None)
                or ""
            ).strip()
            if not markdown:
                return None
            document_json = {
                "backend": "markitdown",
                "conversion_api": "convert_local",
                "plugins_enabled": False,
                "title": str(getattr(result, "title", "") or "").strip(),
                "source_path": str(path),
                "markdown_char_count": len(markdown),
                "text_preview": markdown[:1000],
            }
            return {"markdown": markdown, "document_json": document_json}
        except Exception:
            return None


def analyze_workspace(workspace: Path, title: str | None = None) -> AnalysisResult:
    workspace = Path(workspace)
    if not workspace_is_initialized(workspace):
        raise RuntimeError(f"Run doctor {workspace} before analyze so the workspace is created in the doctor phase.")
    extracted_dir = workspace / "working" / "extracted"
    diagrams_dir = workspace / "outputs" / "diagrams"
    diagrams_dir.mkdir(parents=True, exist_ok=True)

    documents = load_documents(workspace / "inputs" / "raw")
    write_extracted_artifacts(documents, extracted_dir)
    requirements = extract_requirements(documents)
    specialist_passes = build_specialist_pass_sequence()
    red_flags = build_preparation_red_flags(documents, requirements)

    output_paths = output_paths_for_workspace(workspace)
    requirements_path = output_paths["requirements_path"]
    assumptions_path = output_paths["assumptions_path"]
    slide_pack_path = output_paths["slide_pack_path"]
    visual_plan_path = output_paths["visual_plan_path"]
    traceability_path = output_paths["traceability_path"]
    coverage_matrix_path = output_paths["coverage_matrix_path"]
    specialist_sequence_path = output_paths["specialist_sequence_path"]
    red_flags_path = output_paths["red_flags_path"]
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
        assumptions_path=assumptions_path,
        slide_pack_path=slide_pack_path,
        visual_plan_path=visual_plan_path,
        traceability_path=traceability_path,
        coverage_matrix_path=coverage_matrix_path,
        specialist_sequence_path=specialist_sequence_path,
        red_flags_path=red_flags_path,
        workflow_status_path=workflow_status_path,
        copilot_runbook_path=copilot_runbook_path,
        extraction_review_path=extraction_review_path,
    )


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
        "user_confirmation_required": True,
        "extracted_document_count": len(documents),
        "candidate_requirement_count": len(requirements),
        "blocking_red_flag_count": sum(1 for flag in red_flags if flag.severity == "blocking"),
        "warning_red_flag_count": sum(1 for flag in red_flags if flag.severity != "blocking"),
        "next_steps": [
            "Open outputs/review/copilot-runbook.md in VS Code.",
            "Complete Phase 1 only, then stop and review the extracted evidence.",
            "Wait for explicit user approval before moving into the next major drafting phase.",
        ],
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
        f"Target slide count: {estimate_target_slide_count(requirements)}",
        "",
        "Suggested technical slide sequence:",
        "",
    ]
    for index, slide in enumerate(slide_outline, start=1):
        lines.append(f"Slide {index}: {slide['title']}")
        lines.append(f"  Focus: {slide['focus']}")
        lines.append(f"  Visual: {slide['visual']}")
        lines.append("  Drafting note: make the content response-ready and technically specific, not generic or procurement-led.")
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
        "Announce the active agent, create outputs/slide-pack.md, and draft a richer technology-focused slide pack that scales with the RFP size. Favor solution architecture, integration, security, engineering, deployment, migration, and development approach. Stop after this phase.",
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


def path_resolves_within(root: Path, candidate: Path) -> bool:
    try:
        candidate.resolve().relative_to(root.resolve())
        return True
    except ValueError:
        return False


def load_documents(raw_dir: Path) -> list[DocumentRecord]:
    extractor = MarkItDownExtractor()
    documents: list[DocumentRecord] = []
    resolved_raw_dir = raw_dir.resolve()

    for path in sorted(raw_dir.rglob("*")):
        if not path.is_file():
            continue
        if not path_resolves_within(resolved_raw_dir, path):
            documents.append(
                DocumentRecord(
                    path=str(path),
                    suffix=path.suffix.lower(),
                    status="placeholder",
                    content=(
                        f"File {path.name} resolves outside inputs/raw and was skipped for safety. "
                        "Copy the file into the workspace or add a reviewed sidecar text file inside inputs/raw before analysis."
                    ),
                    extraction_method="path-guard",
                )
            )
            continue
        if is_sidecar_file(path):
            continue

        suffix = path.suffix.lower()
        if suffix in TEXT_SUFFIXES:
            content = read_text_document(path)
            documents.append(
                DocumentRecord(
                    path=str(path),
                    suffix=suffix,
                    status="extracted",
                    content=content.strip(),
                    extraction_method="native-text",
                )
            )
            continue

        sidecar = find_sidecar_text(path)
        if sidecar:
            documents.append(
                DocumentRecord(
                    path=str(path),
                    suffix=suffix,
                    status="extracted",
                    content=read_text_document(sidecar).strip(),
                    extraction_method="sidecar-text",
                )
            )
            continue

        if suffix in MARKITDOWN_SUFFIXES and extractor.available:
            payload = extractor.extract(path)
            if payload:
                structured_content = payload.get("document_json")
                documents.append(
                    DocumentRecord(
                        path=str(path),
                        suffix=suffix,
                        status="extracted",
                        content=str(payload.get("markdown", "")).strip(),
                        extraction_method="markitdown",
                        structured_content=structured_content if isinstance(structured_content, dict) else None,
                    )
                )
                continue

        documents.append(
            DocumentRecord(
                path=str(path),
                suffix=suffix,
                status="placeholder",
                content=(
                    f"File {path.name} was detected but not text-extracted in this run. "
                    "MarkItDown is required for this toolkit. If one file still fails on a prepared workstation, add a sidecar text file such as <file>.txt or <file>.md for that document."
                ),
                extraction_method="placeholder",
            )
        )
    return documents


def write_extracted_artifacts(documents: list[DocumentRecord], extracted_dir: Path) -> None:
    extracted_dir.mkdir(parents=True, exist_ok=True)
    for index, document in enumerate(documents, start=1):
        safe_stem = slugify_source_name(Path(document.path).name)
        artifact_name = f"{index:03d}-{safe_stem}.md"
        artifact_path = extracted_dir / artifact_name
        artifact_path.write_text(document.content or "", encoding="utf-8")
        document.artifact_path = str(artifact_path)

        if document.structured_content is not None:
            structured_name = f"{index:03d}-{safe_stem}.json"
            structured_path = extracted_dir / structured_name
            structured_path.write_text(json.dumps(document.structured_content, indent=2), encoding="utf-8")
            document.structured_artifact_path = str(structured_path)


def is_sidecar_file(path: Path) -> bool:
    if path.suffix.lower() not in {".txt", ".md"}:
        return False
    candidate = Path(str(path)[: -len(path.suffix)])
    return candidate.suffix.lower() in MARKITDOWN_SUFFIXES and candidate.exists()


def find_sidecar_text(path: Path) -> Path | None:
    candidates = [
        Path(f"{path}.txt"),
        Path(f"{path}.md"),
        path.with_suffix(".txt"),
        path.with_suffix(".md"),
    ]
    for candidate in candidates:
        if candidate.exists() and candidate.is_file():
            return candidate
    return None


def read_text_document(path: Path) -> str:
    suffix = path.suffix.lower()
    raw = path.read_text(encoding="utf-8", errors="ignore")
    if suffix == ".csv":
        return csv_to_markdown(raw)
    if suffix in {".html", ".htm"}:
        return html_to_text(raw)
    if suffix == ".json":
        return json_to_text(raw)
    return raw


def csv_to_markdown(raw: str) -> str:
    rows = list(csv.reader(raw.splitlines()))
    if not rows:
        return ""
    width = max(len(row) for row in rows)
    normalized = [row + [""] * (width - len(row)) for row in rows]
    header = normalized[0]
    separator = ["---"] * width
    body = normalized[1:]
    markdown_rows = [header, separator, *body]
    return "\n".join("| " + " | ".join(cell.strip() for cell in row) + " |" for row in markdown_rows)


def html_to_text(raw: str) -> str:
    text = re.sub(r"<script[\s\S]*?</script>", " ", raw, flags=re.IGNORECASE)
    text = re.sub(r"<style[\s\S]*?</style>", " ", text, flags=re.IGNORECASE)
    text = re.sub(r"<[^>]+>", " ", text)
    text = unescape(text)
    return re.sub(r"\s+", " ", text).strip()


def json_to_text(raw: str) -> str:
    try:
        data = json.loads(raw)
    except json.JSONDecodeError:
        return raw
    flattened: list[str] = []
    flatten_json(data, flattened)
    return "\n".join(flattened)


def flatten_json(value: object, lines: list[str], prefix: str = "") -> None:
    if isinstance(value, dict):
        for key, nested in value.items():
            next_prefix = f"{prefix}.{key}" if prefix else str(key)
            flatten_json(nested, lines, next_prefix)
    elif isinstance(value, list):
        for index, nested in enumerate(value, start=1):
            next_prefix = f"{prefix}[{index}]" if prefix else f"[{index}]"
            flatten_json(nested, lines, next_prefix)
    else:
        lines.append(f"{prefix}: {value}")


def extract_requirements(documents: Iterable[DocumentRecord]) -> list[Requirement]:
    requirements: list[Requirement] = []
    seen: set[tuple[str, str, str]] = set()
    counter = 1
    for document in documents:
        if document.status != "extracted":
            continue
        for sentence in split_sentences(document.content):
            normalized = normalize_sentence(sentence)
            if not normalized:
                continue
            if is_requirement_sentence(normalized):
                category = categorize_sentence(sentence)
                key = ("explicit", category, normalized)
                if key not in seen:
                    seen.add(key)
                    requirements.append(
                        Requirement(
                            req_id=f"REQ-{counter:03d}",
                            kind="explicit",
                            category=category,
                            text=sentence.strip(),
                            source_path=document.path,
                            source_excerpt=sentence.strip(),
                        )
                    )
                    counter += 1
            if not is_priority_signal_sentence(normalized):
                continue
            for category in infer_priority_categories(sentence):
                key = ("implied", category, normalized)
                if key in seen:
                    continue
                seen.add(key)
                requirements.append(
                    Requirement(
                        req_id=f"REQ-{counter:03d}",
                        kind="implied",
                        category=category,
                        text=sentence.strip(),
                        source_path=document.path,
                        source_excerpt=sentence.strip(),
                    )
                )
                counter += 1
    return requirements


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


def split_sentences(text: str) -> list[str]:
    cleaned = re.sub(r"\s+", " ", text).strip()
    if not cleaned:
        return []
    chunks = re.split(r"(?<=[.!?])\s+", cleaned)
    return [chunk.strip() for chunk in chunks if chunk.strip()]


def normalize_sentence(sentence: str) -> str:
    return re.sub(r"\s+", " ", sentence.strip().lower())


def slugify_source_name(name: str) -> str:
    slug = re.sub(r"[^a-zA-Z0-9]+", "-", name).strip("-").lower()
    return slug or "document"


def is_requirement_sentence(sentence: str) -> bool:
    if any(hint in sentence for hint in NON_REQUIREMENT_HINTS):
        return False
    return any(re.search(pattern, sentence, flags=re.IGNORECASE) for pattern in REQUIREMENT_PATTERNS)


def categorize_sentence(sentence: str) -> str:
    lowered = sentence.lower()
    scores: dict[str, int] = {}
    for definition in CATEGORY_DEFINITIONS:
        matches = sum(1 for token in definition["keywords"] if token in lowered)
        if matches:
            scores[definition["name"]] = matches
    if not scores:
        return "general"
    priority = ["architecture", "integration", "security", "dependency", "delivery", "governance", "migration", "general"]
    return max(scores, key=lambda name: (scores[name], -priority.index(name) if name in priority else -999))


def is_priority_signal_sentence(sentence: str) -> bool:
    return any(re.search(pattern, sentence, flags=re.IGNORECASE) for pattern in PRIORITY_SIGNAL_PATTERNS)


def infer_priority_categories(sentence: str) -> list[str]:
    lowered = sentence.lower()
    categories = [definition["name"] for definition in CATEGORY_DEFINITIONS if any(token in lowered for token in definition["keywords"])]
    if not categories:
        return ["architecture"]
    if "architecture" not in categories and any(token in lowered for token in ("resilience", "future acquisition", "future acquisitions", "scalability", "onboarding", "24x7")):
        categories.append("architecture")
    return list(dict.fromkeys(categories))
