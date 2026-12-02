from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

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
    source_fragment_ids: list[str] = field(default_factory=list)
    confidence: str | None = None
    client_requirement_id: str | None = None
    mandatory: bool | None = None
    response_expected: str | None = None
    status: str = "active"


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
    technical_requirements_path: Path
    requirements_path: Path
    response_model_path: Path
    assumptions_path: Path
    slide_pack_path: Path
    visual_plan_path: Path
    traceability_path: Path
    coverage_matrix_path: Path
    diagram_specs_path: Path
    specialist_sequence_path: Path
    red_flags_path: Path
    red_team_findings_path: Path
    workflow_status_path: Path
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
    "phase_4_slide_strategy_and_drafting",
    "phase_5_visuals_and_diagrams",
    "phase_6_red_team_and_revision",
]

PHASE_METADATA = {
    "phase_1_workspace_and_extraction_review": {"agent": "Atlas", "role": "RFP Architect", "created_attrs": ["extraction_review_path", "red_flags_path", "specialist_sequence_path", "workflow_status_path"]},
    "phase_2_requirement_framing": {"agent": "Scribe + Signal", "role": "Requirements and Implied Requirements", "created_attrs": ["technical_requirements_path", "requirements_path", "traceability_path", "response_model_path"]},
    "phase_3_assumptions": {"agent": "Atlas + Shield", "role": "Response Design and Assumptions", "created_attrs": ["response_model_path", "assumptions_path"]},
    "phase_4_slide_strategy_and_drafting": {"agent": "Forge", "role": "Slide Strategist", "created_attrs": ["slide_pack_path"]},
    "phase_5_visuals_and_diagrams": {"agent": "Lens + Vector", "role": "Visual Strategy and Diagram Generation", "created_attrs": ["visual_plan_path", "diagram_specs_path"]},
    "phase_6_red_team_and_revision": {"agent": "Ledger + Anvil + Beacon", "role": "Coverage, Red Team, and Final Audit", "created_attrs": ["coverage_matrix_path", "red_team_findings_path", "slide_pack_path", "visual_plan_path", "diagram_specs_path"]},
}

LATER_PHASE_OUTPUT_ATTRS = [
    "technical_requirements_path",
    "requirements_path",
    "traceability_path",
    "response_model_path",
    "assumptions_path",
    "slide_pack_path",
    "visual_plan_path",
    "coverage_matrix_path",
    "diagram_specs_path",
    "red_team_findings_path",
]
