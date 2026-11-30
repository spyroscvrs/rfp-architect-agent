from __future__ import annotations

from pathlib import Path

ALL_OUTPUTS = [
    {"config_key": "requirements", "attr": "requirements_path", "label": "Requirements", "relative_path": "outputs/requirements.md"},
    {"config_key": "traceability", "attr": "traceability_path", "label": "Traceability", "relative_path": "outputs/traceability.json"},
    {"config_key": "architecture_model", "attr": "architecture_model_path", "label": "Architecture model", "relative_path": "outputs/architecture-model.json"},
    {"config_key": "assumptions", "attr": "assumptions_path", "label": "Assumptions", "relative_path": "outputs/assumptions.md"},
    {"config_key": "slide_pack", "attr": "slide_pack_path", "label": "Slides", "relative_path": "outputs/slide-pack.md"},
    {"config_key": "visual_plan", "attr": "visual_plan_path", "label": "Visual plan", "relative_path": "outputs/visual-plan.md"},
    {"config_key": "coverage_matrix", "attr": "coverage_matrix_path", "label": "Coverage matrix", "relative_path": "outputs/coverage-matrix.md"},
    {"config_key": "diagram_specs", "attr": "diagram_specs_path", "label": "Diagram specs", "relative_path": "outputs/diagrams/diagram-specs.json"},
    {"config_key": "specialist_sequence", "attr": "specialist_sequence_path", "label": "Specialist sequence", "relative_path": "outputs/review/specialist-pass-sequence.md"},
    {"config_key": "red_flags", "attr": "red_flags_path", "label": "Red flags", "relative_path": "outputs/review/red-flags.md"},
    {"config_key": "red_team_findings", "attr": "red_team_findings_path", "label": "Red-team findings", "relative_path": "outputs/review/red-team-findings.md"},
    {"config_key": "workflow_status", "attr": "workflow_status_path", "label": "Workflow status", "relative_path": "outputs/review/workflow-status.json"},
    {"config_key": "copilot_runbook", "attr": "copilot_runbook_path", "label": "Copilot runbook", "relative_path": "outputs/review/copilot-runbook.md"},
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
        "copilot_runbook_path",
        "extraction_review_path",
    }
]

EXTRACTED_ARTIFACTS = [
    {"label": "Extraction index", "relative_path": "working/extracted/documents.json"},
    {"label": "Extracted markdown", "relative_path": "working/extracted/*.md"},
    {"label": "Extracted structured json", "relative_path": "working/extracted/*.json"},
]

DEFAULT_PROJECT_YAML = """project_name: New Client RFP
response_mode: presentation
editor_runtime: github-copilot-in-vscode
preferred_visuals:
  - architecture diagram
  - integration diagram
  - dependency map
  - heat map
  - roadmap
outputs:
""" + "\n".join(
    f"  {item['config_key']}: {item['relative_path']}" for item in ALL_OUTPUTS
) + "\n"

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


def init_workspace(workspace: Path) -> Path:
    workspace = Path(workspace)
    for relative in WORKSPACE_DIRS:
        (workspace / relative).mkdir(parents=True, exist_ok=True)

    config_path = workspace / "config" / "project.yaml"
    if not config_path.exists():
        config_path.write_text(DEFAULT_PROJECT_YAML, encoding="utf-8")

    return workspace
