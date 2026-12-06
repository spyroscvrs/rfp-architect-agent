from __future__ import annotations

import json
import re
import shutil
from pathlib import Path
from typing import Any, Iterable

from .models import CoverageRow, Requirement

MERMAID_NODE_ID_PATTERN = re.compile(r"[A-Za-z][A-Za-z0-9_]*")
MERMAID_CONTROL_PATTERN = re.compile(r"[\r\n`<>\[\]{}()|;]")
META_DRAFTING_PATTERNS = (
    re.compile(r"\bthe response should\b", flags=re.IGNORECASE),
    re.compile(r"\bthe response must\b", flags=re.IGNORECASE),
    re.compile(r"\bthe bid should\b", flags=re.IGNORECASE),
    re.compile(r"\bthe bid must\b", flags=re.IGNORECASE),
    re.compile(r"\bthe bidder should\b", flags=re.IGNORECASE),
    re.compile(r"\bthe bidder must\b", flags=re.IGNORECASE),
    re.compile(r"\ba viable bid\b", flags=re.IGNORECASE),
    re.compile(r"\bmight proceed\b", flags=re.IGNORECASE),
)



def requirement_to_dict(requirement: Requirement) -> dict[str, Any]:
    return {
        "req_id": requirement.req_id,
        "kind": requirement.kind,
        "category": requirement.category,
        "text": requirement.text,
        "source_path": requirement.source_path,
        "source_excerpt": requirement.source_excerpt,
        "source_fragment_ids": requirement.source_fragment_ids,
        "signal_source_fragment_ids": requirement.signal_source_fragment_ids,
        "confidence": requirement.confidence,
        "client_requirement_id": requirement.client_requirement_id,
        "mandatory": requirement.mandatory,
        "response_expected": requirement.response_expected,
        "why_it_is_implied": requirement.why_it_is_implied,
        "evaluator_concern": requirement.evaluator_concern,
        "response_implication": requirement.response_implication,
        "status": requirement.status,
    }


def response_model_to_json(title: str, requirements: Iterable[Requirement]) -> dict[str, object]:
    requirement_dicts = [requirement_to_dict(requirement) for requirement in requirements]
    return {
        "title": title,
        "requirements": requirement_dicts,
        "response_review_status": "unreviewed",
        "response_scope_confirmed_empty": False,
        "response_decision_contract": {
            "required_item_fields": [
                "decision_id",
                "statement",
                "source_requirement_ids",
                "source_fragment_ids",
                "confidence",
                "review_status",
            ],
            "confidence_options": ["high", "medium"],
            "review_status_options": ["approved"],
        },
        "response_decisions": [],
        "response_authoring_contract": {
            "required_item_fields": [
                "authoring_id",
                "requirement_id",
                "approved_decision_ids",
                "answer_narrative",
                "delivery_commitment",
                "technical_position",
                "risks_or_dependencies_exposed",
            ]
        },
        "response_authoring": [],
        "technical_response_model_contract": {
            "required_fields": [
                "review_status",
                "solution_scope",
                "target_architecture",
                "integration_approach",
                "security_and_residency",
                "migration_and_transition",
                "support_operating_model",
                "delivery_plan",
                "assumptions_and_gaps",
                "bidder_inputs_required",
            ],
            "review_status_options": ["completed"],
            "bidder_input_item_fields": [
                "input_id",
                "description",
                "rationale",
                "linked_requirement_ids",
                "linked_decision_ids",
                "resolution_guidance",
            ],
        },
        "technical_response_model": {
            "review_status": "unreviewed",
            "solution_scope": "",
            "target_architecture": "",
            "integration_approach": "",
            "security_and_residency": "",
            "migration_and_transition": "",
            "support_operating_model": "",
            "delivery_plan": "",
            "assumptions_and_gaps": "",
            "bidder_inputs_required": [],
        },
        "assumption_contract": {
            "required_item_fields": [
                "assumption_id",
                "assumption",
                "reasoning",
                "linked_requirement_ids",
                "source_fragment_ids",
                "source_decision_ids",
            ]
        },
        "assumptions": [],
        "bidder_input_contract": {
            "required_item_fields": [
                "input_id",
                "description",
                "evidence_type",
                "linked_requirement_ids",
                "linked_decision_ids",
                "placeholder_token",
                "insertion_instructions",
                "applies_to_slide_numbers",
                "status",
                "resolution",
            ],
            "status_options": ["required", "resolved", "not_applicable"],
        },
        "bidder_input_requirements": [],
        "slide_contract": {
            "required_item_fields": [
                "slide_number",
                "title",
                "subtitle",
                "response_intent",
                "linked_requirement_ids",
                "source_decision_ids",
                "content_type",
                "content",
            ],
            "content_type_options": ["prose", "bullets"],
        },
        "slides": [],
        "visual_decision_contract": {
            "required_item_fields": [
                "visual_decision_id",
                "slide_number",
                "visual_required",
                "rationale",
                "visual_form",
                "source_requirement_ids",
                "source_decision_ids",
                "diagram_slug",
                "review_status",
            ],
            "review_status_options": ["approved"],
        },
        "visual_strategy_review_contract": {
            "required_fields": [
                "review_status",
                "overall_strategy",
                "supplemental_visual_notes",
                "diagram_set_sufficiency_rationale",
                "alternative_visual_options_reviewed",
                "why_all_content_only_is_acceptable",
            ],
            "review_status_options": ["completed"],
        },
        "visual_strategy_review": {
            "review_status": "unreviewed",
            "overall_strategy": "",
            "supplemental_visual_notes": "",
            "diagram_set_sufficiency_rationale": "",
            "alternative_visual_options_reviewed": "",
            "why_all_content_only_is_acceptable": "",
        },
        "visual_decisions": [],
        "diagram_contract": {
            "required_spec_fields": [
                "slug",
                "title",
                "visual_form",
                "direction",
                "visual_decision_id",
                "source_requirement_ids",
                "source_decision_ids",
                "nodes",
                "edges",
            ],
            "required_node_fields": ["id", "label", "source_requirement_ids", "source_decision_ids"],
            "required_edge_fields": [
                "source",
                "target",
                "label",
                "source_requirement_ids",
                "source_decision_ids",
            ],
        },
        "diagram_specs": [],
        "coverage_review": {
            "status": "unreviewed",
            "reviewed_artifact_sha256": "",
            "entry_contract": {
                "required_fields": [
                    "requirement_id",
                    "slide_numbers",
                    "status",
                    "reasoning",
                    "evidence_quotes",
                ],
                "status_options": ["covered", "partial", "not covered", "assumption-based"],
            },
            "entries": [],
        },
        "red_team_review": {
            "status": "unreviewed",
            "reviewed_artifact_sha256": "",
            "finding_contract": {
                "required_fields": [
                    "finding_id",
                    "severity",
                    "statement",
                    "linked_requirement_ids",
                    "resolution_status",
                ],
                "severity_options": ["blocker", "warning", "note"],
                "resolution_status_options": ["resolved", "not_applicable"],
            },
            "findings": [],
        },
        "red_flag_audit": {
            "status": "unreviewed",
            "reviewed_artifact_sha256": "",
            "finding_contract": {
                "required_fields": [
                    "flag_id",
                    "severity",
                    "statement",
                    "linked_requirement_ids",
                    "resolution_status",
                ],
                "severity_options": ["blocker", "warning", "note"],
                "resolution_status_options": ["open", "resolved", "not_applicable"],
            },
            "findings": [],
        },
    }


def load_response_model(path: Path) -> dict[str, object]:
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise RuntimeError(f"Response model is invalid JSON: {path}. Re-run phase 2 or restore a valid file.") from exc
    if not isinstance(payload, dict):
        raise RuntimeError(f"Response model payload must be an object: {path}")
    return payload


def save_response_model(path: Path, model: dict[str, object]) -> Path:
    path.write_text(json.dumps(model, indent=2), encoding="utf-8")
    return path


def validate_response_model(model: dict[str, object], model_path: Path) -> None:
    if model.get("response_review_status") != "completed":
        raise RuntimeError(
            f"Complete the Solution Architect / Response Author semantic-authoring review in {model_path}; response_review_status must be completed."
        )

    requirements = as_requirement_dicts(model)
    requirement_map = {str(item.get("req_id") or ""): item for item in requirements}
    decisions = model.get("response_decisions")
    if not isinstance(decisions, list):
        raise RuntimeError(f"Complete {model_path}; response_decisions must be a list.")
    confirmed_empty = model.get("response_scope_confirmed_empty") is True
    if not decisions and not confirmed_empty:
        raise RuntimeError(
            f"Complete {model_path}; provide reviewed response decisions or explicitly confirm the response-decision scope is empty."
        )
    if decisions and confirmed_empty:
        raise RuntimeError(f"Complete {model_path}; response_scope_confirmed_empty conflicts with supplied decisions.")

    seen_ids: set[str] = set()
    covered_requirement_ids: set[str] = set()
    for item in decisions:
        if not isinstance(item, dict):
            raise RuntimeError(f"Complete {model_path}; every response decision must be an object.")
        raw_decision_id = item.get("decision_id")
        if not isinstance(raw_decision_id, str) or not raw_decision_id.strip():
            raise RuntimeError(f"Complete {model_path}; decision_id must be non-empty text.")
        decision_id = raw_decision_id.strip()
        raw_statement = item.get("statement")
        if not isinstance(raw_statement, str) or not raw_statement.strip():
            raise RuntimeError(f"Complete {model_path}; response decision {decision_id} statement must be non-empty text.")
        statement = raw_statement.strip()
        source_requirement_ids = item.get("source_requirement_ids")
        source_fragment_ids = item.get("source_fragment_ids")
        if not decision_id or decision_id in seen_ids:
            raise RuntimeError(f"Complete {model_path}; response decision IDs must be present and unique.")
        if not isinstance(source_requirement_ids, list) or not source_requirement_ids:
            raise RuntimeError(f"Complete {model_path}; response decision {decision_id} needs source requirement IDs.")
        if any(not isinstance(value, str) or not value.strip() for value in source_requirement_ids):
            raise RuntimeError(f"Complete {model_path}; response decision {decision_id} source requirement IDs must be text.")
        normalized_requirement_ids = [value.strip() for value in source_requirement_ids]
        unknown_requirement_ids = [value for value in normalized_requirement_ids if value not in requirement_map]
        if unknown_requirement_ids:
            raise RuntimeError(
                f"Complete {model_path}; response decision {decision_id} references an unknown requirement: {', '.join(unknown_requirement_ids)}."
            )
        if not isinstance(source_fragment_ids, list) or not source_fragment_ids:
            raise RuntimeError(f"Complete {model_path}; response decision {decision_id} needs source fragment IDs.")
        if any(not isinstance(value, str) or not value.strip() for value in source_fragment_ids):
            raise RuntimeError(f"Complete {model_path}; response decision {decision_id} source fragment IDs must be text.")
        allowed_fragment_ids = {
            str(fragment_id)
            for requirement_id in normalized_requirement_ids
            for fragment_id in requirement_map[requirement_id].get("source_fragment_ids") or []
        }
        normalized_fragment_ids = [value.strip() for value in source_fragment_ids]
        if any(value not in allowed_fragment_ids for value in normalized_fragment_ids):
            raise RuntimeError(
                f"Complete {model_path}; response decision {decision_id} references a source fragment outside its linked requirements."
            )
        if item.get("confidence") not in {"high", "medium"}:
            raise RuntimeError(f"Complete {model_path}; response decision {decision_id} needs high or medium confidence.")
        if item.get("review_status") != "approved":
            raise RuntimeError(f"Complete {model_path}; response decision {decision_id} must be approved.")
        covered_requirement_ids.update(normalized_requirement_ids)
        seen_ids.add(decision_id)
    missing_requirement_ids = sorted(set(requirement_map) - covered_requirement_ids)
    if missing_requirement_ids:
        raise RuntimeError(
            f"Complete {model_path}; requirements without an approved response decision: {', '.join(missing_requirement_ids)}."
        )


def validate_response_authoring(model: dict[str, object], model_path: Path) -> None:
    payload = model.get("response_authoring")
    if not isinstance(payload, list):
        raise RuntimeError(f"Complete {model_path}; response_authoring must be a list.")
    requirement_map = {str(item.get("req_id") or ""): item for item in as_requirement_dicts(model)}
    decision_map = approved_decision_map(model)
    seen_ids: set[str] = set()
    covered_requirement_ids: set[str] = set()
    for item in payload:
        if not isinstance(item, dict):
            raise RuntimeError(f"Complete {model_path}; every response authoring item must be an object.")
        raw_authoring_id = item.get("authoring_id")
        authoring_id = raw_authoring_id.strip() if isinstance(raw_authoring_id, str) else ""
        requirement_id = str(item.get("requirement_id") or "").strip()
        if not authoring_id or authoring_id in seen_ids:
            raise RuntimeError(f"Complete {model_path}; response authoring IDs must be present and unique.")
        if requirement_id not in requirement_map:
            raise RuntimeError(f"Complete {model_path}; response authoring {authoring_id} references an unknown requirement.")
        approved_decision_ids = item.get("approved_decision_ids")
        if not isinstance(approved_decision_ids, list) or not approved_decision_ids:
            raise RuntimeError(f"Complete {model_path}; response authoring {authoring_id} needs approved_decision_ids.")
        normalized_decision_ids = []
        for value in approved_decision_ids:
            if not isinstance(value, str) or not value.strip():
                raise RuntimeError(f"Complete {model_path}; response authoring {authoring_id} approved_decision_ids must be text.")
            normalized_decision_ids.append(value.strip())
        unknown_decisions = [value for value in normalized_decision_ids if value not in decision_map]
        if unknown_decisions:
            raise RuntimeError(
                f"Complete {model_path}; response authoring {authoring_id} references an unknown response decision: {', '.join(unknown_decisions)}."
            )
        decision_requirement_ids = {
            str(linked_requirement_id)
            for decision_id in normalized_decision_ids
            for linked_requirement_id in decision_map[decision_id].get("source_requirement_ids") or []
        }
        if requirement_id not in decision_requirement_ids:
            raise RuntimeError(
                f"Complete {model_path}; response authoring {authoring_id} requirement_id is not supported by its approved decisions."
            )
        for field in ("answer_narrative", "delivery_commitment", "technical_position", "risks_or_dependencies_exposed"):
            value = item.get(field)
            if not isinstance(value, str) or not value.strip():
                raise RuntimeError(f"Complete {model_path}; response authoring {authoring_id} {field} must be non-empty text.")
            meta_match = first_meta_drafting_match(value)
            if meta_match:
                raise RuntimeError(
                    f"Complete {model_path}; response authoring {authoring_id} contains meta drafting language ({meta_match!r})."
                )
        seen_ids.add(authoring_id)
        covered_requirement_ids.add(requirement_id)
    missing_requirement_ids = sorted(set(requirement_map) - covered_requirement_ids)
    if missing_requirement_ids:
        raise RuntimeError(
            f"Complete {model_path}; requirements without response authoring: {', '.join(missing_requirement_ids)}."
        )


def validate_technical_response_model(model: dict[str, object], model_path: Path) -> None:
    payload = model.get("technical_response_model")
    if not isinstance(payload, dict):
        raise RuntimeError(f"Complete {model_path}; technical_response_model must be an object.")
    if payload.get("review_status") != "completed":
        raise RuntimeError(f"Complete {model_path}; technical response model review_status must be completed.")
    required_text_fields = (
        "solution_scope",
        "target_architecture",
        "integration_approach",
        "security_and_residency",
        "migration_and_transition",
        "support_operating_model",
        "delivery_plan",
        "assumptions_and_gaps",
    )
    for field in required_text_fields:
        value = payload.get(field)
        if not isinstance(value, str) or not value.strip():
            raise RuntimeError(f"Complete {model_path}; technical_response_model {field} must be non-empty text.")
        meta_match = first_meta_drafting_match(value)
        if meta_match:
            raise RuntimeError(
                f"Complete {model_path}; technical_response_model {field} contains meta drafting language ({meta_match!r})."
            )
    bidder_inputs_required = payload.get("bidder_inputs_required")
    if not isinstance(bidder_inputs_required, list):
        raise RuntimeError(f"Complete {model_path}; technical_response_model bidder_inputs_required must be a list.")
    requirement_map = {str(item.get("req_id") or ""): item for item in as_requirement_dicts(model)}
    decision_map = approved_decision_map(model)
    seen_input_ids: set[str] = set()
    for item in bidder_inputs_required:
        if not isinstance(item, dict):
            raise RuntimeError(f"Complete {model_path}; each technical response bidder input must be an object.")
        input_id = str(item.get("input_id") or "").strip()
        if not input_id or input_id in seen_input_ids:
            raise RuntimeError(f"Complete {model_path}; technical response bidder input IDs must be non-empty and unique.")
        for field in ("description", "rationale", "resolution_guidance"):
            value = item.get(field)
            if not isinstance(value, str) or not value.strip():
                raise RuntimeError(f"Complete {model_path}; technical response bidder input {input_id} {field} must be text.")
        linked_requirement_ids = item.get("linked_requirement_ids")
        if not isinstance(linked_requirement_ids, list) or any(
            not isinstance(value, str) or not value.strip() for value in linked_requirement_ids
        ):
            raise RuntimeError(f"Complete {model_path}; technical response bidder input {input_id} linked_requirement_ids must be text.")
        unknown_requirement_ids = [value for value in linked_requirement_ids if value not in requirement_map]
        if unknown_requirement_ids:
            raise RuntimeError(
                f"Complete {model_path}; technical response bidder input {input_id} references unknown requirements: {', '.join(unknown_requirement_ids)}."
            )
        linked_decision_ids = item.get("linked_decision_ids")
        if not isinstance(linked_decision_ids, list) or any(
            not isinstance(value, str) or not value.strip() for value in linked_decision_ids
        ):
            raise RuntimeError(f"Complete {model_path}; technical response bidder input {input_id} linked_decision_ids must be text.")
        unknown_decision_ids = [value for value in linked_decision_ids if value not in decision_map]
        if unknown_decision_ids:
            raise RuntimeError(
                f"Complete {model_path}; technical response bidder input {input_id} references unknown decisions: {', '.join(unknown_decision_ids)}."
            )
        seen_input_ids.add(input_id)


def validate_red_team_review(
    model: dict[str, object],
    model_path: Path,
    expected_artifact_sha256: str | None = None,
) -> None:
    review = model.get("red_team_review")
    if not isinstance(review, dict) or review.get("status") != "completed":
        raise RuntimeError(f"Complete the LLM red-team review in {model_path} before final approval.")
    if expected_artifact_sha256 and review.get("reviewed_artifact_sha256") != expected_artifact_sha256:
        raise RuntimeError("The reviewed final artifacts changed after the LLM red-team review.")
    findings = review.get("findings")
    if not isinstance(findings, list):
        raise RuntimeError(f"Complete {model_path}; red-team findings must be a list.")
    requirement_ids = {str(item.get("req_id") or "") for item in as_requirement_dicts(model)}
    seen_ids: set[str] = set()
    for item in findings:
        if not isinstance(item, dict):
            raise RuntimeError(f"Complete {model_path}; every red-team finding must be an object.")
        raw_finding_id = item.get("finding_id")
        finding_id = raw_finding_id.strip() if isinstance(raw_finding_id, str) else ""
        if not finding_id or finding_id in seen_ids:
            raise RuntimeError(f"Complete {model_path}; red-team finding IDs must be present and unique.")
        if item.get("severity") not in {"blocker", "warning", "note"}:
            raise RuntimeError(f"Complete {model_path}; finding {finding_id} has an invalid severity.")
        if item.get("resolution_status") not in {"resolved", "not_applicable"}:
            raise RuntimeError(f"Complete {model_path}; finding {finding_id} is unresolved.")
        if not isinstance(item.get("statement"), str) or not item["statement"].strip():
            raise RuntimeError(f"Complete {model_path}; finding {finding_id} needs a statement.")
        linked_requirement_ids = item.get("linked_requirement_ids")
        if not isinstance(linked_requirement_ids, list):
            raise RuntimeError(f"Complete {model_path}; finding {finding_id} needs linked_requirement_ids.")
        if any(not isinstance(value, str) or not value.strip() for value in linked_requirement_ids):
            raise RuntimeError(f"Complete {model_path}; finding {finding_id} linked_requirement_ids must be text.")
        unknown_ids = [value for value in linked_requirement_ids if value not in requirement_ids]
        if unknown_ids:
            raise RuntimeError(
                f"Complete {model_path}; finding {finding_id} references an unknown requirement: {', '.join(unknown_ids)}."
            )
        seen_ids.add(finding_id)


def render_red_team_review_markdown(model: dict[str, object]) -> str:
    review = model.get("red_team_review")
    status = str(review.get("status") or "unreviewed") if isinstance(review, dict) else "unreviewed"
    findings = review.get("findings") or [] if isinstance(review, dict) else []
    lines = ["Red-Team Findings", "", f"Status: {status}", ""]
    if not findings:
        lines.append("- No findings recorded.")
    for finding in findings:
        if not isinstance(finding, dict):
            continue
        linked_ids = ", ".join(str(value) for value in finding.get("linked_requirement_ids") or []) or "None"
        lines.extend(
            [
                f"## {finding.get('finding_id', 'Finding')} — {finding.get('severity', 'note')}",
                str(finding.get("statement") or ""),
                f"Linked requirement IDs: {linked_ids}",
                f"Resolution status: {finding.get('resolution_status', 'open')}",
                "",
            ]
        )
    return "\n".join(lines).strip() + "\n"


def validate_red_flag_audit(
    model: dict[str, object],
    model_path: Path,
    expected_artifact_sha256: str | None = None,
) -> int:
    audit = model.get("red_flag_audit")
    if not isinstance(audit, dict) or audit.get("status") != "completed":
        raise RuntimeError(f"Complete the Beacon red-flag audit in {model_path} before final approval.")
    if expected_artifact_sha256 and audit.get("reviewed_artifact_sha256") != expected_artifact_sha256:
        raise RuntimeError("The reviewed final artifacts changed after the Beacon red-flag audit.")
    findings = audit.get("findings")
    if not isinstance(findings, list):
        raise RuntimeError(f"Complete {model_path}; red-flag audit findings must be a list.")
    requirement_ids = {str(item.get("req_id") or "") for item in as_requirement_dicts(model)}
    seen_ids: set[str] = set()
    open_blockers = 0
    for item in findings:
        if not isinstance(item, dict):
            raise RuntimeError(f"Complete {model_path}; every red-flag audit finding must be an object.")
        raw_flag_id = item.get("flag_id")
        flag_id = raw_flag_id.strip() if isinstance(raw_flag_id, str) else ""
        if not flag_id or flag_id in seen_ids:
            raise RuntimeError(f"Complete {model_path}; red-flag audit IDs must be present and unique.")
        severity = item.get("severity")
        if severity not in {"blocker", "warning", "note"}:
            raise RuntimeError(f"Complete {model_path}; red-flag {flag_id} has an invalid severity.")
        resolution_status = item.get("resolution_status")
        if resolution_status not in {"open", "resolved", "not_applicable"}:
            raise RuntimeError(f"Complete {model_path}; red-flag {flag_id} has an invalid resolution status.")
        if not isinstance(item.get("statement"), str) or not item["statement"].strip():
            raise RuntimeError(f"Complete {model_path}; red-flag {flag_id} needs a statement.")
        linked_requirement_ids = item.get("linked_requirement_ids")
        if not isinstance(linked_requirement_ids, list):
            raise RuntimeError(f"Complete {model_path}; red-flag {flag_id} needs linked_requirement_ids.")
        if any(not isinstance(value, str) or not value.strip() for value in linked_requirement_ids):
            raise RuntimeError(f"Complete {model_path}; red-flag {flag_id} linked_requirement_ids must be text.")
        unknown_ids = [value for value in linked_requirement_ids if value not in requirement_ids]
        if unknown_ids:
            raise RuntimeError(
                f"Complete {model_path}; red-flag {flag_id} references an unknown requirement: {', '.join(unknown_ids)}."
            )
        if severity == "blocker" and resolution_status == "open":
            open_blockers += 1
        seen_ids.add(flag_id)
    return open_blockers


def render_red_flag_audit_markdown(
    model: dict[str, object],
    coverage_blocker_count: int,
    open_audit_blocker_count: int,
) -> str:
    audit = model.get("red_flag_audit")
    findings = audit.get("findings") or [] if isinstance(audit, dict) else []
    total_blockers = coverage_blocker_count + open_audit_blocker_count
    lines = [
        "Red-Flag Report",
        "",
        f"Final readiness: {'ready' if total_blockers == 0 else 'blocked'}",
        f"Coverage blockers: {coverage_blocker_count}",
        f"Open Beacon blockers: {open_audit_blocker_count}",
        "",
        "Beacon audit findings:",
    ]
    if not findings:
        lines.append("- No findings recorded.")
    for finding in findings:
        if not isinstance(finding, dict):
            continue
        linked_ids = ", ".join(str(value) for value in finding.get("linked_requirement_ids") or []) or "None"
        lines.extend(
            [
                f"- [{finding.get('severity', 'note')}] {finding.get('flag_id', 'Flag')}: "
                f"{finding.get('statement', '')}",
                f"  Linked requirement IDs: {linked_ids}",
                f"  Resolution status: {finding.get('resolution_status', 'open')}",
            ]
        )
    return "\n".join(lines).strip() + "\n"


def build_assumptions(model: dict[str, object]) -> list[dict[str, object]]:
    payload = model.get("assumptions") or []
    assumptions = [item for item in payload if isinstance(item, dict)] if isinstance(payload, list) else []
    model["assumptions"] = assumptions
    return assumptions


def build_response_authoring(model: dict[str, object]) -> list[dict[str, object]]:
    payload = model.get("response_authoring") or []
    entries = [item for item in payload if isinstance(item, dict)] if isinstance(payload, list) else []
    model["response_authoring"] = entries
    return entries


def build_technical_response_model(model: dict[str, object]) -> dict[str, object]:
    payload = model.get("technical_response_model")
    technical_model = payload if isinstance(payload, dict) else {}
    technical_model.setdefault("review_status", "unreviewed")
    technical_model.setdefault("solution_scope", "")
    technical_model.setdefault("target_architecture", "")
    technical_model.setdefault("integration_approach", "")
    technical_model.setdefault("security_and_residency", "")
    technical_model.setdefault("migration_and_transition", "")
    technical_model.setdefault("support_operating_model", "")
    technical_model.setdefault("delivery_plan", "")
    technical_model.setdefault("assumptions_and_gaps", "")
    technical_model.setdefault("bidder_inputs_required", [])
    model["technical_response_model"] = technical_model
    return technical_model


def render_response_authoring_markdown(model: dict[str, object]) -> str:
    entries = list(model.get("response_authoring") or build_response_authoring(model))
    lines = ["Response Authoring", "", "Status: Reviewed bidder-answer narratives before slide drafting.", ""]
    if not entries:
        lines.append("- No response-authoring entries recorded.")
        return "\n".join(lines).strip() + "\n"
    for item in entries:
        approved_decision_ids = ", ".join(str(value) for value in item.get("approved_decision_ids") or []) or "None"
        lines.extend(
            [
                f"## {item.get('authoring_id', 'AUTH-???')} — {item.get('requirement_id', 'REQ-???')}",
                f"Approved decision IDs: {approved_decision_ids}",
                f"Answer narrative: {item.get('answer_narrative', '')}",
                f"Delivery commitment: {item.get('delivery_commitment', '')}",
                f"Technical position: {item.get('technical_position', '')}",
                f"Risks or dependencies exposed: {item.get('risks_or_dependencies_exposed', '')}",
                "",
            ]
        )
    return "\n".join(lines).strip() + "\n"


def render_technical_response_model_markdown(model: dict[str, object]) -> str:
    technical_model = build_technical_response_model(model)
    lines = ["Technical Response Model", "", f"Review status: {technical_model.get('review_status', 'unreviewed')}", ""]
    lines.extend(
        [
            "Use this artifact for the reviewed pre-slide technical response, not as a generic placeholder.",
            "When the approved evidence supports technical specificity, address applications, servers or runtimes, databases or storage, integrations, protocols, hosting or network boundaries, control considerations, and tradeoffs or excluded scope.",
            "Keep every statement grounded in approved requirements, response decisions, and source fragments.",
            "",
        ]
    )
    sections = [
        ("Solution scope", technical_model.get("solution_scope")),
        ("Target architecture", technical_model.get("target_architecture")),
        ("Integration approach", technical_model.get("integration_approach")),
        ("Security and residency", technical_model.get("security_and_residency")),
        ("Migration and transition", technical_model.get("migration_and_transition")),
        ("Support operating model", technical_model.get("support_operating_model")),
        ("Delivery plan", technical_model.get("delivery_plan")),
        ("Assumptions and gaps", technical_model.get("assumptions_and_gaps")),
    ]
    for title, content in sections:
        lines.extend([f"## {title}", str(content or ""), ""])
    bidder_inputs = technical_model.get("bidder_inputs_required") or []
    lines.append("## Bidder inputs required")
    if not bidder_inputs:
        lines.append("- No bidder-owned input requirements recorded.")
    for item in bidder_inputs:
        if not isinstance(item, dict):
            continue
        linked_requirements = ", ".join(str(value) for value in item.get("linked_requirement_ids") or []) or "None"
        linked_decisions = ", ".join(str(value) for value in item.get("linked_decision_ids") or []) or "None"
        lines.extend(
            [
                f"- {item.get('input_id', 'INPUT-???')}: {item.get('description', '')}",
                f"  Rationale: {item.get('rationale', '')}",
                f"  Linked requirement IDs: {linked_requirements}",
                f"  Linked decision IDs: {linked_decisions}",
                f"  Resolution guidance: {item.get('resolution_guidance', '')}",
            ]
        )
    return "\n".join(lines).strip() + "\n"


def render_approved_response_handoff_markdown(model: dict[str, object]) -> str:
    requirements_payload = model.get("requirements")
    decisions_payload = model.get("response_decisions")
    authoring_payload = model.get("response_authoring")
    assumptions_payload = model.get("assumptions")
    requirements = [
        item
        for item in requirements_payload
        if isinstance(item, dict) and item.get("status") == "active"
    ] if isinstance(requirements_payload, list) else []
    decisions = [
        item
        for item in decisions_payload
        if isinstance(item, dict) and item.get("review_status") == "approved"
    ] if isinstance(decisions_payload, list) else []
    authoring_entries = [item for item in authoring_payload if isinstance(item, dict)] if isinstance(authoring_payload, list) else []
    authoring_by_requirement = {
        str(item.get("requirement_id") or ""): item
        for item in authoring_entries
        if str(item.get("requirement_id") or "")
    }
    technical_model = build_technical_response_model(model)
    bidder_inputs_payload = technical_model.get("bidder_inputs_required")
    bidder_inputs = [item for item in bidder_inputs_payload if isinstance(item, dict)] if isinstance(bidder_inputs_payload, list) else []
    assumptions = [item for item in assumptions_payload if isinstance(item, dict)] if isinstance(assumptions_payload, list) else []
    lines = [
        "Approved Response Handoff\n",
        "Use this compact Phase 3 handoff before rereading the larger response artifacts. It carries only the approved active response subset needed by slide drafting, bidder-proof mapping, visuals, and final review.",
        "",
        "Efficiency guidance:",
        "- Start from this handoff in Phases 4-6.",
        "- Open `outputs/response-model.json` only to update the owned structured section.",
        "- Reopen the larger markdown artifacts only when you need deeper wording or traceability detail.",
        "",
        f"Response review status: {model.get('response_review_status') or 'unreviewed'}",
        f"Active requirements: {len(requirements)}",
        f"Approved response decisions: {len(decisions)}",
        f"Response authoring entries: {len(authoring_entries)}",
        f"Bidder input requirements: {len(bidder_inputs)}",
        f"Assumptions: {len(assumptions)}",
        "",
        "Active response subset:",
    ]
    if not requirements:
        lines.append("- No active requirements are currently available.")
    for requirement in requirements:
        req_id = str(requirement.get("req_id") or "REQ-???")
        linked_decisions = [
            str(item.get("decision_id") or "")
            for item in decisions
            if req_id in [str(value) for value in item.get("source_requirement_ids") or []]
        ]
        linked_decision_text = ", ".join(value for value in linked_decisions if value) or "None"
        authoring = authoring_by_requirement.get(req_id)
        lines.extend(
            [
                f"- {req_id} | {requirement.get('category') or ''} | {requirement.get('text') or ''}",
                f"  - Approved decision IDs: {linked_decision_text}",
            ]
        )
        if authoring:
            lines.append(f"  - Answer narrative: {authoring.get('answer_narrative') or ''}")
        response_expected = str(requirement.get("response_expected") or "").strip()
        if response_expected:
            lines.append(f"  - Response expected: {response_expected}")
    lines.extend(["", "Technical response model highlights:"])
    sections = [
        ("Solution scope", technical_model.get("solution_scope")),
        ("Target architecture", technical_model.get("target_architecture")),
        ("Integration approach", technical_model.get("integration_approach")),
        ("Security and residency", technical_model.get("security_and_residency")),
        ("Migration and transition", technical_model.get("migration_and_transition")),
        ("Support operating model", technical_model.get("support_operating_model")),
        ("Delivery plan", technical_model.get("delivery_plan")),
        ("Assumptions and gaps", technical_model.get("assumptions_and_gaps")),
    ]
    for title, content in sections:
        text = str(content or "").strip()
        if text:
            lines.append(f"- {title}: {text}")
    lines.append("")
    lines.append("Bidder-owned proof still visible to later phases:")
    if not bidder_inputs:
        lines.append("- No bidder-owned input requirements recorded.")
    for item in bidder_inputs:
        linked_requirements = ", ".join(str(value) for value in item.get("linked_requirement_ids") or []) or "None"
        lines.extend(
            [
                f"- {item.get('input_id', 'INPUT-???')}: {item.get('description', '')}",
                f"  - Linked requirement IDs: {linked_requirements}",
                f"  - Resolution guidance: {item.get('resolution_guidance', '')}",
            ]
        )
    lines.append("")
    lines.append("Protective assumptions:")
    if not assumptions:
        lines.append("- No approved assumptions were recorded.")
    for item in assumptions:
        lines.extend(
            [
                f"- {item.get('assumption', '')}",
                f"  - Reasoning: {item.get('reasoning', '')}",
            ]
        )
    return "\n".join(lines).strip() + "\n"


def render_bidder_proof_markdown(model: dict[str, object]) -> str:
    entries = model.get("bidder_input_requirements") or []
    technical_model = model.get("technical_response_model")
    technical_inputs = technical_model.get("bidder_inputs_required") if isinstance(technical_model, dict) else []
    lines = [
        "Bidder-Proof Insertion Map",
        "",
        "Use this artifact to track bidder-owned proof that must be inserted before any external submission.",
        "Every entry must stay traceable to approved requirements, approved response decisions, and exact slide locations.",
        "",
    ]
    if not isinstance(entries, list):
        entries = []
    if entries:
        rendered_entries = entries
    elif isinstance(technical_inputs, list) and technical_inputs:
        rendered_entries = [
            {
                "input_id": str(item.get("input_id") or "INPUT-???"),
                "description": str(item.get("description") or ""),
                "evidence_type": "bidder-owned proof",
                "placeholder_token": f"{{{{BIDDER_INPUT:{str(item.get('input_id') or 'INPUT-???')}}}}}",
                "insertion_instructions": str(item.get("resolution_guidance") or ""),
                "applies_to_slide_numbers": [],
                "linked_requirement_ids": list(item.get("linked_requirement_ids") or []),
                "linked_decision_ids": list(item.get("linked_decision_ids") or []),
                "status": "required",
                "resolution": "",
            }
            for item in technical_inputs
            if isinstance(item, dict)
        ]
    else:
        rendered_entries = []
    if not rendered_entries:
        lines.append("- No bidder-proof insertion entries recorded.")
        return "\n".join(lines).strip() + "\n"
    for item in rendered_entries:
        if not isinstance(item, dict):
            continue
        linked_requirements = ", ".join(str(value) for value in item.get("linked_requirement_ids") or []) or "None"
        linked_decisions = ", ".join(str(value) for value in item.get("linked_decision_ids") or []) or "None"
        slide_numbers = ", ".join(str(value) for value in item.get("applies_to_slide_numbers") or []) or "None"
        status = str(item.get("status") or "required")
        status_text = "bidder-owned proof pending" if status == "required" else status.replace("_", " ")
        lines.extend(
            [
                f"## {item.get('input_id', 'INPUT-???')}",
                f"Description: {item.get('description', '')}",
                f"Evidence type: {item.get('evidence_type', '')}",
                f"Placeholder token: {item.get('placeholder_token', '')}",
                f"Insertion instructions: {item.get('insertion_instructions', '')}",
                f"Applies to slide numbers: {slide_numbers}",
                f"Linked requirement IDs: {linked_requirements}",
                f"Linked decision IDs: {linked_decisions}",
                f"Status: {status_text}",
            ]
        )
        resolution = str(item.get("resolution") or "").strip()
        if resolution:
            lines.append(f"Resolution: {resolution}")
        lines.append("")
    return "\n".join(lines).strip() + "\n"


def render_final_submission_pack_markdown(
    slide_pack_text: str,
    bidder_proof_text: str,
    final_review_digest: str,
) -> str:
    lines = [
        "Final Submission Pack",
        "",
        "This is the canonical final submission-ready candidate artifact generated after approved Phase 6 review.",
        f"Final review digest: {final_review_digest}",
        "",
        "Readiness distinction:",
        "- workflow_complete: all runtime phases are approved",
        "- submission_ready_candidate: the reviewed response content passed coverage, bidder-proof, and final audit checks",
        "- final_ready: this canonical final submission pack exists and matches the approved Phase 6 seal",
        "",
        "## Response Pack",
        "",
        slide_pack_text.strip(),
        "",
        "## Bidder-Proof Status",
        "",
        bidder_proof_text.strip(),
        "",
    ]
    return "\n".join(lines).strip() + "\n"


def approved_decision_map(model: dict[str, object]) -> dict[str, dict[str, Any]]:
    decisions = model.get("response_decisions")
    if not isinstance(decisions, list):
        return {}
    return {
        str(item.get("decision_id")): item
        for item in decisions
        if isinstance(item, dict) and item.get("review_status") == "approved" and item.get("decision_id")
    }


def validate_decision_provenance(
    model: dict[str, object],
    item: dict[str, object],
    linked_requirement_ids: list[str],
    context: str,
    model_path: Path,
) -> None:
    decision_map = approved_decision_map(model)
    source_decision_ids = item.get("source_decision_ids")
    if not isinstance(source_decision_ids, list) or not source_decision_ids:
        raise RuntimeError(f"Complete {model_path}; {context} needs source decision IDs.")
    if any(not isinstance(value, str) or not value.strip() for value in source_decision_ids):
        raise RuntimeError(f"Complete {model_path}; {context} source decision IDs must be text.")
    normalized_decision_ids = [value.strip() for value in source_decision_ids]
    unknown_ids = [value for value in normalized_decision_ids if value not in decision_map]
    if unknown_ids:
        raise RuntimeError(
            f"Complete {model_path}; {context} references an unknown response decision: {', '.join(unknown_ids)}."
        )
    decision_requirement_ids = {
        str(requirement_id)
        for decision_id in normalized_decision_ids
        for requirement_id in decision_map[decision_id].get("source_requirement_ids") or []
    }
    unsupported_requirements = [value for value in linked_requirement_ids if value not in decision_requirement_ids]
    if unsupported_requirements:
        raise RuntimeError(
            f"Complete {model_path}; {context} links requirements not supported by its response decisions: "
            f"{', '.join(unsupported_requirements)}."
        )
    source_fragment_ids = item.get("source_fragment_ids")
    if isinstance(source_fragment_ids, list):
        decision_fragment_ids = {
            str(fragment_id)
            for decision_id in normalized_decision_ids
            for fragment_id in decision_map[decision_id].get("source_fragment_ids") or []
        }
        unsupported_fragments = [str(value) for value in source_fragment_ids if str(value) not in decision_fragment_ids]
        if unsupported_fragments:
            raise RuntimeError(
                f"Complete {model_path}; {context} links source fragments not supported by its response decisions: "
                f"{', '.join(unsupported_fragments)}."
            )


def validate_assumptions(model: dict[str, object], model_path: Path) -> None:
    requirement_map = {str(item.get("req_id") or ""): item for item in as_requirement_dicts(model)}
    assumptions = model.get("assumptions")
    if not isinstance(assumptions, list):
        raise RuntimeError(f"Complete {model_path}; assumptions must be a list.")
    seen_ids: set[str] = set()
    for item in assumptions:
        if not isinstance(item, dict):
            raise RuntimeError(f"Complete {model_path}; every assumption must be an object.")
        raw_assumption_id = item.get("assumption_id")
        assumption_id = raw_assumption_id.strip() if isinstance(raw_assumption_id, str) else ""
        if not assumption_id or assumption_id in seen_ids:
            raise RuntimeError(f"Complete {model_path}; assumption IDs must be present and unique.")
        if (
            not isinstance(item.get("assumption"), str)
            or not item["assumption"].strip()
            or not isinstance(item.get("reasoning"), str)
            or not item["reasoning"].strip()
        ):
            raise RuntimeError(f"Complete {model_path}; assumption {assumption_id} needs assumption and reasoning text.")
        linked_requirement_ids = item.get("linked_requirement_ids")
        if not isinstance(linked_requirement_ids, list) or not linked_requirement_ids:
            raise RuntimeError(f"Complete {model_path}; assumption {assumption_id} needs linked requirement IDs.")
        if any(not isinstance(value, str) or not value.strip() for value in linked_requirement_ids):
            raise RuntimeError(f"Complete {model_path}; assumption {assumption_id} linked requirement IDs must be text.")
        normalized_requirement_ids = [value.strip() for value in linked_requirement_ids]
        unknown_ids = [value for value in normalized_requirement_ids if value not in requirement_map]
        if unknown_ids:
            raise RuntimeError(
                f"Complete {model_path}; assumption {assumption_id} references an unknown requirement: {', '.join(unknown_ids)}."
            )
        validate_decision_provenance(
            model,
            item,
            normalized_requirement_ids,
            f"assumption {assumption_id}",
            model_path,
        )
        source_fragment_ids = item.get("source_fragment_ids")
        if not isinstance(source_fragment_ids, list) or not source_fragment_ids:
            raise RuntimeError(f"Complete {model_path}; assumption {assumption_id} needs source fragment IDs.")
        if any(not isinstance(value, str) or not value.strip() for value in source_fragment_ids):
            raise RuntimeError(f"Complete {model_path}; assumption {assumption_id} source fragment IDs must be text.")
        allowed_fragment_ids = {
            str(fragment_id)
            for requirement_id in normalized_requirement_ids
            for fragment_id in requirement_map[requirement_id].get("source_fragment_ids") or []
        }
        if any(value not in allowed_fragment_ids for value in source_fragment_ids):
            raise RuntimeError(
                f"Complete {model_path}; assumption {assumption_id} references a source fragment outside its linked requirements."
            )
        seen_ids.add(assumption_id)


def validate_bidder_input_requirements(
    model: dict[str, object],
    model_path: Path,
    *,
    require_resolved: bool = False,
) -> None:
    payload = model.get("bidder_input_requirements") or []
    if not isinstance(payload, list):
        raise RuntimeError(f"Complete {model_path}; bidder_input_requirements must be a list.")
    technical_model = model.get("technical_response_model")
    technical_inputs = technical_model.get("bidder_inputs_required") if isinstance(technical_model, dict) else []
    if technical_inputs is None:
        technical_inputs = []
    if not isinstance(technical_inputs, list):
        raise RuntimeError(f"Complete {model_path}; technical_response_model bidder_inputs_required must be a list.")
    technical_input_map = {
        str(item.get("input_id") or "").strip(): item
        for item in technical_inputs
        if isinstance(item, dict) and str(item.get("input_id") or "").strip()
    }
    slides = model.get("slides")
    valid_slide_numbers: set[int] = set()
    if isinstance(slides, list):
        valid_slide_numbers = {
            int(item["slide_number"])
            for item in slides
            if isinstance(item, dict) and type(item.get("slide_number")) is int
        }
    requirement_map = {str(item.get("req_id") or ""): item for item in as_requirement_dicts(model)}
    decision_map = approved_decision_map(model)
    seen_ids: set[str] = set()
    unresolved: list[str] = []
    for item in payload:
        if not isinstance(item, dict):
            raise RuntimeError(f"Complete {model_path}; every bidder input requirement must be an object.")
        raw_input_id = item.get("input_id")
        input_id = raw_input_id.strip() if isinstance(raw_input_id, str) else ""
        if not input_id or input_id in seen_ids:
            raise RuntimeError(f"Complete {model_path}; bidder input IDs must be non-empty text and unique.")
        for field in ("description", "evidence_type", "placeholder_token", "insertion_instructions"):
            value = item.get(field)
            if not isinstance(value, str) or not value.strip():
                raise RuntimeError(f"Complete {model_path}; bidder input {input_id} {field} must be non-empty text.")
        placeholder_token = str(item.get("placeholder_token") or "")
        if input_id not in placeholder_token:
            raise RuntimeError(
                f"Complete {model_path}; bidder input {input_id} placeholder_token must explicitly reference the input ID."
            )
        linked_requirement_ids = item.get("linked_requirement_ids")
        if not isinstance(linked_requirement_ids, list) or not linked_requirement_ids:
            raise RuntimeError(f"Complete {model_path}; bidder input {input_id} needs linked_requirement_ids.")
        if any(not isinstance(value, str) or not value.strip() for value in linked_requirement_ids):
            raise RuntimeError(f"Complete {model_path}; bidder input {input_id} linked_requirement_ids must be text.")
        normalized_requirement_ids = [value.strip() for value in linked_requirement_ids]
        unknown_requirement_ids = [value for value in normalized_requirement_ids if value not in requirement_map]
        if unknown_requirement_ids:
            raise RuntimeError(
                f"Complete {model_path}; bidder input {input_id} references unknown requirements: {', '.join(unknown_requirement_ids)}."
            )
        linked_decision_ids = item.get("linked_decision_ids")
        if not isinstance(linked_decision_ids, list) or not linked_decision_ids:
            raise RuntimeError(f"Complete {model_path}; bidder input {input_id} needs linked_decision_ids.")
        if any(not isinstance(value, str) or not value.strip() for value in linked_decision_ids):
            raise RuntimeError(f"Complete {model_path}; bidder input {input_id} linked_decision_ids must be text.")
        normalized_decision_ids = [value.strip() for value in linked_decision_ids]
        unknown_decision_ids = [value for value in normalized_decision_ids if value not in decision_map]
        if unknown_decision_ids:
            raise RuntimeError(
                f"Complete {model_path}; bidder input {input_id} references unknown decisions: {', '.join(unknown_decision_ids)}."
            )
        decision_requirement_ids = {
            str(requirement_id)
            for decision_id in normalized_decision_ids
            for requirement_id in decision_map[decision_id].get("source_requirement_ids") or []
        }
        unsupported_requirement_ids = [
            requirement_id for requirement_id in normalized_requirement_ids if requirement_id not in decision_requirement_ids
        ]
        if unsupported_requirement_ids:
            raise RuntimeError(
                f"Complete {model_path}; bidder input {input_id} links requirements not supported by its approved decisions: "
                f"{', '.join(unsupported_requirement_ids)}."
            )
        technical_item = technical_input_map.get(input_id)
        if technical_item is not None:
            expected_requirement_ids = {
                str(value).strip() for value in technical_item.get("linked_requirement_ids") or [] if str(value).strip()
            }
            expected_decision_ids = {
                str(value).strip() for value in technical_item.get("linked_decision_ids") or [] if str(value).strip()
            }
            if set(normalized_requirement_ids) != expected_requirement_ids:
                raise RuntimeError(
                    f"Complete {model_path}; bidder input {input_id} must preserve the technical response linked_requirement_ids."
                )
            if set(normalized_decision_ids) != expected_decision_ids:
                raise RuntimeError(
                    f"Complete {model_path}; bidder input {input_id} must preserve the technical response linked_decision_ids."
                )
        slide_numbers = item.get("applies_to_slide_numbers")
        if not isinstance(slide_numbers, list) or not slide_numbers:
            raise RuntimeError(f"Complete {model_path}; bidder input {input_id} needs applies_to_slide_numbers.")
        if any(type(value) is not int or value < 1 for value in slide_numbers):
            raise RuntimeError(f"Complete {model_path}; bidder input {input_id} slide numbers must be positive integers.")
        unknown_slides = [str(value) for value in slide_numbers if valid_slide_numbers and value not in valid_slide_numbers]
        if unknown_slides:
            raise RuntimeError(
                f"Complete {model_path}; bidder input {input_id} references unknown slides: {', '.join(unknown_slides)}."
            )
        status = item.get("status")
        if status not in {"required", "resolved", "not_applicable"}:
            raise RuntimeError(
                f"Complete {model_path}; bidder input {input_id} status must be required, resolved, or not_applicable."
            )
        resolution = item.get("resolution")
        if status in {"resolved", "not_applicable"} and (not isinstance(resolution, str) or not resolution.strip()):
            raise RuntimeError(f"Complete {model_path}; bidder input {input_id} needs resolution text.")
        if require_resolved and status == "required":
            unresolved.append(input_id)
        seen_ids.add(input_id)
    missing_input_ids = sorted(set(technical_input_map) - seen_ids)
    if missing_input_ids:
        raise RuntimeError(
            f"Complete {model_path}; missing bidder-proof mapping for: {', '.join(missing_input_ids)}."
        )
    if require_resolved and unresolved:
        raise RuntimeError(
            f"Complete {model_path}; unresolved bidder input requirements remain: {', '.join(sorted(unresolved))}."
        )


def first_meta_drafting_match(text: str) -> str | None:
    for pattern in META_DRAFTING_PATTERNS:
        match = pattern.search(text)
        if match:
            return match.group(0)
    return None


def render_assumptions_markdown(model: dict[str, object]) -> str:
    assumptions = list(model.get("assumptions") or build_assumptions(model))
    lines = ["Assumptions\n"]
    for item in assumptions:
        lines.append(f"- Assumption: {item['assumption']}")
        lines.append(f"  Reasoning: {item['reasoning']}")
        lines.append("")
    return "\n".join(lines).strip() + "\n"


def render_requirements_list_markdown(requirements: Iterable[dict[str, object]]) -> str:
    requirements = list(requirements)
    lines = ["Requirements\n"]
    if not requirements:
        lines.append("No explicit requirement sentences were extracted.\n")
        return "\n".join(lines)
    for heading, kind in (("Explicit requirements", "explicit"), ("Implied requirements", "implied")):
        items = [item for item in requirements if item.get("kind") == kind]
        if not items:
            continue
        lines.extend([heading, ""])
        for requirement in items:
            lines.append(
                f"{requirement['req_id']} | {requirement['kind']} | "
                f"{requirement['category']} | {requirement['text']}"
            )
            lines.append(f"  Source: {requirement['source_path']}")
            if kind == "implied":
                raw_signal_sources = requirement.get("signal_source_fragment_ids")
                signal_source_values = raw_signal_sources if isinstance(raw_signal_sources, list) else []
                signal_sources = ", ".join(str(value) for value in signal_source_values) or "None"
                lines.append(f"  Signal source fragment IDs: {signal_sources}")
                lines.append(f"  Why it is implied: {requirement.get('why_it_is_implied') or ''}")
                lines.append(f"  Evaluator concern: {requirement.get('evaluator_concern') or ''}")
                lines.append(f"  Response implication: {requirement.get('response_implication') or ''}")
            lines.append("")
    return "\n".join(lines).strip() + "\n"


def render_requirements_markdown(model: dict[str, object]) -> str:
    return render_requirements_list_markdown(as_requirement_dicts(model))


def render_implied_requirements_handoff_markdown(requirements: Iterable[Requirement]) -> str:
    implied = [requirement for requirement in requirements if requirement.kind == "implied" and requirement.status == "active"]
    lines = [
        "Implied Requirements Handoff\n",
        "Use this handoff after Phase 2 approval so later specialists preserve hidden evaluator expectations without deterministic semantic forcing.",
        "",
        "Phase 3 use:",
        "- Helix and Quill must turn each implied requirement's evaluator concern and response implication into explicit reviewed response treatment.",
        "- Shield must check whether the implied requirement exposes an unresolved assumption or protective qualifier.",
        "",
        "Phase 4 use:",
        "- Forge must give implied requirements visible narrative weight when they materially shape slide sequencing, emphasis, or message depth.",
        "",
        "Phase 5 use:",
        "- Lens must consider whether any implied requirement creates a justified visual need or stronger content-only rationale.",
        "",
    ]
    if not implied:
        lines.append("No active implied requirements were approved in Phase 2.")
        return "\n".join(lines).strip() + "\n"
    lines.append("Approved implied requirements:")
    for requirement in implied:
        signal_sources = ", ".join(requirement.signal_source_fragment_ids) or "None"
        lines.extend(
            [
                f"- {requirement.req_id} | {requirement.category} | {requirement.text}",
                f"  - Signal source fragment IDs: {signal_sources}",
                f"  - Why it is implied: {requirement.why_it_is_implied or ''}",
                f"  - Evaluator concern: {requirement.evaluator_concern or ''}",
                f"  - Response implication: {requirement.response_implication or ''}",
                "  - Downstream expectation: Carry this hidden ask into response design, assumptions, slide emphasis, and visual review where the approved response needs it.",
            ]
        )
    return "\n".join(lines).strip() + "\n"


def render_pack_merge_handoff_markdown(
    source_pack_assessment: dict[str, object],
    review: dict[str, object],
    requirements: Iterable[Requirement],
    source_fragments: Iterable[dict[str, object]] | None = None,
) -> str:
    active_requirements = [requirement for requirement in requirements if requirement.status == "active"]

    def string_list(value: object) -> list[str]:
        if not isinstance(value, list):
            return []
        return [str(item) for item in value if isinstance(item, str)]

    fragment_path_map: dict[str, str] = {}
    if source_fragments is not None:
        for item in source_fragments:
            if not isinstance(item, dict):
                continue
            fragment_id = str(item.get("fragment_id") or "").strip()
            document_path = str(item.get("document_path") or "").strip()
            if fragment_id and document_path:
                fragment_path_map[fragment_id] = document_path

    requirement_paths: dict[str, set[str]] = {}
    for requirement in active_requirements:
        paths = {requirement.source_path} if requirement.source_path else set()
        paths.update(
            fragment_path_map[fragment_id]
            for fragment_id in requirement.source_fragment_ids
            if fragment_id in fragment_path_map
        )
        requirement_paths[requirement.req_id] = paths

    primary_paths = string_list(source_pack_assessment.get("primary_document_paths"))
    amendment_paths = string_list(source_pack_assessment.get("amendment_document_paths"))
    clarification_paths = string_list(source_pack_assessment.get("clarification_document_paths"))
    dense_annex_paths = string_list(source_pack_assessment.get("dense_annex_document_paths"))

    def render_path_list(title: str, paths: list[str], empty_text: str) -> list[str]:
        lines = [title]
        if not paths:
            lines.append(f"- {empty_text}")
            return lines
        lines.extend(f"- {path}" for path in paths)
        return lines

    def requirements_for_paths(paths: list[str]) -> list[Requirement]:
        path_set = set(paths)
        return [
            requirement
            for requirement in active_requirements
            if requirement_paths.get(requirement.req_id, set()).intersection(path_set)
        ]

    def render_requirement_list(title: str, items: list[Requirement], empty_text: str) -> list[str]:
        lines = [title]
        if not items:
            lines.append(f"- {empty_text}")
            return lines
        for requirement in items:
            source_fragments = ", ".join(requirement.source_fragment_ids) or "None"
            lines.append(f"- {requirement.req_id} | {requirement.category} | {requirement.text}")
            lines.append(f"  - Source fragments: {source_fragments}")
        return lines

    lines = [
        "Pack Merge Handoff\n",
        "Use this handoff after Phase 2 approval so later specialists preserve reviewed pack-merging decisions and dense-annex synthesis without re-reading the raw pack independently.",
        "",
        f"Pack family: {source_pack_assessment.get('pack_family') or 'Unspecified'}",
        f"Sufficiency status: {source_pack_assessment.get('sufficiency_status') or 'Unspecified'}",
        f"Phase 1 merge guidance: {source_pack_assessment.get('merge_guidance') or 'None recorded.'}",
        f"Dense annex handling notes: {source_pack_assessment.get('dense_annex_handling_notes') or 'None recorded.'}",
        f"Phase 2 merge notes: {review.get('pack_merge_notes') or 'None recorded.'}",
        "",
        "Downstream use:",
        "- Phase 3 must keep amendment, clarification, and dense-annex decisions visible in response design, response authoring, and protective assumptions.",
        "- Phase 4 must keep superseding amendments, clarified scope, and dense-annex obligations visible in slide emphasis and slide count.",
        "- Phase 5 must avoid visuals that contradict the reviewed pack merge and should preserve dense-annex obligations when visual summaries compress the story.",
        "",
    ]
    lines.extend(render_path_list("Primary controlling documents:", primary_paths, "No primary documents were recorded."))
    lines.append("")
    lines.extend(render_path_list("Amendment documents to apply:", amendment_paths, "No amendment documents were recorded."))
    lines.append("")
    lines.extend(render_path_list("Clarification documents to carry forward:", clarification_paths, "No clarification documents were recorded."))
    lines.append("")
    lines.extend(render_path_list("Dense annex documents to synthesize:", dense_annex_paths, "No dense annex documents were recorded."))
    lines.append("")
    lines.extend(
        render_requirement_list(
            "Active requirements grounded in amendment documents:",
            requirements_for_paths(amendment_paths),
            "No active requirements are currently sourced from amendment documents.",
        )
    )
    lines.append("")
    lines.extend(
        render_requirement_list(
            "Active requirements grounded in clarification documents:",
            requirements_for_paths(clarification_paths),
            "No active requirements are currently sourced from clarification documents.",
        )
    )
    lines.append("")
    lines.extend(
        render_requirement_list(
            "Active requirements grounded in dense annex documents:",
            requirements_for_paths(dense_annex_paths),
            "No active requirements are currently sourced from dense annex documents.",
        )
    )
    return "\n".join(lines).strip() + "\n"


def build_slide_specs(model: dict[str, object]) -> list[dict[str, object]]:
    payload = model.get("slides") or []
    slides = [item for item in payload if isinstance(item, dict)] if isinstance(payload, list) else []
    model["slides"] = slides
    return slides


def validate_slide_specs(model: dict[str, object], slide_path: Path) -> None:
    requirements = as_requirement_dicts(model)
    requirement_ids = {str(item.get("req_id") or "") for item in requirements}
    slides = model.get("slides")
    if not isinstance(slides, list) or (requirement_ids and not slides):
        raise RuntimeError(f"Complete {slide_path}; the Slide Strategist must author the slide pack.")

    seen_numbers: set[int] = set()
    linked_ids: set[str] = set()
    for item in slides:
        if not isinstance(item, dict):
            raise RuntimeError(f"Complete {slide_path}; every slide must be an object.")
        number = item.get("slide_number")
        if type(number) is not int or number < 1 or number in seen_numbers:
            raise RuntimeError(f"Complete {slide_path}; slide numbers must be positive integers and unique.")
        seen_numbers.add(number)
        if not isinstance(item.get("title"), str) or not item["title"].strip():
            raise RuntimeError(f"Complete {slide_path}; slide {number} needs a text title.")
        if not isinstance(item.get("subtitle"), str) or not item["subtitle"].strip():
            raise RuntimeError(f"Complete {slide_path}; slide {number} subtitle must be text.")
        if not isinstance(item.get("response_intent"), str) or not item["response_intent"].strip():
            raise RuntimeError(f"Complete {slide_path}; slide {number} response_intent must be text.")
        meta_match = first_meta_drafting_match(str(item.get("response_intent") or ""))
        if meta_match:
            raise RuntimeError(
                f"Complete {slide_path}; slide {number} contains meta drafting language ({meta_match!r}). Write the bidder answer, not author guidance."
            )

        item_requirement_ids = item.get("linked_requirement_ids")
        if not isinstance(item_requirement_ids, list) or not item_requirement_ids:
            raise RuntimeError(f"Complete {slide_path}; slide {number} needs linked requirement IDs.")
        if any(not isinstance(value, str) or not value.strip() for value in item_requirement_ids):
            raise RuntimeError(f"Complete {slide_path}; slide {number} linked requirement IDs must be text.")
        normalized_ids = [value.strip() for value in item_requirement_ids]
        unknown_ids = [value for value in normalized_ids if value not in requirement_ids]
        if unknown_ids:
            raise RuntimeError(
                f"Complete {slide_path}; slide {number} references an unknown requirement: {', '.join(unknown_ids)}."
            )
        linked_ids.update(normalized_ids)
        validate_decision_provenance(
            model,
            item,
            normalized_ids,
            f"slide {number}",
            slide_path,
        )
        content_type = item.get("content_type")
        content = item.get("content")
        if content_type == "prose" and not isinstance(content, str):
            raise RuntimeError(f"Complete {slide_path}; slide {number} prose content must be text.")
        has_prose = content_type == "prose" and isinstance(content, str) and bool(content.strip())
        has_bullets = (
            content_type == "bullets"
            and isinstance(content, list)
            and bool(content)
            and all(isinstance(value, str) and bool(value.strip()) for value in content)
        )
        if not (has_prose or has_bullets):
            raise RuntimeError(f"Complete {slide_path}; slide {number} needs non-empty prose or bullet content.")
        content_text = content.strip() if has_prose and isinstance(content, str) else "\n".join(content if isinstance(content, list) else [])
        meta_match = first_meta_drafting_match(content_text)
        if meta_match:
            raise RuntimeError(
                f"Complete {slide_path}; slide {number} contains meta drafting language ({meta_match!r}). Write the bidder answer, not author guidance."
            )

    missing_ids = sorted(requirement_ids - linked_ids)
    if missing_ids:
        raise RuntimeError(f"Complete {slide_path}; requirements are not linked to a slide: {', '.join(missing_ids)}.")


def render_slide_pack_markdown(model: dict[str, object]) -> str:
    slides = list(model.get("slides") or build_slide_specs(model))
    lines = [
        "Slide Pack - RFP Response Draft\n",
        "This file is generated from approved requirements, reviewed response decisions, response authoring, and the reviewed technical response model, and is intended to be refined in VS Code without losing traceability.",
        "",
        "Phase 3 inputs to use before writing slides:",
        "- outputs/review/approved-response-handoff.md",
        "- outputs/response-authoring.md",
        "- outputs/technical-response-model.md",
        "- outputs/assumptions.md",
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
        source_decisions = ", ".join(slide.get("source_decision_ids") or []) or "None"
        lines.append(f"Linked response decision IDs: {source_decisions}")
        lines.append("")
        lines.append("Content:")
        if slide.get("content_type") == "bullets":
            for item in slide.get("content") or []:
                lines.append(f"- {item}")
        else:
            lines.append(str(slide.get("content") or ""))
        lines.append("")
    return "\n".join(lines).strip() + "\n"


def parse_slide_pack_markdown(text: str) -> list[dict[str, object]]:
    header_pattern = re.compile(r"^## Slide\s+(\d+):\s*(.+?)\s*$", flags=re.MULTILINE)
    matches = list(header_pattern.finditer(text))
    slides: list[dict[str, object]] = []
    for index, match in enumerate(matches):
        block_end = matches[index + 1].start() if index + 1 < len(matches) else len(text)
        block = text[match.end():block_end]

        def field(label: str) -> str:
            field_match = re.search(rf"^{re.escape(label)}:\s*(.*?)\s*$", block, flags=re.MULTILINE)
            return field_match.group(1).strip() if field_match else ""

        content_match = re.search(r"^Content:\s*\n([\s\S]*)", block, flags=re.MULTILINE)
        content_text = content_match.group(1).strip() if content_match else ""
        content_lines = [line.strip() for line in content_text.splitlines() if line.strip()]
        bullet_lines = [line[2:].strip() for line in content_lines if line.startswith("- ")]
        if content_lines and len(bullet_lines) == len(content_lines):
            content_type = "bullets"
            content: object = bullet_lines
        else:
            content_type = "prose"
            content = content_text

        linked_field = field("Linked requirement IDs")
        linked_requirement_ids = [
            value.strip()
            for value in linked_field.split(",")
            if value.strip() and value.strip().lower() != "none"
        ]
        source_decision_field = field("Linked response decision IDs")
        source_decision_ids = [
            value.strip()
            for value in source_decision_field.split(",")
            if value.strip() and value.strip().lower() != "none"
        ]
        slides.append(
            {
                "slide_number": int(match.group(1)),
                "title": match.group(2).strip(),
                "subtitle": field("Subtitle"),
                "response_intent": field("RFP response intent"),
                "linked_requirement_ids": linked_requirement_ids,
                "source_decision_ids": source_decision_ids,
                "content_type": content_type,
                "content": content,
            }
        )
    return slides


def build_diagram_specs(model: dict[str, object]) -> list[dict[str, object]]:
    payload = model.get("diagram_specs") or []
    specs = [item for item in payload if isinstance(item, dict)] if isinstance(payload, list) else []
    model["diagram_specs"] = specs
    return specs


def validate_visual_decisions(model: dict[str, object], model_path: Path) -> None:
    slides = model.get("slides")
    if not isinstance(slides, list):
        raise RuntimeError(f"Complete {model_path}; approved slides must be a list before visual review.")
    slide_map = {
        int(item["slide_number"]): item
        for item in slides
        if isinstance(item, dict) and type(item.get("slide_number")) is int
    }
    strategy_review = model.get("visual_strategy_review")
    if not isinstance(strategy_review, dict):
        raise RuntimeError(f"Complete {model_path}; visual_strategy_review must be an object.")
    if strategy_review.get("review_status") != "completed":
        raise RuntimeError(f"Complete {model_path}; visual_strategy_review review_status must be completed.")
    overall_strategy = strategy_review.get("overall_strategy")
    if not isinstance(overall_strategy, str) or not overall_strategy.strip():
        raise RuntimeError(f"Complete {model_path}; visual_strategy_review overall_strategy must be non-empty text.")
    supplemental_notes = strategy_review.get("supplemental_visual_notes")
    if not isinstance(supplemental_notes, str) or not supplemental_notes.strip():
        raise RuntimeError(f"Complete {model_path}; visual_strategy_review supplemental_visual_notes must be non-empty text.")
    diagram_set_sufficiency = strategy_review.get("diagram_set_sufficiency_rationale")
    if not isinstance(diagram_set_sufficiency, str) or not diagram_set_sufficiency.strip():
        raise RuntimeError(
            f"Complete {model_path}; visual_strategy_review diagram_set_sufficiency_rationale must be non-empty text."
        )
    alternatives_reviewed = strategy_review.get("alternative_visual_options_reviewed")
    if not isinstance(alternatives_reviewed, str) or not alternatives_reviewed.strip():
        raise RuntimeError(
            f"Complete {model_path}; visual_strategy_review alternative_visual_options_reviewed must be non-empty text."
        )
    decisions = model.get("visual_decisions")
    if not isinstance(decisions, list):
        raise RuntimeError(f"Complete {model_path}; visual_decisions must be a list.")
    seen_ids: set[str] = set()
    seen_slides: set[int] = set()
    seen_diagram_slugs: set[str] = set()
    has_required_diagram = False
    for item in decisions:
        if not isinstance(item, dict):
            raise RuntimeError(f"Complete {model_path}; every visual decision must be an object.")
        raw_decision_id = item.get("visual_decision_id")
        decision_id = raw_decision_id.strip() if isinstance(raw_decision_id, str) else ""
        slide_number = item.get("slide_number")
        if not decision_id or decision_id in seen_ids:
            raise RuntimeError(f"Complete {model_path}; visual decision IDs must be non-empty text and unique.")
        if type(slide_number) is not int or slide_number < 1:
            raise RuntimeError(f"Complete {model_path}; each visual decision needs a positive integer slide number.")
        if slide_number not in slide_map or slide_number in seen_slides:
            raise RuntimeError(f"Complete {model_path}; each visual decision must reference one unique approved slide.")
        if not isinstance(item.get("visual_required"), bool):
            raise RuntimeError(f"Complete {model_path}; visual decision {decision_id} needs a boolean visual_required value.")
        if not isinstance(item.get("rationale"), str) or not item["rationale"].strip():
            raise RuntimeError(f"Complete {model_path}; visual decision {decision_id} rationale must be text.")
        source_requirement_ids = item.get("source_requirement_ids")
        if not isinstance(source_requirement_ids, list) or not source_requirement_ids:
            raise RuntimeError(f"Complete {model_path}; visual decision {decision_id} needs source requirement IDs.")
        normalized_requirement_ids = [str(value) for value in source_requirement_ids]
        slide_requirement_ids = {
            str(value) for value in slide_map[slide_number].get("linked_requirement_ids") or []
        }
        unsupported_ids = [value for value in normalized_requirement_ids if value not in slide_requirement_ids]
        if unsupported_ids:
            raise RuntimeError(
                f"Complete {model_path}; visual decision {decision_id} references requirements outside its slide: "
                f"{', '.join(unsupported_ids)}."
            )
        validate_decision_provenance(
            model,
            item,
            normalized_requirement_ids,
            f"visual decision {decision_id}",
            model_path,
        )
        diagram_slug = item.get("diagram_slug")
        if item["visual_required"]:
            visual_form = item.get("visual_form")
            if not isinstance(visual_form, str) or not visual_form.strip():
                raise RuntimeError(
                    f"Complete {model_path}; visual decision {decision_id} visual_form must be non-empty text."
                )
            if not isinstance(diagram_slug, str) or not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", diagram_slug):
                raise RuntimeError(
                    f"Complete {model_path}; visual decision {decision_id} requires a lowercase kebab-case diagram_slug."
                )
            if diagram_slug in seen_diagram_slugs:
                raise RuntimeError(f"Complete {model_path}; visual decision diagram_slug must be unique.")
            seen_diagram_slugs.add(diagram_slug)
            has_required_diagram = True
        elif diagram_slug not in {None, ""}:
            raise RuntimeError(f"Complete {model_path}; content-only visual decision {decision_id} cannot name a diagram.")
        if item.get("review_status") != "approved":
            raise RuntimeError(f"Complete {model_path}; visual decision {decision_id} must be approved.")
        seen_ids.add(decision_id)
        seen_slides.add(slide_number)
    if seen_slides != set(slide_map):
        raise RuntimeError(f"Complete {model_path}; Lens must author one visual decision for every approved slide.")
    if not has_required_diagram:
        all_content_only_reason = strategy_review.get("why_all_content_only_is_acceptable")
        if not isinstance(all_content_only_reason, str) or not all_content_only_reason.strip():
            raise RuntimeError(
                f"Complete {model_path}; visual_strategy_review why_all_content_only_is_acceptable must be non-empty text when all slides remain content-only."
            )


def validate_diagram_specs(model: dict[str, object], specs_path: Path) -> None:
    requirement_ids = {str(item.get("req_id") or "") for item in as_requirement_dicts(model)}
    visual_payload = model.get("visual_decisions")
    visual_decision_map = {
        str(item.get("visual_decision_id")): item
        for item in visual_payload
        if isinstance(item, dict)
        and item.get("review_status") == "approved"
        and item.get("visual_required") is True
        and item.get("visual_decision_id")
    } if isinstance(visual_payload, list) else {}
    specs = model.get("diagram_specs")
    if not isinstance(specs, list):
        raise RuntimeError(f"Complete {specs_path}; diagram_specs must be a list.")

    seen_slugs: set[str] = set()

    def validate_links(values: object, context: str) -> list[str]:
        if not isinstance(values, list) or not values:
            raise RuntimeError(f"Complete {specs_path}; {context} needs source requirement IDs.")
        normalized_ids = [str(value) for value in values]
        unknown_ids = [value for value in normalized_ids if value not in requirement_ids]
        if unknown_ids:
            raise RuntimeError(
                f"Complete {specs_path}; {context} references an unknown requirement: {', '.join(unknown_ids)}."
            )
        return normalized_ids

    for spec in specs:
        if not isinstance(spec, dict):
            raise RuntimeError(f"Complete {specs_path}; every diagram specification must be an object.")
        slug_value = str(spec.get("slug") or "").strip()
        raw_title = spec.get("title")
        title = raw_title.strip() if isinstance(raw_title, str) else ""
        if not slug_value or slug_value in seen_slugs or not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", slug_value):
            raise RuntimeError(f"Complete {specs_path}; diagram slugs must be unique lowercase kebab-case values.")
        if not title:
            raise RuntimeError(f"Complete {specs_path}; diagram {slug_value} title must be non-empty text.")
        if MERMAID_CONTROL_PATTERN.search(title):
            raise RuntimeError(f"Complete {specs_path}; diagram {slug_value} needs a Mermaid-safe title.")
        if spec.get("direction") not in {"TB", "TD", "BT", "RL", "LR"}:
            raise RuntimeError(f"Complete {specs_path}; diagram {slug_value} has an invalid direction.")
        visual_decision_id = str(spec.get("visual_decision_id") or "")
        visual_decision = visual_decision_map.get(visual_decision_id)
        if not visual_decision or visual_decision.get("diagram_slug") != slug_value:
            raise RuntimeError(
                f"Complete {specs_path}; diagram {slug_value} must implement its approved visual decision."
            )
        spec_visual_form = spec.get("visual_form")
        if (
            not isinstance(spec_visual_form, str)
            or not spec_visual_form.strip()
            or spec_visual_form != visual_decision.get("visual_form")
        ):
            raise RuntimeError(
                f"Complete {specs_path}; diagram {slug_value} must match its approved visual_form."
            )
        spec_requirement_ids = validate_links(spec.get("source_requirement_ids"), f"diagram {slug_value}")
        validate_decision_provenance(
            model,
            spec,
            spec_requirement_ids,
            f"diagram {slug_value}",
            specs_path,
        )
        nodes = spec.get("nodes")
        edges = spec.get("edges")
        if not isinstance(nodes, list) or not nodes:
            raise RuntimeError(f"Complete {specs_path}; diagram {slug_value} needs at least one node.")
        if not isinstance(edges, list):
            raise RuntimeError(f"Complete {specs_path}; diagram {slug_value} edges must be a list.")
        node_ids: set[str] = set()
        for node in nodes:
            if not isinstance(node, dict):
                raise RuntimeError(f"Complete {specs_path}; every node in {slug_value} must be an object.")
            node_id = str(node.get("id") or "").strip()
            raw_label = node.get("label")
            label = raw_label.strip() if isinstance(raw_label, str) else ""
            if (
                not node_id
                or node_id in node_ids
                or not MERMAID_NODE_ID_PATTERN.fullmatch(node_id)
            ):
                raise RuntimeError(
                    f"Complete {specs_path}; node IDs in {slug_value} must be unique Mermaid-safe identifiers."
                )
            if not label:
                raise RuntimeError(f"Complete {specs_path}; node {node_id} label must be non-empty text.")
            if MERMAID_CONTROL_PATTERN.search(label):
                raise RuntimeError(f"Complete {specs_path}; node {node_id} needs a Mermaid-safe plain-text label.")
            node_requirement_ids = validate_links(node.get("source_requirement_ids"), f"node {node_id}")
            validate_decision_provenance(
                model,
                node,
                node_requirement_ids,
                f"node {node_id}",
                specs_path,
            )
            node_ids.add(node_id)
        for edge in edges:
            if not isinstance(edge, dict):
                raise RuntimeError(f"Complete {specs_path}; every edge in {slug_value} must be an object.")
            source = str(edge.get("source") or "")
            target = str(edge.get("target") or "")
            if source not in node_ids or target not in node_ids:
                raise RuntimeError(f"Complete {specs_path}; diagram {slug_value} contains a dangling edge.")
            raw_edge_label = edge.get("label")
            if not isinstance(raw_edge_label, str):
                raise RuntimeError(f"Complete {specs_path}; edge {source} to {target} label must be text.")
            edge_label = raw_edge_label
            if MERMAID_CONTROL_PATTERN.search(edge_label):
                raise RuntimeError(f"Complete {specs_path}; edge {source} to {target} needs a Mermaid-safe label.")
            edge_requirement_ids = validate_links(
                edge.get("source_requirement_ids"),
                f"edge {source} to {target}",
            )
            validate_decision_provenance(
                model,
                edge,
                edge_requirement_ids,
                f"edge {source} to {target}",
                specs_path,
            )
        seen_slugs.add(slug_value)
    required_slugs = {str(item.get("diagram_slug")) for item in visual_decision_map.values()}
    missing_slugs = sorted(required_slugs - seen_slugs)
    if missing_slugs:
        raise RuntimeError(
            f"Complete {specs_path}; approved visual decisions lack diagram specs: {', '.join(missing_slugs)}."
        )


def render_visual_plan_markdown(model: dict[str, object]) -> str:
    strategy_review = model.get("visual_strategy_review")
    strategy = strategy_review if isinstance(strategy_review, dict) else {}
    payload = model.get("visual_decisions")
    decisions = [item for item in payload if isinstance(item, dict)] if isinstance(payload, list) else []
    lines = [
        "Visual Plan\n",
        "Status: Diagram planning based only on approved response content.",
        "",
        "Visual decision source: outputs/response-model.json",
        "",
        "Pack-level visual strategy:",
        f"- Overall strategy: {strategy.get('overall_strategy') or 'Pending review.'}",
        f"- Supplemental notes: {strategy.get('supplemental_visual_notes') or 'Pending review.'}",
        f"- Diagram-set sufficiency: {strategy.get('diagram_set_sufficiency_rationale') or 'Pending review.'}",
        f"- Alternatives reviewed: {strategy.get('alternative_visual_options_reviewed') or 'Pending review.'}",
    ]
    if decisions and all(item.get("visual_required") is not True for item in decisions):
        lines.append(
            f"- All-content-only acknowledgement: {strategy.get('why_all_content_only_is_acceptable') or 'Pending review.'}"
        )
    lines.extend(
        [
            "",
            "Approved slide visual decisions:",
        ]
    )
    for item in decisions:
        mode = f"diagram `{item['diagram_slug']}`" if item.get("visual_required") else "content-only"
        lines.append(f"- Slide {item['slide_number']}: {mode} — {item['rationale']}")
    lines.append("")
    lines.append("Rules:")
    lines.append("- no diagram family or diagram count is mandatory")
    lines.append("- use approved plain text labels only: no <br> and no inline HTML")
    lines.append("- keep every diagram element and relationship tied to approved response content")
    return "\n".join(lines).strip() + "\n"


def write_diagram_artifacts(diagrams_dir: Path, model: dict[str, object]) -> list[Path]:
    diagrams_dir.mkdir(parents=True, exist_ok=True)
    for existing_path in diagrams_dir.iterdir():
        if existing_path.is_dir() and not existing_path.is_symlink():
            shutil.rmtree(existing_path)
        else:
            existing_path.unlink()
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
                    "- Diagram generated only from an approved diagram specification.",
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
        if not MERMAID_NODE_ID_PATTERN.fullmatch(str(node["id"])):
            raise RuntimeError("Cannot render a diagram with a non-Mermaid-safe node ID.")
        if MERMAID_CONTROL_PATTERN.search(str(node["label"])):
            raise RuntimeError("Cannot render a diagram with a non-Mermaid-safe node label.")
        lines.append(f"    {node['id']}[{sanitize_label(str(node['label']))}]")
    for edge in edges:
        label = sanitize_label(str(edge.get("label") or ""))
        if MERMAID_CONTROL_PATTERN.search(label):
            raise RuntimeError("Cannot render a diagram with a non-Mermaid-safe edge label.")
        connector = f" -->|{label}| " if label else " --> "
        lines.append(f"    {edge['source']}{connector}{edge['target']}")
    return "\n".join(lines)


def build_structural_coverage_rows(model: dict[str, object]) -> list[CoverageRow]:
    requirements = as_requirement_dicts(model)
    slides = list(model.get("slides") or [])
    rows: list[CoverageRow] = []
    for requirement in requirements:
        req_id = requirement["req_id"]
        linked_slides = [slide for slide in slides if req_id in slide.get("linked_requirement_ids", [])]
        if not linked_slides:
            status = "not covered"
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


def validate_coverage_review(
    model: dict[str, object],
    model_path: Path,
    expected_artifact_sha256: str | None = None,
) -> dict[str, dict[str, object]]:
    review = model.get("coverage_review")
    if not isinstance(review, dict) or review.get("status") != "completed":
        raise RuntimeError(f"Complete {model_path}; the Coverage Mapper review must be completed.")
    if expected_artifact_sha256 and review.get("reviewed_artifact_sha256") != expected_artifact_sha256:
        raise RuntimeError("The reviewed final artifacts changed after the Coverage Mapper review.")
    entries = review.get("entries")
    if not isinstance(entries, list):
        raise RuntimeError(f"Complete {model_path}; coverage review entries must be a list.")
    requirement_ids = {str(item.get("req_id") or "") for item in as_requirement_dicts(model)}
    slides = model.get("slides")
    if not isinstance(slides, list):
        raise RuntimeError(f"Complete {model_path}; final slides must be a list.")
    slide_map = {
        int(item["slide_number"]): item
        for item in slides
        if isinstance(item, dict) and isinstance(item.get("slide_number"), int)
    }
    entry_map: dict[str, dict[str, object]] = {}
    for entry in entries:
        if not isinstance(entry, dict):
            raise RuntimeError(f"Complete {model_path}; every coverage review entry must be an object.")
        requirement_id = str(entry.get("requirement_id") or "")
        if not requirement_id or requirement_id in entry_map or requirement_id not in requirement_ids:
            raise RuntimeError(f"Complete {model_path}; coverage review requirement IDs must be known and unique.")
        status = entry.get("status")
        if status not in {"covered", "partial", "not covered", "assumption-based"}:
            raise RuntimeError(f"Complete {model_path}; coverage entry {requirement_id} has an invalid status.")
        if not isinstance(entry.get("reasoning"), str) or not entry["reasoning"].strip():
            raise RuntimeError(f"Complete {model_path}; coverage entry {requirement_id} reasoning must be text.")
        slide_numbers = entry.get("slide_numbers")
        if not isinstance(slide_numbers, list) or any(type(value) is not int for value in slide_numbers):
            raise RuntimeError(f"Complete {model_path}; coverage entry {requirement_id} needs integer slide numbers.")
        if len(set(slide_numbers)) != len(slide_numbers):
            raise RuntimeError(f"Complete {model_path}; coverage entry {requirement_id} has duplicate slide numbers.")
        for slide_number in slide_numbers:
            slide = slide_map.get(slide_number)
            if not slide or requirement_id not in (slide.get("linked_requirement_ids") or []):
                raise RuntimeError(
                    f"Complete {model_path}; coverage entry {requirement_id} references an unlinked slide."
                )
        evidence_quotes = entry.get("evidence_quotes")
        if not isinstance(evidence_quotes, list):
            raise RuntimeError(f"Complete {model_path}; coverage entry {requirement_id} evidence_quotes must be a list.")
        if any(not isinstance(value, str) or not value.strip() for value in evidence_quotes):
            raise RuntimeError(
                f"Complete {model_path}; coverage entry {requirement_id} evidence quotes must be non-empty text."
            )
        if status == "covered" and not evidence_quotes:
            raise RuntimeError(
                f"Complete {model_path}; covered requirement {requirement_id} needs exact slide evidence."
            )
        slide_content = "\n".join(
            "\n".join(str(value) for value in slide.get("content") or [])
            if slide.get("content_type") == "bullets" and isinstance(slide.get("content"), list)
            else str(slide.get("content") or "")
            for slide_number in slide_numbers
            for slide in [slide_map[slide_number]]
        )
        invalid_quotes = [value for value in evidence_quotes if value not in slide_content]
        if invalid_quotes:
            raise RuntimeError(
                f"Complete {model_path}; coverage entry {requirement_id} must quote exact slide evidence."
            )
        entry_map[requirement_id] = entry
    if set(entry_map) != requirement_ids:
        missing = sorted(requirement_ids - set(entry_map))
        extra = sorted(set(entry_map) - requirement_ids)
        detail = ", ".join(missing + extra)
        raise RuntimeError(f"Complete {model_path}; coverage review must contain exactly one entry per requirement: {detail}.")
    return entry_map


def build_coverage_rows(
    model: dict[str, object],
    expected_artifact_sha256: str | None = None,
) -> list[CoverageRow]:
    entry_map = validate_coverage_review(
        model,
        Path("response-model.json"),
        expected_artifact_sha256,
    )
    slides = model.get("slides")
    slide_map = {
        int(item["slide_number"]): item
        for item in slides
        if isinstance(slides, list) and isinstance(item, dict) and isinstance(item.get("slide_number"), int)
    } if isinstance(slides, list) else {}
    rows: list[CoverageRow] = []
    for requirement in as_requirement_dicts(model):
        requirement_id = str(requirement["req_id"])
        entry = entry_map[requirement_id]
        raw_slide_numbers = entry.get("slide_numbers")
        slide_numbers = [int(value) for value in raw_slide_numbers] if isinstance(raw_slide_numbers, list) else []
        slide_refs = "; ".join(
            f"Slide {number}: {slide_map[number]['title']}" for number in slide_numbers
        ) or "No mapped slide"
        rows.append(
            CoverageRow(
                req_id=requirement_id,
                requirement=str(requirement["text"]),
                category=str(requirement["category"]),
                status=str(entry["status"]),
                evidence=f"{slide_refs}. Review: {entry['reasoning']}",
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


def as_requirement_dicts(model: dict[str, object]) -> list[dict[str, Any]]:
    payload = model.get("requirements") or []
    return [item for item in payload if isinstance(item, dict)]


def sanitize_label(text: str) -> str:
    cleaned = re.sub(r"<[^>]+>", " ", text)
    cleaned = cleaned.replace("\n", " ").replace("\r", " ")
    return re.sub(r"\s+", " ", cleaned).strip()
