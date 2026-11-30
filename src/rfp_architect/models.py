from __future__ import annotations

from dataclasses import dataclass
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
    architecture_model_path: Path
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
    "phase_2_requirement_framing": {"agent": "Scribe + Signal", "role": "Requirements and Implied Requirements", "created_attrs": ["requirements_path", "traceability_path", "architecture_model_path"]},
    "phase_3_assumptions": {"agent": "Shield", "role": "Assumptions Guardian", "created_attrs": ["assumptions_path"]},
    "phase_4_storyboard_and_slides": {"agent": "Arc + Forge", "role": "Storyboard and Slide Strategy", "created_attrs": ["slide_pack_path"]},
    "phase_5_visuals_and_diagrams": {"agent": "Lens + Vector", "role": "Visual Strategy and Diagram Generation", "created_attrs": ["visual_plan_path", "diagram_specs_path"]},
    "phase_6_red_team_and_revision": {"agent": "Ledger + Anvil + Beacon", "role": "Coverage, Red Team, and Final Audit", "created_attrs": ["coverage_matrix_path", "red_team_findings_path", "slide_pack_path", "visual_plan_path", "diagram_specs_path"]},
}

LATER_PHASE_OUTPUT_ATTRS = [
    "requirements_path",
    "traceability_path",
    "architecture_model_path",
    "assumptions_path",
    "slide_pack_path",
    "visual_plan_path",
    "coverage_matrix_path",
    "diagram_specs_path",
    "red_team_findings_path",
]
