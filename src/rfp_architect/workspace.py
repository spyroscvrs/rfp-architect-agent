from __future__ import annotations

from pathlib import Path

ALL_OUTPUTS = [
    {"config_key": "technical_requirements", "attr": "technical_requirements_path", "label": "Technical requirements review", "relative_path": "outputs/technical-requirements.json"},
    {"config_key": "requirements", "attr": "requirements_path", "label": "Requirements", "relative_path": "outputs/requirements.md"},
    {"config_key": "traceability", "attr": "traceability_path", "label": "Traceability", "relative_path": "outputs/traceability.json"},
    {"config_key": "response_model", "attr": "response_model_path", "label": "Response model", "relative_path": "outputs/response-model.json"},
    {"config_key": "response_authoring", "attr": "response_authoring_path", "label": "Response authoring", "relative_path": "outputs/response-authoring.md"},
    {"config_key": "technical_response_model", "attr": "technical_response_model_path", "label": "Technical response model", "relative_path": "outputs/technical-response-model.md"},
    {"config_key": "approved_response_handoff", "attr": "approved_response_handoff_path", "label": "Approved response handoff", "relative_path": "outputs/review/approved-response-handoff.md"},
    {"config_key": "assumptions", "attr": "assumptions_path", "label": "Assumptions", "relative_path": "outputs/assumptions.md"},
    {"config_key": "bidder_proof", "attr": "bidder_proof_path", "label": "Bidder proof", "relative_path": "outputs/bidder-proof.md"},
    {"config_key": "slide_pack", "attr": "slide_pack_path", "label": "Slides", "relative_path": "outputs/slide-pack.md"},
    {"config_key": "visual_plan", "attr": "visual_plan_path", "label": "Visual plan", "relative_path": "outputs/visual-plan.md"},
    {"config_key": "coverage_matrix", "attr": "coverage_matrix_path", "label": "Coverage matrix", "relative_path": "outputs/coverage-matrix.md"},
    {"config_key": "final_submission_pack", "attr": "final_submission_pack_path", "label": "Final submission pack", "relative_path": "outputs/final-submission-pack.md"},
    {"config_key": "diagram_specs", "attr": "diagram_specs_path", "label": "Diagram specs", "relative_path": "outputs/diagrams/diagram-specs.json"},
    {"config_key": "specialist_sequence", "attr": "specialist_sequence_path", "label": "Specialist sequence", "relative_path": "outputs/review/specialist-pass-sequence.md"},
    {"config_key": "extraction_recovery", "attr": "extraction_recovery_path", "label": "Extraction recovery", "relative_path": "outputs/review/extraction-recovery.json"},
    {"config_key": "source_pack_assessment", "attr": "source_pack_assessment_path", "label": "Source pack assessment", "relative_path": "outputs/review/source-pack-assessment.json"},
    {"config_key": "pack_merge_handoff", "attr": "pack_merge_handoff_path", "label": "Pack merge handoff", "relative_path": "outputs/review/pack-merge-handoff.md"},
    {"config_key": "requirement_framing_review", "attr": "requirement_framing_review_path", "label": "Requirement framing review", "relative_path": "outputs/review/requirement-framing-review.md"},
    {"config_key": "implied_requirements_handoff", "attr": "implied_requirements_handoff_path", "label": "Implied requirements handoff", "relative_path": "outputs/review/implied-requirements-handoff.md"},
    {"config_key": "red_flags", "attr": "red_flags_path", "label": "Red flags", "relative_path": "outputs/review/red-flags.md"},
    {"config_key": "red_team_findings", "attr": "red_team_findings_path", "label": "Red-team findings", "relative_path": "outputs/review/red-team-findings.md"},
    {"config_key": "workflow_status", "attr": "workflow_status_path", "label": "Workflow status", "relative_path": "outputs/review/workflow-status.json"},
    {"config_key": "extraction_review", "attr": "extraction_review_path", "label": "Extraction review", "relative_path": "outputs/review/extraction-review.md"},
]

ANALYSIS_OUTPUTS = [
    item
    for item in ALL_OUTPUTS
    if item["attr"]
    in {
        "specialist_sequence_path",
        "red_flags_path",
        "workflow_status_path",
        "extraction_review_path",
        "extraction_recovery_path",
        "source_pack_assessment_path",
        "pack_merge_handoff_path",
        "requirement_framing_review_path",
        "implied_requirements_handoff_path",
    }
]

EXTRACTED_ARTIFACTS = [
    {"label": "Extraction index", "relative_path": "working/extracted/documents.json"},
    {"label": "Extracted markdown", "relative_path": "working/extracted/*.md"},
    {"label": "Extracted structured json", "relative_path": "working/extracted/*.json"},
]

DEFAULT_PROJECT_YAML = """workspace_initialized: true
workspace_owner: rfp-architect
workspace_contract_version: 1
"""

WORKSPACE_DIRS = [
    "inputs/raw",
    "inputs/notes",
    "working/extracted",
    "outputs",
    "outputs/diagrams",
    "outputs/review",
    "config",
]


def output_paths_for_workspace(workspace: Path) -> dict[str, Path]:
    workspace = Path(workspace)
    return {item["attr"]: workspace / item["relative_path"] for item in ALL_OUTPUTS}


def workspace_is_initialized(workspace: Path) -> bool:
    workspace = Path(workspace)
    required_paths = [workspace / relative for relative in WORKSPACE_DIRS]
    return all(path.exists() for path in required_paths) and (workspace / "config" / "project.yaml").exists()


def path_is_symlink_or_junction(path: Path) -> bool:
    if path.is_symlink():
        return True
    is_junction = getattr(path, "is_junction", None)
    if callable(is_junction) and is_junction():
        return True
    try:
        file_attributes = getattr(path.lstat(), "st_file_attributes", 0)
    except (FileNotFoundError, OSError):
        return False
    return bool(file_attributes & 0x400)  # Windows FILE_ATTRIBUTE_REPARSE_POINT


def reject_unsafe_managed_ancestors(workspace: Path, target: Path) -> None:
    workspace = Path(workspace)
    target = Path(target)
    try:
        relative = target.relative_to(workspace)
    except ValueError as exc:
        raise RuntimeError(f"{target}: managed path must stay inside {workspace}.") from exc
    current = workspace
    if path_is_symlink_or_junction(current):
        raise RuntimeError(f"{current}: managed path must not be a symlink or junction.")
    for part in relative.parts:
        current = current / part
        if path_is_symlink_or_junction(current):
            raise RuntimeError(f"{current}: managed path must not be a symlink or junction.")


def validate_managed_workspace_paths(workspace: Path) -> None:
    workspace = Path(workspace)
    reject_unsafe_managed_ancestors(workspace, workspace)
    for relative in WORKSPACE_DIRS:
        managed_dir = workspace / relative
        reject_unsafe_managed_ancestors(workspace, managed_dir)
        if not managed_dir.is_dir():
            raise RuntimeError(f"{managed_dir}: required managed directory is missing.")
    for relative in ("working", "outputs", "config"):
        managed_root = workspace / relative
        for candidate in managed_root.rglob("*"):
            reject_unsafe_managed_ancestors(workspace, candidate)


def init_workspace(workspace: Path) -> Path:
    workspace = Path(workspace)
    reject_unsafe_managed_ancestors(workspace, workspace)
    for relative in WORKSPACE_DIRS:
        managed_dir = workspace / relative
        reject_unsafe_managed_ancestors(workspace, managed_dir)
        managed_dir.mkdir(parents=True, exist_ok=True)

    config_path = workspace / "config" / "project.yaml"
    if not config_path.exists():
        config_path.write_text(DEFAULT_PROJECT_YAML, encoding="utf-8")

    return workspace
