from __future__ import annotations

import json
import re
import shutil
from pathlib import Path
from typing import Any, Iterable

from .models import CoverageRow, Requirement

MERMAID_NODE_ID_PATTERN = re.compile(r"[A-Za-z][A-Za-z0-9_]*")
MERMAID_CONTROL_PATTERN = re.compile(r"[\r\n`<>\[\]{}()|;]")



def requirement_to_dict(requirement: Requirement) -> dict[str, Any]:
    return {
        "req_id": requirement.req_id,
        "kind": requirement.kind,
        "category": requirement.category,
        "text": requirement.text,
        "source_path": requirement.source_path,
        "source_excerpt": requirement.source_excerpt,
        "source_fragment_ids": requirement.source_fragment_ids,
        "confidence": requirement.confidence,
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
            f"Complete the RFP Architect response-design review in {model_path}; response_review_status must be completed."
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


def render_assumptions_markdown(model: dict[str, object]) -> str:
    assumptions = list(model.get("assumptions") or build_assumptions(model))
    lines = ["Assumptions\n"]
    for item in assumptions:
        lines.append(f"- Assumption: {item['assumption']}")
        lines.append(f"  Reasoning: {item['reasoning']}")
        lines.append("")
    return "\n".join(lines).strip() + "\n"


def render_requirements_markdown(model: dict[str, object]) -> str:
    requirements = as_requirement_dicts(model)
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
            lines.append("")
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

    missing_ids = sorted(requirement_ids - linked_ids)
    if missing_ids:
        raise RuntimeError(f"Complete {slide_path}; requirements are not linked to a slide: {', '.join(missing_ids)}.")


def render_slide_pack_markdown(model: dict[str, object]) -> str:
    slides = list(model.get("slides") or build_slide_specs(model))
    lines = [
        "Slide Pack - RFP Response Draft\n",
        "This file is generated from approved requirements and reviewed response decisions and is intended to be refined in VS Code without losing traceability.",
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
    decisions = model.get("visual_decisions")
    if not isinstance(decisions, list):
        raise RuntimeError(f"Complete {model_path}; visual_decisions must be a list.")
    seen_ids: set[str] = set()
    seen_slides: set[int] = set()
    seen_diagram_slugs: set[str] = set()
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
        elif diagram_slug not in {None, ""}:
            raise RuntimeError(f"Complete {model_path}; content-only visual decision {decision_id} cannot name a diagram.")
        if item.get("review_status") != "approved":
            raise RuntimeError(f"Complete {model_path}; visual decision {decision_id} must be approved.")
        seen_ids.add(decision_id)
        seen_slides.add(slide_number)
    if seen_slides != set(slide_map):
        raise RuntimeError(f"Complete {model_path}; Lens must author one visual decision for every approved slide.")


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
    payload = model.get("visual_decisions")
    decisions = [item for item in payload if isinstance(item, dict)] if isinstance(payload, list) else []
    lines = [
        "Visual Plan\n",
        "Status: Diagram planning based only on approved response content.",
        "",
        "Visual decision source: outputs/response-model.json",
        "",
        "Approved slide visual decisions:",
    ]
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
