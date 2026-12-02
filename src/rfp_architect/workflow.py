from __future__ import annotations

import json
import hashlib
import re
import shutil
from pathlib import Path
from typing import cast

from .architecture import (
    build_coverage_rows,
    load_response_model,
    parse_slide_pack_markdown,
    render_assumptions_markdown,
    render_coverage_matrix_markdown,
    render_red_flag_audit_markdown,
    render_red_team_review_markdown,
    render_requirements_markdown,
    render_visual_plan_markdown,
    save_response_model,
    validate_assumptions,
    validate_diagram_specs,
    validate_red_team_review,
    validate_red_flag_audit,
    validate_response_model,
    validate_slide_specs,
    validate_visual_decisions,
    write_diagram_artifacts,
)
from .extraction import build_source_fragments
from .models import DocumentRecord, PHASE_SEQUENCE
from .workspace import output_paths_for_workspace, validate_managed_workspace_paths


APPROVED_HASH_FIELDS = {
    "phase_1_workspace_and_extraction_review": {
        "raw_inputs_sha256",
        "extraction_bundle_sha256",
    },
    "phase_2_requirement_framing": {
        "technical_requirements_sha256",
        "traceability_sha256",
        "requirements_digest",
        "source_evidence_sha256",
    },
    "phase_3_assumptions": {"response_and_assumptions_sha256"},
    "phase_4_slide_strategy_and_drafting": {"slide_pack_sha256"},
    "phase_5_visuals_and_diagrams": {"visual_artifacts_sha256"},
    "phase_6_red_team_and_revision": {"final_review_sha256"},
}


def workflow_status_path_for(workspace: Path) -> Path:
    return output_paths_for_workspace(workspace)["workflow_status_path"]


def load_workflow_status(workspace: Path) -> dict[str, object]:
    status_path = workflow_status_path_for(workspace)
    if not status_path.exists():
        raise RuntimeError(f"Run analyze {workspace} first so workflow status exists.")
    try:
        status = json.loads(status_path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise RuntimeError(
            f"Workflow status is invalid JSON: {status_path}. Re-run analyze to rebuild it or restore a valid file."
        ) from exc
    if not isinstance(status, dict):
        raise RuntimeError(f"Workflow status must be a JSON object: {status_path}.")
    validate_workflow_status(status, status_path)
    if status.get("final_ready") is True:
        try:
            validate_final_ready_claim(Path(workspace), status)
        except (RuntimeError, FileNotFoundError, json.JSONDecodeError, KeyError, TypeError) as exc:
            raise RuntimeError(
                f"{status_path}: final_ready claim does not match approved artifacts."
            ) from exc
    return status


def validate_workflow_status(status: dict[str, object], status_path: Path) -> None:
    if "final_ready" in status and not isinstance(status["final_ready"], bool):
        raise RuntimeError(f"{status_path}: final_ready must be boolean.")
    blocker_count = status.get("blocking_red_flag_count")
    if type(blocker_count) is not int or blocker_count < 0:
        raise RuntimeError(f"{status_path}: blocking_red_flag_count must be a non-negative integer.")
    awaiting_approval = status.get("user_confirmation_required")
    if not isinstance(awaiting_approval, bool):
        raise RuntimeError(f"{status_path}: user_confirmation_required must be boolean.")
    approved = status.get("approved_phases")
    completed = status.get("completed_phases")
    if not isinstance(approved, list) or not isinstance(completed, list):
        raise RuntimeError(f"{status_path}: completed_phases and approved_phases must be lists.")
    if approved != PHASE_SEQUENCE[: len(approved)] or completed != PHASE_SEQUENCE[: len(completed)]:
        raise RuntimeError(f"{status_path}: completed and approved phases must be ordered workflow prefixes.")
    approved_hashes = status.get("approved_artifact_hashes", {})
    if not isinstance(approved_hashes, dict):
        raise RuntimeError(f"{status_path}: approved_artifact_hashes must be an object.")
    for phase in approved:
        required_fields = APPROVED_HASH_FIELDS.get(str(phase))
        if not required_fields:
            continue
        phase_hashes = approved_hashes.get(str(phase))
        if not isinstance(phase_hashes, dict):
            raise RuntimeError(f"{status_path}: missing approved artifact hashes for {phase}.")
        if set(phase_hashes) != required_fields or any(
            not isinstance(value, str) or not re.fullmatch(r"[0-9a-f]{64}", value)
            for value in phase_hashes.values()
        ):
            raise RuntimeError(f"{status_path}: approved artifact hashes for {phase} are incomplete or invalid.")
    current_phase = status.get("current_phase")
    next_phase = status.get("next_phase")
    if awaiting_approval:
        if len(completed) != len(approved) + 1 or current_phase != completed[-1]:
            raise RuntimeError(f"{status_path}: pending approval state is inconsistent with completed phases.")
        if next_phase != next_phase_after(str(current_phase)):
            raise RuntimeError(f"{status_path}: next_phase is inconsistent with the pending phase.")
    else:
        if completed != approved:
            raise RuntimeError(f"{status_path}: approved state is inconsistent with completed phases.")
        expected_next = PHASE_SEQUENCE[len(approved)] if len(approved) < len(PHASE_SEQUENCE) else None
        if next_phase != expected_next:
            raise RuntimeError(f"{status_path}: next_phase is inconsistent with approved phases.")
        expected_current = approved[-1] if approved and expected_next is not None else None
        if current_phase != expected_current:
            raise RuntimeError(f"{status_path}: current_phase is inconsistent with approved phases.")


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def sha256_json(payload: object) -> str:
    encoded = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def sha256_tree(root: Path) -> str:
    digest = hashlib.sha256()
    for path in sorted(root.rglob("*"), key=lambda item: item.relative_to(root).as_posix()):
        relative = path.relative_to(root).as_posix()
        digest.update(relative.encode("utf-8"))
        digest.update(b"\0")
        if path.is_symlink():
            digest.update(b"symlink:")
            digest.update(path.readlink().as_posix().encode("utf-8"))
        elif path.is_file():
            digest.update(path.read_bytes())
        digest.update(b"\0")
    return digest.hexdigest()


def phase_two_source_digest(workspace: Path) -> str:
    evidence_path = workspace / "working" / "extracted" / "evidence-fragments.json"
    review_path = workspace / "working" / "technical-requirements-review.json"
    return sha256_json(
        {
            "raw_tree_sha256": sha256_tree(workspace / "inputs" / "raw"),
            "evidence_fragments_sha256": sha256_file(evidence_path),
            "requirement_review_sha256": sha256_file(review_path),
        }
    )


def phase_three_digest(model: dict[str, object]) -> str:
    return sha256_json(
        {
            "response_review_status": model.get("response_review_status"),
            "response_scope_confirmed_empty": model.get("response_scope_confirmed_empty"),
            "response_decisions": model.get("response_decisions"),
            "assumptions": model.get("assumptions"),
        }
    )


def approved_artifact_hashes(status: dict[str, object]) -> dict[str, object]:
    hashes = status.setdefault("approved_artifact_hashes", {})
    if not isinstance(hashes, dict):
        raise RuntimeError("Workflow status approved_artifact_hashes must be an object.")
    return hashes


def record_phase_three_artifacts(workspace: Path, status: dict[str, object]) -> None:
    model_path = output_paths_for_workspace(workspace)["response_model_path"]
    model = load_response_model(model_path)
    approved_artifact_hashes(status)["phase_3_assumptions"] = {
        "response_and_assumptions_sha256": phase_three_digest(model),
    }


def record_phase_four_artifacts(workspace: Path, status: dict[str, object]) -> None:
    slide_path = output_paths_for_workspace(workspace)["slide_pack_path"]
    approved_artifact_hashes(status)["phase_4_slide_strategy_and_drafting"] = {
        "slide_pack_sha256": sha256_file(slide_path),
    }


def phase_five_digest(model: dict[str, object]) -> str:
    return sha256_json(
        {
            "visual_decisions": model.get("visual_decisions"),
            "diagram_specs": model.get("diagram_specs"),
        }
    )


def phase_five_workspace_digest(workspace: Path, model: dict[str, object]) -> str:
    paths = output_paths_for_workspace(workspace)
    return sha256_json(
        {
            "semantic_sha256": phase_five_digest(model),
            "visual_plan_sha256": sha256_file(paths["visual_plan_path"]),
            "diagram_artifacts_sha256": sha256_tree(workspace / "outputs" / "diagrams"),
        }
    )


def record_phase_five_artifacts(workspace: Path, status: dict[str, object]) -> None:
    model_path = output_paths_for_workspace(workspace)["response_model_path"]
    model = load_response_model(model_path)
    approved_artifact_hashes(status)["phase_5_visuals_and_diagrams"] = {
        "visual_artifacts_sha256": phase_five_workspace_digest(workspace, model),
    }


def final_review_digest_for_workspace(workspace: Path) -> str:
    paths = output_paths_for_workspace(workspace)
    model = load_response_model(paths["response_model_path"])
    return sha256_json(
        {
            "slide_pack_sha256": sha256_file(paths["slide_pack_path"]),
            "source_evidence_sha256": phase_two_source_digest(workspace),
            "requirements_digest": canonical_requirement_digest(model.get("requirements")),
            "response_and_assumptions_sha256": phase_three_digest(model),
            "visual_artifacts_sha256": phase_five_workspace_digest(workspace, model),
        }
    )


def validate_approved_phase_artifacts(
    workspace: Path,
    status: dict[str, object],
    target_phase: str,
) -> None:
    if PHASE_SEQUENCE.index(target_phase) < PHASE_SEQUENCE.index("phase_4_slide_strategy_and_drafting"):
        return
    hashes = approved_artifact_hashes(status)
    phase_hashes = hashes.get("phase_3_assumptions")
    if not isinstance(phase_hashes, dict):
        raise RuntimeError("Approved Phase 3 artifact hashes are missing; re-run and approve Phase 3.")
    model = load_response_model(output_paths_for_workspace(workspace)["response_model_path"])
    if phase_three_digest(model) != phase_hashes.get("response_and_assumptions_sha256"):
        raise RuntimeError("The approved Phase 3 artifacts changed after approval.")
    if PHASE_SEQUENCE.index(target_phase) < PHASE_SEQUENCE.index("phase_5_visuals_and_diagrams"):
        return
    phase_four_hashes = hashes.get("phase_4_slide_strategy_and_drafting")
    if not isinstance(phase_four_hashes, dict):
        raise RuntimeError("Approved Phase 4 artifact hashes are missing; re-run and approve Phase 4.")
    slide_path = output_paths_for_workspace(workspace)["slide_pack_path"]
    if sha256_file(slide_path) != phase_four_hashes.get("slide_pack_sha256"):
        raise RuntimeError("The approved Phase 4 slide pack changed after approval.")
    if PHASE_SEQUENCE.index(target_phase) < PHASE_SEQUENCE.index("phase_6_red_team_and_revision"):
        return
    phase_five_hashes = hashes.get("phase_5_visuals_and_diagrams")
    if not isinstance(phase_five_hashes, dict):
        raise RuntimeError("Approved Phase 5 artifact hashes are missing; re-run and approve Phase 5.")
    if phase_five_workspace_digest(workspace, model) != phase_five_hashes.get("visual_artifacts_sha256"):
        raise RuntimeError("The approved Phase 5 visual artifacts changed after approval.")


def canonical_requirement_digest(payload: object) -> str:
    if not isinstance(payload, list):
        raise RuntimeError("Approved requirements must be a list.")
    keys = (
        "req_id",
        "kind",
        "category",
        "text",
        "source_path",
        "source_excerpt",
        "source_fragment_ids",
        "confidence",
    )
    normalized: list[dict[str, object]] = []
    for item in payload:
        if not isinstance(item, dict):
            raise RuntimeError("Approved requirements must contain objects only.")
        normalized.append({key: item.get(key) for key in keys})
    normalized.sort(key=lambda item: str(item.get("req_id") or ""))
    encoded = json.dumps(normalized, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def record_phase_two_baseline(workspace: Path, status: dict[str, object]) -> None:
    paths = output_paths_for_workspace(workspace)
    traceability_path = paths["traceability_path"]
    technical_path = paths["technical_requirements_path"]
    model_path = paths["response_model_path"]
    response_model = load_response_model(model_path)
    traceability = json.loads(traceability_path.read_text(encoding="utf-8"))
    baseline_digest = canonical_requirement_digest(traceability)
    if canonical_requirement_digest(response_model.get("requirements")) != baseline_digest:
        raise RuntimeError("Response-model requirements differ from the approved Phase 2 baseline.")
    hashes = status.setdefault("approved_artifact_hashes", {})
    if not isinstance(hashes, dict):
        raise RuntimeError("Workflow status approved_artifact_hashes must be an object.")
    hashes["phase_2_requirement_framing"] = {
        "technical_requirements_sha256": sha256_file(technical_path),
        "traceability_sha256": sha256_file(traceability_path),
        "requirements_digest": baseline_digest,
        "source_evidence_sha256": phase_two_source_digest(workspace),
    }


def validate_approved_requirements(workspace: Path, status: dict[str, object]) -> None:
    paths = output_paths_for_workspace(workspace)
    hashes = status.get("approved_artifact_hashes")
    phase_hashes = hashes.get("phase_2_requirement_framing") if isinstance(hashes, dict) else None
    if not isinstance(phase_hashes, dict):
        raise RuntimeError("Approved Phase 2 requirement baseline is missing; re-run and approve Phase 2.")
    technical_path = paths["technical_requirements_path"]
    traceability_path = paths["traceability_path"]
    model_path = paths["response_model_path"]
    if sha256_file(technical_path) != phase_hashes.get("technical_requirements_sha256"):
        raise RuntimeError("The approved Phase 2 technical requirements artifact changed after approval.")
    if sha256_file(traceability_path) != phase_hashes.get("traceability_sha256"):
        raise RuntimeError("The approved Phase 2 traceability artifact changed after approval.")
    traceability = json.loads(traceability_path.read_text(encoding="utf-8"))
    baseline_digest = canonical_requirement_digest(traceability)
    if baseline_digest != phase_hashes.get("requirements_digest"):
        raise RuntimeError("The approved Phase 2 requirement baseline changed after approval.")
    response_model = load_response_model(model_path)
    if canonical_requirement_digest(response_model.get("requirements")) != baseline_digest:
        raise RuntimeError("Response-model requirements differ from the approved Phase 2 baseline.")
    if phase_two_source_digest(workspace) != phase_hashes.get("source_evidence_sha256"):
        raise RuntimeError("The approved source evidence changed after Phase 2 approval.")


def save_workflow_status(workspace: Path, status: dict[str, object]) -> Path:
    status_path = workflow_status_path_for(workspace)
    status_path.write_text(json.dumps(status, indent=2), encoding="utf-8")
    return status_path


def reopen_phase(workspace: Path, phase: str) -> Path:
    workspace = Path(workspace)
    validate_managed_workspace_paths(workspace)
    allowed = set(PHASE_SEQUENCE[1:5])
    if phase not in allowed:
        raise RuntimeError("Only approved Phases 2 through 5 can be reopened.")
    status = load_workflow_status(workspace)
    approved = status.get("approved_phases")
    if not isinstance(approved, list) or phase not in approved:
        raise RuntimeError(f"Phase {phase} is not approved and cannot be reopened.")
    target_index = PHASE_SEQUENCE.index(phase)
    prior_phases = list(PHASE_SEQUENCE[:target_index])
    status["approved_phases"] = prior_phases
    status["completed_phases"] = prior_phases
    hashes = approved_artifact_hashes(status)
    for phase_id in list(hashes):
        if phase_id not in prior_phases:
            hashes.pop(phase_id, None)
    paths = output_paths_for_workspace(workspace)
    model_path = paths["response_model_path"]
    if target_index == 1:
        for key in ("technical_requirements_path", "requirements_path", "traceability_path", "response_model_path"):
            paths[key].unlink(missing_ok=True)
    elif model_path.exists():
        model = load_response_model(model_path)
        if target_index <= 2:
            model["response_review_status"] = "unreviewed"
            model["response_decisions"] = []
            model["assumptions"] = []
        if target_index <= 3:
            model["slides"] = []
        if target_index <= 4:
            model["visual_decisions"] = []
            model["diagram_specs"] = []
        model["coverage_review"] = {"status": "unreviewed", "reviewed_artifact_sha256": None, "entries": []}
        model["red_team_review"] = {"status": "unreviewed", "reviewed_artifact_sha256": None, "findings": []}
        model["red_flag_audit"] = {"status": "unreviewed", "reviewed_artifact_sha256": None, "findings": []}
        save_response_model(model_path, model)
    cleanup_by_index = {
        1: ("assumptions_path", "slide_pack_path", "visual_plan_path", "coverage_matrix_path", "red_team_findings_path", "red_flags_path"),
        2: ("assumptions_path", "slide_pack_path", "visual_plan_path", "coverage_matrix_path", "red_team_findings_path", "red_flags_path"),
        3: ("slide_pack_path", "visual_plan_path", "coverage_matrix_path", "red_team_findings_path", "red_flags_path"),
        4: ("visual_plan_path", "coverage_matrix_path", "red_team_findings_path", "red_flags_path"),
    }
    for key in cleanup_by_index[target_index]:
        paths[key].unlink(missing_ok=True)
    if target_index <= 4:
        diagrams_dir = workspace / "outputs" / "diagrams"
        for child in diagrams_dir.iterdir():
            if child.is_dir() and not child.is_symlink():
                shutil.rmtree(child)
            else:
                child.unlink()
    status["current_phase"] = prior_phases[-1] if prior_phases else None
    status["current_agent"] = None
    status["current_agent_role"] = None
    status["next_phase"] = phase
    status["phase_state"] = "reopened"
    status["user_confirmation_required"] = False
    status["final_ready"] = False
    status["blocking_red_flag_count"] = 0
    status["warning_red_flag_count"] = 0
    status["coverage_blocker_count"] = 0
    status["allowed_actions"] = [f"run-phase {phase}"]
    status["next_steps"] = [f"Revise and run {phase}; all downstream approvals were invalidated."]
    return save_workflow_status(workspace, status)


def next_phase_after(phase: str) -> str | None:
    try:
        index = PHASE_SEQUENCE.index(phase)
    except ValueError as exc:
        raise RuntimeError(f"Unknown phase: {phase}") from exc
    if index + 1 >= len(PHASE_SEQUENCE):
        return None
    return PHASE_SEQUENCE[index + 1]


def workflow_next_steps(current_phase: str, next_phase: str | None, awaiting_approval: bool) -> list[str]:
    steps = ["Open outputs/review/workflow-status.json and the matching .github/prompts phase file in VS Code."]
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
    validate_managed_workspace_paths(workspace)
    status = load_workflow_status(workspace)
    if not status.get("user_confirmation_required"):
        raise RuntimeError("No pending phase approval is required right now.")
    current_phase = str(status.get("current_phase"))
    final_review_digest: str | None = None
    validate_approved_phase_artifacts(workspace, status, current_phase)
    if current_phase == "phase_1_workspace_and_extraction_review":
        validate_phase_one_artifacts(workspace, status)
        approved_artifact_hashes(status)[current_phase] = {
            "raw_inputs_sha256": sha256_tree(workspace / "inputs" / "raw"),
            "extraction_bundle_sha256": sha256_tree(workspace / "working" / "extracted"),
        }
    elif current_phase == "phase_2_requirement_framing":
        record_phase_two_baseline(workspace, status)
    elif current_phase == "phase_3_assumptions":
        validate_approved_requirements(workspace, status)
        output_paths = output_paths_for_workspace(workspace)
        model_path = output_paths["response_model_path"]
        response_model = load_response_model(model_path)
        validate_response_model(response_model, model_path)
        validate_assumptions(response_model, model_path)
        output_paths["assumptions_path"].write_text(
            render_assumptions_markdown(response_model), encoding="utf-8"
        )
        save_response_model(model_path, response_model)
        record_phase_three_artifacts(workspace, status)
    elif current_phase == "phase_4_slide_strategy_and_drafting":
        validate_approved_requirements(workspace, status)
        output_paths = output_paths_for_workspace(workspace)
        model_path = output_paths["response_model_path"]
        slide_path = output_paths["slide_pack_path"]
        response_model = load_response_model(model_path)
        slide_text = slide_path.read_text(encoding="utf-8") if slide_path.exists() else ""
        response_model["slides"] = parse_slide_pack_markdown(slide_text)
        validate_slide_specs(response_model, slide_path)
        save_response_model(model_path, response_model)
        record_phase_four_artifacts(workspace, status)
    elif current_phase == "phase_5_visuals_and_diagrams":
        validate_approved_requirements(workspace, status)
        output_paths = output_paths_for_workspace(workspace)
        model_path = output_paths["response_model_path"]
        response_model = load_response_model(model_path)
        validate_visual_decisions(response_model, model_path)
        validate_diagram_specs(response_model, output_paths["diagram_specs_path"])
        output_paths["visual_plan_path"].write_text(
            render_visual_plan_markdown(response_model), encoding="utf-8"
        )
        write_diagram_artifacts(workspace / "outputs" / "diagrams", response_model)
        save_response_model(model_path, response_model)
        record_phase_five_artifacts(workspace, status)
    elif current_phase == "phase_6_red_team_and_revision":
        validate_approved_requirements(workspace, status)
        output_paths = output_paths_for_workspace(workspace)
        model_path = output_paths["response_model_path"]
        slide_path = output_paths["slide_pack_path"]
        response_model = load_response_model(model_path)
        validate_response_model(response_model, model_path)
        validate_assumptions(response_model, model_path)
        slide_text = slide_path.read_text(encoding="utf-8") if slide_path.exists() else ""
        response_model["slides"] = parse_slide_pack_markdown(slide_text)
        final_review_digest = final_review_digest_for_workspace(workspace)
        validate_slide_specs(response_model, slide_path)
        validate_visual_decisions(response_model, model_path)
        validate_diagram_specs(response_model, output_paths["diagram_specs_path"])
        validate_red_team_review(response_model, model_path, final_review_digest)
        coverage_rows = build_coverage_rows(response_model, final_review_digest)
        coverage_blockers = [row for row in coverage_rows if row.status != "covered"]
        open_audit_blockers = validate_red_flag_audit(response_model, model_path, final_review_digest)
        red_flag_audit = cast(dict[str, object], response_model["red_flag_audit"])
        audit_findings = cast(list[dict[str, object]], red_flag_audit["findings"])
        open_audit_warnings = sum(
            1
            for finding in audit_findings
            if finding.get("severity") == "warning" and finding.get("resolution_status") == "open"
        )
        status["coverage_blocker_count"] = len(coverage_blockers)
        status["blocking_red_flag_count"] = len(coverage_blockers) + open_audit_blockers
        status["warning_red_flag_count"] = open_audit_warnings
        output_paths["requirements_path"].write_text(
            render_requirements_markdown(response_model), encoding="utf-8"
        )
        output_paths["assumptions_path"].write_text(
            render_assumptions_markdown(response_model), encoding="utf-8"
        )
        output_paths["coverage_matrix_path"].write_text(
            render_coverage_matrix_markdown(coverage_rows), encoding="utf-8"
        )
        output_paths["red_team_findings_path"].write_text(
            render_red_team_review_markdown(response_model), encoding="utf-8"
        )
        output_paths["red_flags_path"].write_text(
            render_red_flag_audit_markdown(
                response_model,
                len(coverage_blockers),
                open_audit_blockers,
            ),
            encoding="utf-8",
        )
        output_paths["visual_plan_path"].write_text(
            render_visual_plan_markdown(response_model), encoding="utf-8"
        )
        write_diagram_artifacts(workspace / "outputs" / "diagrams", response_model)
        save_response_model(model_path, response_model)
    blocking_count = cast(int, status["blocking_red_flag_count"])
    if blocking_count > 0:
        save_workflow_status(workspace, status)
        raise RuntimeError("The current phase has blocking red flags. Resolve them before approval.")
    if current_phase == "phase_6_red_team_and_revision":
        if final_review_digest is None:
            raise RuntimeError("Final review digest was not computed.")
        approved_artifact_hashes(status)["phase_6_red_team_and_revision"] = {
            "final_review_sha256": final_review_digest,
        }
    approved_value = status.get("approved_phases", [])
    approved_phases = list(approved_value) if isinstance(approved_value, list) else []
    if current_phase not in approved_phases:
        approved_phases.append(current_phase)
    status["approved_phases"] = approved_phases
    status["user_confirmation_required"] = False
    status["phase_state"] = "approved"
    next_phase = next_phase_after(current_phase)
    status["next_phase"] = next_phase
    if next_phase is None:
        status["current_phase"] = None
        status["current_agent"] = None
        status["current_agent_role"] = None
        status["final_ready"] = True
    status["allowed_actions"] = ([f"run-phase {next_phase}"] if next_phase else [])
    status["next_steps"] = workflow_next_steps(current_phase, next_phase, awaiting_approval=False)
    return save_workflow_status(workspace, status)


def validate_phase_one_artifacts(workspace: Path, status: dict[str, object]) -> None:
    approved_phases = status.get("approved_phases", [])
    phase_hashes: dict[str, str] = {}
    if isinstance(approved_phases, list) and "phase_1_workspace_and_extraction_review" in approved_phases:
        phase_hashes = cast(
            dict[str, str],
            approved_artifact_hashes(status).get("phase_1_workspace_and_extraction_review", {}),
        )
        if phase_hashes.get("raw_inputs_sha256") != sha256_tree(workspace / "inputs" / "raw"):
            raise RuntimeError("The approved Phase 1 source changed; re-run analyze and reapprove Phase 1.")
    extracted_dir = workspace / "working" / "extracted"
    manifest_path = extracted_dir / "documents.json"
    fragments_path = extracted_dir / "evidence-fragments.json"
    try:
        manifest_payload = json.loads(manifest_path.read_text(encoding="utf-8"))
        fragments_payload = json.loads(fragments_path.read_text(encoding="utf-8"))
    except (FileNotFoundError, json.JSONDecodeError) as exc:
        raise RuntimeError("Phase 1 extraction artifacts are missing or invalid; re-run analyze.") from exc
    if not isinstance(manifest_payload, list) or not isinstance(fragments_payload, list):
        raise RuntimeError("Phase 1 extraction artifacts must be JSON arrays; re-run analyze.")
    try:
        documents = [DocumentRecord(**item) for item in manifest_payload if isinstance(item, dict)]
    except TypeError as exc:
        raise RuntimeError("Phase 1 document manifest is invalid; re-run analyze.") from exc
    if len(documents) != len(manifest_payload):
        raise RuntimeError("Phase 1 document manifest entries must be objects; re-run analyze.")
    status["extracted_document_count"] = len(documents)
    status["source_fragment_count"] = len(fragments_payload)
    if not documents:
        status["blocking_red_flag_count"] = 1
        raise RuntimeError("Phase 1 has no source documents; add source material and re-run analyze.")
    if not fragments_payload:
        status["blocking_red_flag_count"] = 1
        raise RuntimeError("Phase 1 has no source fragments; add substantive source material and re-run analyze.")
    if any(document.status != "extracted" for document in documents):
        status["blocking_red_flag_count"] = sum(document.status != "extracted" for document in documents)
        raise RuntimeError("Phase 1 contains extraction blockers; resolve them and re-run analyze.")
    expected_fragments = build_source_fragments(documents)
    if fragments_payload != expected_fragments:
        raise RuntimeError("Phase 1 evidence fragments do not match the extracted document manifest; re-run analyze.")
    for document in documents:
        if not document.artifact_path:
            raise RuntimeError("Phase 1 document manifest lacks an extracted artifact path; re-run analyze.")
        artifact_path = Path(document.artifact_path)
        if not artifact_path.is_absolute():
            candidates = (artifact_path, workspace / artifact_path, workspace.parent / artifact_path)
            artifact_path = next((candidate for candidate in candidates if candidate.exists()), workspace / artifact_path)
        try:
            artifact_path.resolve(strict=False).relative_to(workspace.resolve(strict=False))
        except ValueError as exc:
            raise RuntimeError("Phase 1 extracted artifact paths must stay inside the workspace; re-run analyze.") from exc
        try:
            if artifact_path.read_text(encoding="utf-8") != document.content:
                raise RuntimeError("Phase 1 extracted artifacts do not match the document manifest; re-run analyze.")
        except FileNotFoundError as exc:
            raise RuntimeError("Phase 1 extracted artifacts are missing; re-run analyze.") from exc
    if isinstance(approved_phases, list) and "phase_1_workspace_and_extraction_review" in approved_phases:
        if phase_hashes.get("extraction_bundle_sha256") != sha256_tree(extracted_dir):
            raise RuntimeError("The approved Phase 1 extraction bundle changed; re-run analyze and reapprove Phase 1.")
    status["blocking_red_flag_count"] = 0


def validate_final_ready_claim(workspace: Path, status: dict[str, object]) -> None:
    if status.get("current_phase") is not None or status.get("next_phase") is not None:
        raise RuntimeError("A final-ready workflow cannot have an active or next phase.")
    validate_phase_one_artifacts(workspace, status)
    validate_approved_requirements(workspace, status)
    validate_approved_phase_artifacts(workspace, status, "phase_6_red_team_and_revision")
    paths = output_paths_for_workspace(workspace)
    model_path = paths["response_model_path"]
    slide_path = paths["slide_pack_path"]
    model = load_response_model(model_path)
    validate_response_model(model, model_path)
    validate_assumptions(model, model_path)
    model["slides"] = parse_slide_pack_markdown(slide_path.read_text(encoding="utf-8"))
    validate_slide_specs(model, slide_path)
    validate_visual_decisions(model, model_path)
    validate_diagram_specs(model, paths["diagram_specs_path"])
    final_digest = final_review_digest_for_workspace(workspace)
    validate_red_team_review(model, model_path, final_digest)
    coverage_rows = build_coverage_rows(model, final_digest)
    if any(row.status != "covered" for row in coverage_rows):
        raise RuntimeError("A final-ready workflow has uncovered requirements.")
    open_blockers = validate_red_flag_audit(model, model_path, final_digest)
    if open_blockers:
        raise RuntimeError("A final-ready workflow has open blocking red flags.")
    phase_six_hashes = approved_artifact_hashes(status).get("phase_6_red_team_and_revision")
    if not isinstance(phase_six_hashes, dict) or phase_six_hashes.get("final_review_sha256") != final_digest:
        raise RuntimeError("The final review digest does not match the approved Phase 6 digest.")
    if status.get("blocking_red_flag_count") != 0 or status.get("coverage_blocker_count", 0) != 0:
        raise RuntimeError("A final-ready workflow reports blocking findings.")
