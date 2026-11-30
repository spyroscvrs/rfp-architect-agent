from __future__ import annotations

import json
from pathlib import Path

from .models import PHASE_SEQUENCE
from .workspace import output_paths_for_workspace


def workflow_status_path_for(workspace: Path) -> Path:
    return output_paths_for_workspace(workspace)["workflow_status_path"]


def load_workflow_status(workspace: Path) -> dict[str, object]:
    status_path = workflow_status_path_for(workspace)
    if not status_path.exists():
        raise RuntimeError(f"Run analyze {workspace} first so workflow status exists.")
    try:
        return json.loads(status_path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise RuntimeError(
            f"Workflow status is invalid JSON: {status_path}. Re-run analyze to rebuild it or restore a valid file."
        ) from exc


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
