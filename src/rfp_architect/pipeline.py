from __future__ import annotations

import json
from pathlib import Path
from typing import Iterable

from .architecture import (
    response_model_to_json,
    build_assumptions,
    build_structural_coverage_rows,
    build_diagram_specs,
    build_slide_specs,
    load_response_model,
    parse_slide_pack_markdown,
    render_assumptions_markdown,
    render_coverage_matrix_markdown,
    render_slide_pack_markdown,
    render_visual_plan_markdown,

    save_response_model,
    validate_response_model,
    validate_diagram_specs,
    write_diagram_artifacts,
)
from .extraction import (
    MarkItDownExtractor,
    build_source_fragments,
    load_documents,
    read_text_document,
    write_extracted_artifacts,
)
from .models import (
    AnalysisResult,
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
    validate_approved_requirements,
    validate_approved_phase_artifacts,
    validate_phase_one_artifacts,
    workflow_next_steps,
    workflow_status_path_for,
)
from .workspace import output_paths_for_workspace, validate_managed_workspace_paths, workspace_is_initialized


REQUIREMENT_REVIEW_CLASSIFICATIONS = (
    "technical_requirement",
    "technical_context",
    "technical_evaluation_criterion",
    "technical_question",
    "client_answer",
    "technical_constraint",
    "technical_assumption",
    "non_technical",
    "unclear",
)


def build_requirement_review_scaffold(source_fragments: list[dict[str, object]]) -> dict[str, object]:
    return {
        "schema_version": 1,
        "review_status": "unreviewed",
        "classification_options": list(REQUIREMENT_REVIEW_CLASSIFICATIONS),
        "fragment_dispositions": [
            {
                "fragment_id": fragment["fragment_id"],
                "classification": "unreviewed",
                "confidence": None,
                "reasoning": "",
            }
            for fragment in source_fragments
        ],
        "requirements": [],
        "requirement_contract": {
            "required_fields": [
                "req_id",
                "kind",
                "category",
                "text",
                "source_fragment_ids",
                "confidence",
                "status",
            ],
            "optional_fields": ["client_requirement_id", "mandatory", "response_expected"],
            "kind_options": ["explicit", "implied"],
            "confidence_options": ["high", "medium", "low"],
            "status_options": ["active", "superseded"],
        },
        "qa_resolutions": [],
        "qa_effect_options": ["clarifies", "modifies", "supersedes", "adds", "no_change"],
        "qa_resolution_contract": {
            "required_fields": [
                "resolution_id",
                "question_fragment_ids",
                "answer_fragment_ids",
                "effect",
                "affected_requirement_ids",
                "resulting_requirement_ids",
                "reasoning",
            ]
        },
        "technical_scope_confirmed_empty": False,
    }


def clear_extracted_artifacts(extracted_dir: Path) -> None:
    if not extracted_dir.exists():
        return
    for path in extracted_dir.iterdir():
        if path.is_file():
            path.unlink()


def analyze_workspace(workspace: Path, title: str | None = None) -> AnalysisResult:
    workspace = Path(workspace)
    if not workspace_is_initialized(workspace):
        raise RuntimeError(f"Run doctor {workspace} before analyze so the workspace is created in the doctor phase.")
    validate_managed_workspace_paths(workspace)
    extracted_dir = workspace / "working" / "extracted"
    reset_later_phase_outputs(workspace)

    documents = load_documents(workspace / "inputs" / "raw")
    clear_extracted_artifacts(extracted_dir)
    write_extracted_artifacts(documents, extracted_dir)
    source_fragments = build_source_fragments(documents)
    (extracted_dir / "evidence-fragments.json").write_text(json.dumps(source_fragments, indent=2), encoding="utf-8")
    (workspace / "working" / "technical-requirements-review.json").write_text(
        json.dumps(build_requirement_review_scaffold(source_fragments), indent=2),
        encoding="utf-8",
    )
    specialist_passes = build_specialist_pass_sequence()
    red_flags = build_preparation_red_flags(documents, source_fragments)

    output_paths = output_paths_for_workspace(workspace)
    technical_requirements_path = output_paths["technical_requirements_path"]
    requirements_path = output_paths["requirements_path"]
    response_model_path = output_paths["response_model_path"]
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
                source_fragments=source_fragments,
                red_flags=red_flags,
            ),
            indent=2,
        ),
        encoding="utf-8",
    )
    return AnalysisResult(
        workspace=workspace,
        technical_requirements_path=technical_requirements_path,
        requirements_path=requirements_path,
        response_model_path=response_model_path,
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
        extraction_review_path=extraction_review_path,
    )


def load_requirement_review(workspace: Path) -> tuple[dict[str, object], list[Requirement]]:
    review_path = workspace / "working" / "technical-requirements-review.json"
    fragments_path = workspace / "working" / "extracted" / "evidence-fragments.json"
    if not review_path.exists():
        raise RuntimeError(f"Complete {review_path} with the Requirements Analyst before running Phase 2.")
    try:
        review = json.loads(review_path.read_text(encoding="utf-8"))
        source_fragments = json.loads(fragments_path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise RuntimeError(f"Technical requirement review or evidence fragments contain invalid JSON: {review_path}") from exc
    if not isinstance(review, dict) or not isinstance(source_fragments, list):
        raise RuntimeError("Technical requirement review must be an object and evidence fragments must be a list.")
    requirements = validate_requirement_review(review, source_fragments, review_path)
    return review, requirements


def validate_requirement_review(
    review: dict[str, object], source_fragments: list[dict[str, object]], review_path: Path
) -> list[Requirement]:
    if review.get("schema_version") != 1:
        raise RuntimeError(f"Unsupported technical requirement review schema in {review_path}.")
    if review.get("review_status") != "completed":
        raise RuntimeError(f"Complete {review_path}; review_status must be completed, not unreviewed.")

    fragment_map = {str(item.get("fragment_id")): item for item in source_fragments if isinstance(item, dict)}
    dispositions = review.get("fragment_dispositions")
    if not isinstance(dispositions, list):
        raise RuntimeError(f"Complete {review_path}; fragment_dispositions must be a list.")
    disposition_map: dict[str, dict[str, object]] = {}
    for item in dispositions:
        if not isinstance(item, dict):
            raise RuntimeError(f"Complete {review_path}; every fragment disposition must be an object.")
        fragment_id = str(item.get("fragment_id") or "")
        if not fragment_id or fragment_id in disposition_map:
            raise RuntimeError(f"Complete {review_path}; fragment disposition IDs must be present and unique.")
        disposition_map[fragment_id] = item

    if set(disposition_map) != set(fragment_map):
        raise RuntimeError(f"Complete {review_path}; every source fragment must have exactly one disposition.")

    for fragment_id, item in disposition_map.items():
        classification = item.get("classification")
        if classification == "unreviewed":
            raise RuntimeError(f"Complete {review_path}; source fragment {fragment_id} is still unreviewed.")
        if classification not in REQUIREMENT_REVIEW_CLASSIFICATIONS:
            raise RuntimeError(f"Complete {review_path}; source fragment {fragment_id} has an invalid classification.")
        if classification == "unclear":
            raise RuntimeError(f"Complete {review_path}; source fragment {fragment_id} remains unclear and blocks Phase 2.")
        if item.get("confidence") not in {"high", "medium", "low"}:
            raise RuntimeError(f"Complete {review_path}; source fragment {fragment_id} needs a confidence value.")
        if not str(item.get("reasoning") or "").strip():
            raise RuntimeError(f"Complete {review_path}; source fragment {fragment_id} needs review reasoning.")

    requirements_payload = review.get("requirements")
    if not isinstance(requirements_payload, list):
        raise RuntimeError(f"Complete {review_path}; requirements must be a list.")
    if not requirements_payload and not review.get("technical_scope_confirmed_empty"):
        raise RuntimeError(f"Complete {review_path}; no technical requirements were supplied or confirmed absent.")

    requirements: list[Requirement] = []
    seen_requirement_ids: set[str] = set()
    requirement_statuses: dict[str, str] = {}
    requirement_sources: set[str] = set()
    requirement_sources_by_id: dict[str, set[str]] = {}
    active_requirement_sources: dict[str, set[str]] = {}
    for item in requirements_payload:
        if not isinstance(item, dict):
            raise RuntimeError(f"Complete {review_path}; every requirement must be an object.")
        raw_req_id = item.get("req_id")
        raw_text = item.get("text")
        raw_kind = item.get("kind")
        raw_category = item.get("category")
        raw_status = item.get("status")
        raw_confidence = item.get("confidence")
        req_id = raw_req_id.strip() if isinstance(raw_req_id, str) else ""
        text = raw_text.strip() if isinstance(raw_text, str) else ""
        kind = raw_kind.strip() if isinstance(raw_kind, str) else ""
        category = raw_category.strip() if isinstance(raw_category, str) else ""
        if not isinstance(raw_status, str) or not raw_status.strip():
            raise RuntimeError(f"Complete {review_path}; requirement {req_id or '<unknown>'} needs an explicit status.")
        status = raw_status.strip()
        confidence = raw_confidence.strip() if isinstance(raw_confidence, str) else ""
        source_fragment_ids = item.get("source_fragment_ids")
        response_expected_value = item.get("response_expected")
        if not req_id or req_id in seen_requirement_ids:
            raise RuntimeError(f"Complete {review_path}; requirement IDs must be present and unique.")
        if not text or kind not in {"explicit", "implied"} or not category:
            raise RuntimeError(f"Complete {review_path}; requirement {req_id} has incomplete normalized content.")
        if status not in {"active", "superseded"}:
            raise RuntimeError(f"Complete {review_path}; requirement {req_id} has an invalid status.")
        if confidence not in {"high", "medium", "low"}:
            raise RuntimeError(f"Complete {review_path}; requirement {req_id} needs a confidence value.")
        if response_expected_value is not None and (
            not isinstance(response_expected_value, str) or not response_expected_value.strip()
        ):
            raise RuntimeError(f"Complete {review_path}; requirement {req_id} response_expected must be text.")
        if not isinstance(source_fragment_ids, list) or not source_fragment_ids:
            raise RuntimeError(f"Complete {review_path}; requirement {req_id} needs source_fragment_ids.")
        if any(not isinstance(value, str) or not value.strip() for value in source_fragment_ids):
            raise RuntimeError(f"Complete {review_path}; requirement {req_id} source_fragment_ids must be text.")
        normalized_source_ids = [value.strip() for value in source_fragment_ids]
        if any(fragment_id not in fragment_map for fragment_id in normalized_source_ids):
            raise RuntimeError(f"Complete {review_path}; requirement {req_id} references an unknown source fragment.")
        source_classes = {disposition_map[fragment_id]["classification"] for fragment_id in normalized_source_ids}
        technical_source_classes = {
            "technical_requirement",
            "technical_context",
            "technical_evaluation_criterion",
            "client_answer",
            "technical_constraint",
        }
        if status == "active" and not source_classes.intersection(technical_source_classes):
            raise RuntimeError(f"Complete {review_path}; active requirement {req_id} needs technical source evidence.")
        seen_requirement_ids.add(req_id)
        requirement_statuses[req_id] = status
        requirement_sources.update(normalized_source_ids)
        requirement_sources_by_id[req_id] = set(normalized_source_ids)
        client_requirement_id = item.get("client_requirement_id")
        if client_requirement_id is not None and (
            not isinstance(client_requirement_id, str) or not client_requirement_id.strip()
        ):
            raise RuntimeError(f"Complete {review_path}; requirement {req_id} client_requirement_id must be text.")
        mandatory = item.get("mandatory")
        if mandatory is not None and not isinstance(mandatory, bool):
            raise RuntimeError(f"Complete {review_path}; requirement {req_id} mandatory must be boolean or null.")
        if status != "active":
            continue
        active_requirement_sources[req_id] = set(normalized_source_ids)
        first_source = fragment_map[normalized_source_ids[0]]
        requirements.append(
            Requirement(
                req_id=req_id,
                kind=kind,
                category=category,
                text=text,
                source_path=str(first_source.get("document_path") or ""),
                source_excerpt=str(first_source.get("text") or ""),
                source_fragment_ids=normalized_source_ids,
                confidence=confidence,
                client_requirement_id=(client_requirement_id.strip() if isinstance(client_requirement_id, str) else None),
                mandatory=mandatory if isinstance(mandatory, bool) else None,
                response_expected=(response_expected_value.strip() if isinstance(response_expected_value, str) else None),
                status=status,
            )
        )

    requirement_bearing = {
        fragment_id
        for fragment_id, item in disposition_map.items()
        if item["classification"] in {"technical_requirement", "technical_constraint", "technical_evaluation_criterion"}
    }
    if not requirement_bearing.issubset(requirement_sources):
        missing = ", ".join(sorted(requirement_bearing - requirement_sources))
        raise RuntimeError(f"Complete {review_path}; requirement-bearing fragments are not normalized: {missing}.")

    qa_resolutions = review.get("qa_resolutions")
    if not isinstance(qa_resolutions, list):
        raise RuntimeError(f"Complete {review_path}; qa_resolutions must be a list.")
    resolved_answer_ids: set[str] = set()
    seen_resolution_ids: set[str] = set()
    question_resolution_requirements: dict[str, set[str]] = {}
    question_resolution_answers: dict[str, set[str]] = {}
    answer_resolution_requirements: dict[str, set[str]] = {}
    resolved_superseded_ids: set[str] = set()
    for resolution in qa_resolutions:
        if not isinstance(resolution, dict):
            raise RuntimeError(f"Complete {review_path}; every Q&A resolution must be an object.")
        raw_resolution_id = resolution.get("resolution_id")
        raw_reasoning = resolution.get("reasoning")
        resolution_id = raw_resolution_id.strip() if isinstance(raw_resolution_id, str) else ""
        reasoning = raw_reasoning.strip() if isinstance(raw_reasoning, str) else ""
        if not resolution_id or resolution_id in seen_resolution_ids:
            raise RuntimeError(f"Complete {review_path}; Q&A resolution IDs must be present and unique.")
        if not reasoning:
            raise RuntimeError(f"Complete {review_path}; Q&A resolution {resolution_id} needs reasoning.")
        seen_resolution_ids.add(resolution_id)
        answer_ids = resolution.get("answer_fragment_ids")
        question_ids = resolution.get("question_fragment_ids")
        if not isinstance(answer_ids, list) or not answer_ids or not isinstance(question_ids, list) or not question_ids:
            raise RuntimeError(f"Complete {review_path}; every Q&A resolution needs question and answer fragment IDs.")
        if any(not isinstance(value, str) or not value.strip() for value in [*question_ids, *answer_ids]):
            raise RuntimeError(f"Complete {review_path}; Q&A fragment IDs must be text.")
        if resolution.get("effect") not in {"clarifies", "modifies", "supersedes", "adds", "no_change"}:
            raise RuntimeError(f"Complete {review_path}; every Q&A resolution needs a valid effect.")
        effect = str(resolution.get("effect"))
        referenced = {value.strip() for value in [*question_ids, *answer_ids]}
        if not referenced.issubset(fragment_map):
            raise RuntimeError(f"Complete {review_path}; a Q&A resolution references an unknown source fragment.")
        normalized_question_ids = [value.strip() for value in question_ids]
        normalized_answer_ids = [value.strip() for value in answer_ids]
        if any(disposition_map[fragment_id]["classification"] != "technical_question" for fragment_id in normalized_question_ids):
            raise RuntimeError(f"Complete {review_path}; every Q&A question fragment must be classified technical_question.")
        if any(disposition_map[fragment_id]["classification"] != "client_answer" for fragment_id in normalized_answer_ids):
            raise RuntimeError(f"Complete {review_path}; every Q&A answer fragment must be classified client_answer.")
        affected_ids = resolution.get("affected_requirement_ids")
        resulting_ids = resolution.get("resulting_requirement_ids")
        if not isinstance(affected_ids, list) or not isinstance(resulting_ids, list):
            raise RuntimeError(f"Complete {review_path}; every Q&A resolution needs affected and resulting requirement ID lists.")
        if any(not isinstance(value, str) or not value.strip() for value in [*affected_ids, *resulting_ids]):
            raise RuntimeError(f"Complete {review_path}; Q&A requirement IDs must be text.")
        normalized_affected_ids = [value.strip() for value in affected_ids]
        normalized_resulting_ids = [value.strip() for value in resulting_ids]
        if any(
            requirement_id not in requirement_statuses
            for requirement_id in [*normalized_affected_ids, *normalized_resulting_ids]
        ):
            raise RuntimeError(f"Complete {review_path}; a Q&A resolution references an unknown requirement ID.")
        if effect in {"supersedes", "modifies"}:
            label = "superseding" if effect == "supersedes" else "modifying"
            if not normalized_affected_ids or not normalized_resulting_ids:
                raise RuntimeError(
                    f"Complete {review_path}; {label} Q&A resolutions need affected and resulting requirement IDs."
                )
            if any(requirement_statuses[requirement_id] != "superseded" for requirement_id in normalized_affected_ids):
                raise RuntimeError(f"Complete {review_path}; superseded requirements must have status superseded.")
            if any(requirement_statuses[requirement_id] != "active" for requirement_id in normalized_resulting_ids):
                raise RuntimeError(f"Complete {review_path}; resulting requirements from a {label} answer must be active.")
            resolved_superseded_ids.update(normalized_affected_ids)
        elif effect == "adds":
            if not normalized_resulting_ids:
                raise RuntimeError(f"Complete {review_path}; adding Q&A resolutions need resulting requirement IDs.")
            if any(requirement_statuses[requirement_id] != "active" for requirement_id in normalized_resulting_ids):
                raise RuntimeError(f"Complete {review_path}; requirements added by an answer must be active.")
        elif effect == "clarifies":
            if not normalized_affected_ids or normalized_resulting_ids:
                raise RuntimeError(
                    f"Complete {review_path}; clarifying Q&A resolutions need affected requirement IDs and no resulting IDs."
                )
            if any(requirement_statuses[requirement_id] != "active" for requirement_id in normalized_affected_ids):
                raise RuntimeError(f"Complete {review_path}; clarified requirements must remain active.")
        elif effect == "no_change" and normalized_resulting_ids:
            raise RuntimeError(f"Complete {review_path}; no-change Q&A resolutions cannot create resulting requirements.")
        evidence_bound_ids = (
            normalized_affected_ids if effect == "clarifies" else normalized_resulting_ids
        )
        required_qa_evidence = {*normalized_question_ids, *normalized_answer_ids}
        for requirement_id in evidence_bound_ids:
            if not required_qa_evidence.issubset(requirement_sources_by_id[requirement_id]):
                label = "clarified" if effect == "clarifies" else "resulting"
                raise RuntimeError(
                    f"Complete {review_path}; {label} requirement {requirement_id} must cite its authoritative question and answer."
                )
        linked_requirement_ids = {*normalized_affected_ids, *normalized_resulting_ids}
        for question_id in normalized_question_ids:
            question_resolution_requirements.setdefault(question_id, set()).update(linked_requirement_ids)
            question_resolution_answers.setdefault(question_id, set()).update(normalized_answer_ids)
        for answer_id in normalized_answer_ids:
            answer_resolution_requirements.setdefault(answer_id, set()).update(evidence_bound_ids)
        resolved_answer_ids.update(normalized_answer_ids)
    client_answer_ids = {
        fragment_id for fragment_id, item in disposition_map.items() if item["classification"] == "client_answer"
    }
    if not client_answer_ids.issubset(resolved_answer_ids):
        missing = ", ".join(sorted(client_answer_ids - resolved_answer_ids))
        raise RuntimeError(f"Complete {review_path}; client answers need an explicit Q&A resolution: {missing}.")
    for requirement_id, status in requirement_statuses.items():
        if status == "superseded" and requirement_id not in resolved_superseded_ids:
            raise RuntimeError(
                f"Complete {review_path}; superseded requirement {requirement_id} lacks a modifying or superseding resolution."
            )
    for req_id, source_ids in active_requirement_sources.items():
        answer_ids = {
            fragment_id
            for fragment_id in source_ids
            if disposition_map[fragment_id]["classification"] == "client_answer"
        }
        for answer_id in answer_ids:
            if req_id not in answer_resolution_requirements.get(answer_id, set()):
                raise RuntimeError(
                    f"Complete {review_path}; no-change answer cannot source active requirement {req_id}."
                )
        question_ids = {
            fragment_id
            for fragment_id in source_ids
            if disposition_map[fragment_id]["classification"] == "technical_question"
        }
        for question_id in question_ids:
            if req_id not in question_resolution_requirements.get(question_id, set()) or not source_ids.intersection(
                question_resolution_answers.get(question_id, set())
            ):
                raise RuntimeError(
                    f"Complete {review_path}; question-derived requirement {req_id} needs an authoritative Q&A resolution and answer evidence."
                )
    return requirements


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


def traceability_payload(requirements: Iterable[Requirement]) -> list[dict[str, object]]:
    return [
        {
            "req_id": requirement.req_id,
            "kind": requirement.kind,
            "category": requirement.category,
            "text": requirement.text,
            "source_path": requirement.source_path,
            "source_excerpt": requirement.source_excerpt,
            "source_fragment_ids": requirement.source_fragment_ids,
            "confidence": requirement.confidence,
            "client_requirement_id": requirement.client_requirement_id,
            "mandatory": requirement.mandatory,
            "response_expected": requirement.response_expected,
            "status": requirement.status,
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


def run_phase(workspace: Path, phase: str) -> PhaseRunResult:
    workspace = Path(workspace)
    validate_managed_workspace_paths(workspace)
    status = load_workflow_status(workspace)
    if status.get("user_confirmation_required"):
        raise RuntimeError("Current phase is still awaiting explicit approval. Run approve-phase before executing the next phase.")
    expected_phase = status.get("next_phase")
    if phase != expected_phase:
        raise RuntimeError(f"Phase {phase} is not currently unlocked. Expected next phase: {expected_phase}.")
    if phase == "phase_2_requirement_framing":
        validate_phase_one_artifacts(workspace, status)
    if PHASE_SEQUENCE.index(phase) >= PHASE_SEQUENCE.index("phase_3_assumptions"):
        validate_approved_requirements(workspace, status)
    validate_approved_phase_artifacts(workspace, status, phase)

    documents = load_documents_from_manifest(workspace)
    requirements: list[Requirement] = []
    requirement_review: dict[str, object] | None = None
    if phase == "phase_2_requirement_framing":
        requirement_review, requirements = load_requirement_review(workspace)
    output_paths = output_paths_for_workspace(workspace)
    created_paths: list[Path] = []
    model_title = status.get("title")
    approved_title = model_title if isinstance(model_title, str) and model_title.strip() else workspace.name

    if phase == "phase_2_requirement_framing":
        if requirement_review is None:
            raise RuntimeError("Validated technical requirement review is unavailable for Phase 2.")
        response_model = response_model_to_json(approved_title, requirements)
        output_paths["technical_requirements_path"].write_text(
            json.dumps(requirement_review, indent=2), encoding="utf-8"
        )
        output_paths["requirements_path"].write_text(render_requirements(requirements), encoding="utf-8")
        output_paths["traceability_path"].write_text(json.dumps(traceability_payload(requirements), indent=2), encoding="utf-8")
        save_response_model(output_paths["response_model_path"], response_model)
        created_paths.extend(
            [
                output_paths["technical_requirements_path"],
                output_paths["requirements_path"],
                output_paths["traceability_path"],
                output_paths["response_model_path"],
            ]
        )
        status["candidate_requirement_count"] = len(requirements)
        status["requirement_review_status"] = "completed"
    elif phase == "phase_3_assumptions":
        response_model = load_response_model(output_paths["response_model_path"])
        build_assumptions(response_model)
        output_paths["assumptions_path"].write_text(render_assumptions_markdown(response_model), encoding="utf-8")
        save_response_model(output_paths["response_model_path"], response_model)
        created_paths.append(output_paths["assumptions_path"])
    elif phase == "phase_4_slide_strategy_and_drafting":
        response_model = load_response_model(output_paths["response_model_path"])
        validate_response_model(response_model, output_paths["response_model_path"])
        build_slide_specs(response_model)
        output_paths["slide_pack_path"].write_text(render_slide_pack_markdown(response_model), encoding="utf-8")
        save_response_model(output_paths["response_model_path"], response_model)
        created_paths.append(output_paths["slide_pack_path"])
    elif phase == "phase_5_visuals_and_diagrams":
        response_model = load_response_model(output_paths["response_model_path"])
        build_diagram_specs(response_model)
        validate_diagram_specs(response_model, output_paths["diagram_specs_path"])
        output_paths["visual_plan_path"].write_text(render_visual_plan_markdown(response_model), encoding="utf-8")
        save_response_model(output_paths["response_model_path"], response_model)
        created_paths.append(output_paths["visual_plan_path"])
        created_paths.extend(write_diagram_artifacts(workspace / "outputs" / "diagrams", response_model))
    elif phase == "phase_6_red_team_and_revision":
        response_model = load_response_model(output_paths["response_model_path"])
        current_slide_pack_text = output_paths["slide_pack_path"].read_text(encoding="utf-8") if output_paths["slide_pack_path"].exists() else ""
        response_model["slides"] = parse_slide_pack_markdown(current_slide_pack_text)
        coverage_rows = build_structural_coverage_rows(response_model)
        coverage_blockers = [row for row in coverage_rows if row.status != "covered"]
        status["coverage_blocker_count"] = len(coverage_blockers)
        status["blocking_red_flag_count"] = len(coverage_blockers)
        findings = [
            "LLM red-team review is required; deterministic runtime checks do not rewrite response content.",
            f"Structural coverage check: {sum(1 for row in coverage_rows if row.status == 'covered')} covered, "
            f"{sum(1 for row in coverage_rows if row.status != 'covered')} blocking gaps.",
        ]
        if coverage_blockers:
            findings.append("Final readiness blocker: " + ", ".join(
                f"{row.req_id} is {row.status}" for row in coverage_blockers
            ) + ".")
        findings_report = "Red-Team Findings\n\n" + "\n".join(f"- {item}" for item in findings) + "\n"
        output_paths["red_team_findings_path"].write_text(findings_report, encoding="utf-8")
        output_paths["coverage_matrix_path"].write_text(render_coverage_matrix_markdown(coverage_rows), encoding="utf-8")
        created_paths.extend(
            [
                output_paths["red_team_findings_path"],
                output_paths["coverage_matrix_path"],
            ]
        )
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


def build_specialist_pass_sequence() -> list[SpecialistPass]:
    return [
        SpecialistPass(1, "phase_1_workspace_and_extraction_review", "RFP Architect", "Atlas", "Gate the workspace before specialist drafting starts and decide whether specialist work may begin.", ["working/extracted/documents.json", "working/extracted/*.md", "working/extracted/*.json", "outputs/review/extraction-review.md", "outputs/review/red-flags.md", "outputs/review/workflow-status.json"], "Go/no-go for specialist drafting"),
        SpecialistPass(2, "phase_2_requirement_framing", "Requirements Analyst", "Scribe", "Classify every source fragment and normalize explicit requirements without keyword matching.", ["working/extracted/documents.json", "working/extracted/evidence-fragments.json", "working/extracted/*.md", "working/extracted/*.json", "working/technical-requirements-review.json", "outputs/review/extraction-review.md"], "Complete fragment dispositions and authoritative explicit requirements"),
        SpecialistPass(3, "phase_2_requirement_framing", "Implied Requirements Analyst", "Signal", "Review classified evidence for grounded implied requirements and complete the validated handoff.", ["working/extracted/evidence-fragments.json", "working/extracted/*.md", "working/extracted/*.json", "working/technical-requirements-review.json"], "Grounded implied requirements and completed Phase 2 review"),
        SpecialistPass(4, "phase_3_assumptions", "RFP Architect", "Atlas", "Review and approve the response decisions that later specialists may use.", ["outputs/technical-requirements.json", "outputs/traceability.json", "outputs/response-model.json"], "LLM-authored, evidence-linked response decisions"),
        SpecialistPass(5, "phase_3_assumptions", "Assumptions Guardian", "Shield", "Author only assumptions grounded in approved response decisions and their evidence.", ["outputs/response-model.json", "outputs/traceability.json"], "Grounded assumptions or an explicitly empty list"),
        SpecialistPass(6, "phase_4_slide_strategy_and_drafting", "Slide Strategist", "Forge", "Own the slide sequence, narrative, and response-ready slide wording.", ["outputs/response-model.json", "outputs/assumptions.md", "outputs/traceability.json", "outputs/slide-pack.md"], "LLM-authored slide pack with complete requirement links"),
        SpecialistPass(7, "phase_5_visuals_and_diagrams", "Visual Strategist", "Lens", "Record one traceable visual or content-only decision for every approved slide.", ["outputs/response-model.json", "outputs/slide-pack.md"], "Approved visual_decisions only; no diagram implementation"),
        SpecialistPass(8, "phase_5_visuals_and_diagrams", "Diagram Architect", "Vector", "Implement only approved visual decisions as traceable diagram specs.", ["outputs/response-model.json"], "LLM-authored diagram specs for deterministic rendering"),
        SpecialistPass(9, "phase_6_red_team_and_revision", "Coverage Mapper", "Ledger", "Judge every requirement against exact evidence in the actual final slide pack.", ["outputs/response-model.json", "outputs/slide-pack.md", "outputs/traceability.json"], "Structured semantic coverage review with exact slide quotations"),
        SpecialistPass(10, "phase_6_red_team_and_revision", "Response Red Team", "Anvil", "Challenge unsupported claims, weak slides, and missing evidence without mutating approved artifacts; route corrections through reopen-phase.", ["outputs/response-model.json", "outputs/slide-pack.md", "outputs/visual-plan.md", "outputs/review/red-flags.md"], "Structured findings resolved through an explicitly reopened owning phase or marked not applicable"),
        SpecialistPass(11, "phase_6_red_team_and_revision", "Red-Flag Auditor", "Beacon", "Own the separate structured blocker, warning, and note audit before human review.", ["outputs/response-model.json", "outputs/coverage-matrix.md", "outputs/review/red-team-findings.md", "outputs/traceability.json"], "Preserved red_flag_audit readiness record"),
        SpecialistPass(12, "phase_6_red_team_and_revision", "RFP Architect", "Atlas", "Perform the final readiness gate and decide the next action for the human operator.", ["outputs/response-model.json", "outputs/review/workflow-status.json", "outputs/review/red-flags.md", "outputs/coverage-matrix.md", "outputs/review/red-team-findings.md"], "Final readiness judgment and next action"),
    ]


def build_preparation_red_flags(
    documents: list[DocumentRecord],
    source_fragments: list[dict[str, object]] | None = None,
) -> list[RedFlag]:
    flags: list[RedFlag] = []
    if not documents:
        flags.append(
            RedFlag(
                severity="blocking",
                title="No source documents",
                detail="No source documents were found under inputs/raw. Add the client RFP materials before requirement review.",
            )
        )
    placeholders = [document for document in documents if document.status != "extracted"]
    for document in placeholders:
        flags.append(
            RedFlag(
                severity="blocking",
                title="MarkItDown extraction gap",
                detail=f"{Path(document.path).name} could not be extracted. Add a reviewed sidecar text artifact or fix local extraction before trusting the drafting workspace.",
            )
        )

    if documents and not source_fragments:
        flags.append(
            RedFlag(
                severity="blocking",
                title="No source fragments",
                detail="The extracted source content produced no reviewable fragments. Add substantive source material before requirement review.",
            )
        )

    return flags


def build_workflow_status(
    *,
    title: str,
    workspace: Path,
    documents: list[DocumentRecord],
    source_fragments: list[dict[str, object]],
    red_flags: list[RedFlag],
) -> dict[str, object]:
    return {
        "title": title,
        "workspace": str(workspace),
        "workflow_mode": "vscode-copilot",
        "proposal_drafting_status": "segmented_editor_workflow",
        "current_phase": "phase_1_workspace_and_extraction_review",
        "current_agent": "Atlas",
        "current_agent_role": "RFP Architect",
        "phase_state": "completed_pending_approval",
        "completed_phases": ["phase_1_workspace_and_extraction_review"],
        "approved_phases": [],
        "next_phase": "phase_2_requirement_framing",
        "allowed_actions": ["approve-phase"],
        "user_confirmation_required": True,
        "extracted_document_count": len(documents),
        "source_fragment_count": len(source_fragments),
        "candidate_requirement_count": 0,
        "requirement_review_status": "unreviewed",
        "blocking_red_flag_count": sum(1 for flag in red_flags if flag.severity == "blocking"),
        "warning_red_flag_count": sum(1 for flag in red_flags if flag.severity != "blocking"),
        "next_steps": workflow_next_steps(
            "phase_1_workspace_and_extraction_review",
            "phase_2_requirement_framing",
            awaiting_approval=True,
        ),
    }


def unique_requirement_categories(requirements: list[Requirement]) -> list[str]:
    seen: set[str] = set()
    ordered: list[str] = []
    for requirement in requirements:
        if requirement.category in seen:
            continue
        seen.add(requirement.category)
        ordered.append(requirement.category)
    return ordered


def render_extraction_review(documents: list[DocumentRecord]) -> str:
    lines = [
        "Extraction Review\n",
        "Use this review bundle before any specialist drafting begins.",
        "",
        "Read order:",
        "1. working/extracted/documents.json",
        "2. working/extracted/evidence-fragments.json",
        "3. each extracted markdown artifact in order",
        "4. each extracted structured json artifact when tables or structure matter",
        "5. working/technical-requirements-review.json after Phase 1 approval",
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
    lines.append("- Phase 2 must classify every evidence fragment by meaning and context; do not use a hardcoded requirement-word list")
    lines.append("- if any file remained a placeholder, carry it forward as a blocker or warning")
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
