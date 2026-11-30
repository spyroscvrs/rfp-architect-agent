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


@dataclass(slots=True)
class PhaseRunResult:
    phase: str
    created_paths: list[Path]
    workflow_status_path: Path


PHASE_SEQUENCE = [
    "phase_1_workspace_and_extraction_review",
    "phase_2_requirement_framing",
    "phase_3_assumptions",
    "phase_4_storyboard_and_slides",
    "phase_5_visuals_and_diagrams",
    "phase_6_red_team_and_revision",
]

PHASE_METADATA = {
    "phase_1_workspace_and_extraction_review": {"agent": "Atlas", "role": "Workflow Conductor", "created_attrs": ["extraction_review_path", "red_flags_path", "specialist_sequence_path", "workflow_status_path", "copilot_runbook_path"]},
    "phase_2_requirement_framing": {"agent": "Scribe + Signal", "role": "Requirements and Implied Requirements", "created_attrs": ["requirements_path", "traceability_path"]},
    "phase_3_assumptions": {"agent": "Shield", "role": "Assumptions Guardian", "created_attrs": ["assumptions_path"]},
    "phase_4_storyboard_and_slides": {"agent": "Arc + Forge", "role": "Storyboard and Slide Strategy", "created_attrs": ["slide_pack_path"]},
    "phase_5_visuals_and_diagrams": {"agent": "Lens + Vector", "role": "Visual Strategy and Diagram Generation", "created_attrs": ["visual_plan_path"]},
    "phase_6_red_team_and_revision": {"agent": "Ledger + Anvil + Beacon", "role": "Coverage, Red Team, and Final Audit", "created_attrs": ["coverage_matrix_path"]},
}

LATER_PHASE_OUTPUT_ATTRS = [
    "requirements_path",
    "traceability_path",
    "assumptions_path",
    "slide_pack_path",
    "visual_plan_path",
    "coverage_matrix_path",
]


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
    reset_later_phase_outputs(workspace)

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


def load_documents_from_manifest(workspace: Path) -> list[DocumentRecord]:
    manifest_path = workspace / "working" / "extracted" / "documents.json"
    if not manifest_path.exists():
        raise RuntimeError(f"Run analyze {workspace} first so extracted evidence exists before phase execution.")
    payload = json.loads(manifest_path.read_text(encoding="utf-8"))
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
        for file_path in diagrams_dir.glob("*.md"):
            file_path.unlink()


def workflow_status_path_for(workspace: Path) -> Path:
    return output_paths_for_workspace(workspace)["workflow_status_path"]


def load_workflow_status(workspace: Path) -> dict[str, object]:
    status_path = workflow_status_path_for(workspace)
    if not status_path.exists():
        raise RuntimeError(f"Run analyze {workspace} first so workflow status exists.")
    return json.loads(status_path.read_text(encoding="utf-8"))


def save_workflow_status(workspace: Path, status: dict[str, object]) -> Path:
    status_path = workflow_status_path_for(workspace)
    status_path.write_text(json.dumps(status, indent=2), encoding="utf-8")
    return status_path


def next_phase_after(phase: str) -> str | None:
    try:
        index = PHASE_SEQUENCE.index(phase)
    except ValueError as exc:
        raise RuntimeError(f"Unknown phase: {phase}") from exc
    if index + 1 >= len(PHASE_SEQUENCE):
        return None
    return PHASE_SEQUENCE[index + 1]


def workflow_next_steps(current_phase: str, next_phase: str | None, awaiting_approval: bool) -> list[str]:
    steps = ["Open outputs/review/copilot-runbook.md in VS Code."]
    if awaiting_approval:
        steps.append(f"Review {current_phase}, then approve it before any later runtime phase can run.")
        if next_phase:
            steps.append(f"After approval, run {next_phase} from the CLI or the matching VS Code task.")
        else:
            steps.append("After approval, treat the pack as ready for human review and final refinement.")
    else:
        if next_phase:
            steps.append(f"Run {next_phase} from the CLI or the matching VS Code task.")
        else:
            steps.append("All runtime phases are complete. Perform the final human review.")
    return steps


def approve_current_phase(workspace: Path) -> Path:
    workspace = Path(workspace)
    status = load_workflow_status(workspace)
    if not status.get("user_confirmation_required"):
        raise RuntimeError("No pending phase approval is required right now.")
    current_phase = str(status.get("current_phase"))
    approved_value = status.get("approved_phases", [])
    approved_phases = list(approved_value) if isinstance(approved_value, list) else []
    if current_phase not in approved_phases:
        approved_phases.append(current_phase)
    status["approved_phases"] = approved_phases
    status["user_confirmation_required"] = False
    status["phase_state"] = "approved"
    next_phase = next_phase_after(current_phase)
    status["next_phase"] = next_phase
    status["allowed_actions"] = ([f"run-phase {next_phase}"] if next_phase else [])
    status["next_steps"] = workflow_next_steps(current_phase, next_phase, awaiting_approval=False)
    return save_workflow_status(workspace, status)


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

    if phase == "phase_2_requirement_framing":
        output_paths["requirements_path"].write_text(render_requirements(requirements), encoding="utf-8")
        output_paths["traceability_path"].write_text(json.dumps(traceability_payload(requirements), indent=2), encoding="utf-8")
        created_paths.extend([output_paths["requirements_path"], output_paths["traceability_path"]])
    elif phase == "phase_3_assumptions":
        output_paths["assumptions_path"].write_text(render_assumptions_scaffold(requirements), encoding="utf-8")
        created_paths.append(output_paths["assumptions_path"])
    elif phase == "phase_4_storyboard_and_slides":
        output_paths["slide_pack_path"].write_text(render_slide_pack_scaffold(requirements), encoding="utf-8")
        created_paths.append(output_paths["slide_pack_path"])
    elif phase == "phase_5_visuals_and_diagrams":
        visual_plan, _ = build_visual_plan(requirements)
        output_paths["visual_plan_path"].write_text(visual_plan, encoding="utf-8")
        created_paths.append(output_paths["visual_plan_path"])
        created_paths.extend(write_diagram_scaffolds(workspace / "outputs" / "diagrams", requirements))
    elif phase == "phase_6_red_team_and_revision":
        output_paths["coverage_matrix_path"].write_text(render_coverage_matrix(build_pending_coverage_matrix(requirements)), encoding="utf-8")
        created_paths.append(output_paths["coverage_matrix_path"])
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
