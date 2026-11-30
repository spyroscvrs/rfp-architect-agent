from __future__ import annotations

import csv
import json
import re
from dataclasses import asdict, dataclass
from html import unescape
from pathlib import Path
from typing import Iterable

from .ai import AiCallable, build_specialist_payload, public_document_packet, resolve_ai_callable
from .workspace import output_paths_for_workspace, init_workspace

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
    },
    {
        "name": "delivery",
        "keywords": ("roadmap", "phase", "delivery milestone", "timeline", "milestone"),
        "coverage_tokens": ("roadmap", "delivery", "phase"),
    },
    {
        "name": "integration",
        "keywords": ("integration", "api", "interface", "erp", "crm", "integrate"),
        "coverage_tokens": ("integration",),
    },
    {
        "name": "security",
        "keywords": ("security", "access control", "audit", "auditability", "identity", "compliance", "role-based"),
        "coverage_tokens": ("security", "control"),
    },
    {
        "name": "migration",
        "keywords": ("migration", "cutover", "legacy", "current-state", "current state", "data migration"),
        "coverage_tokens": ("migration", "cutover", "transition"),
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
    },
    {
        "name": "governance",
        "keywords": ("governance", "team", "collaboration", "decision-making", "operating model", "training", "support model"),
        "coverage_tokens": ("governance", "operating model", "team"),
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
class Assumption:
    statement: str
    reasoning: str


@dataclass(slots=True)
class Slide:
    number: int
    title: str
    message: str
    bullets: list[str]
    visual: str | None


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
    agent: str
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
    agentic_run_path: Path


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
            return {
                "markdown": markdown,
                "document_json": document_json,
            }
        except Exception:
            return None


def analyze_workspace(
    workspace: Path,
    title: str | None = None,
    *,
    ai_callable: AiCallable | None = None,
    ai_command: str | None = None,
) -> AnalysisResult:
    workspace = init_workspace(Path(workspace))
    extracted_dir = workspace / "working" / "extracted"
    outputs_dir = workspace / "outputs"
    diagrams_dir = outputs_dir / "diagrams"
    diagrams_dir.mkdir(parents=True, exist_ok=True)

    resolved_ai = resolve_ai_callable(ai_callable, ai_command)
    if resolved_ai is None:
        raise RuntimeError(
            "RFP Architect now requires an AI command bridge for proposal synthesis. "
            "Set RFP_ARCHITECT_LLM_COMMAND or pass --ai-command."
        )

    documents = load_documents(workspace / "inputs" / "raw")
    write_extracted_artifacts(documents, extracted_dir)
    requirements = extract_requirements(documents)
    assumptions: list[Assumption] = []
    slides: list[Slide] = []
    coverage_rows: list[CoverageRow] = []
    specialist_passes = build_specialist_pass_sequence()
    red_flags = build_extraction_status_red_flags(documents)

    extracted_path = extracted_dir / "documents.json"
    output_paths = output_paths_for_workspace(workspace)
    requirements_path = output_paths["requirements_path"]
    assumptions_path = output_paths["assumptions_path"]
    slide_pack_path = output_paths["slide_pack_path"]
    visual_plan_path = output_paths["visual_plan_path"]
    traceability_path = output_paths["traceability_path"]
    coverage_matrix_path = output_paths["coverage_matrix_path"]
    specialist_sequence_path = output_paths["specialist_sequence_path"]
    red_flags_path = output_paths["red_flags_path"]
    agentic_run_path = output_paths["agentic_run_path"]

    (
        requirements,
        assumptions,
        slides,
        coverage_rows,
        red_flags,
        agentic_run,
    ) = run_agentic_review_loop(
        title=title or workspace.name,
        workspace=workspace,
        documents=documents,
        requirements=requirements,
        assumptions=assumptions,
        slides=slides,
        coverage_rows=coverage_rows,
        red_flags=red_flags,
        ai_callable=resolved_ai,
        diagrams_dir=diagrams_dir,
    )

    extracted_path.write_text(
        json.dumps([document.public_dict() for document in documents], indent=2),
        encoding="utf-8",
    )
    requirements_path.write_text(render_requirements(requirements), encoding="utf-8")
    assumptions_path.write_text(render_assumptions(assumptions), encoding="utf-8")
    slide_pack_path.write_text(render_slides(slides), encoding="utf-8")
    visual_plan_path.write_text(
        render_visual_plan(
            slides,
            visual_strategy=agentic_run.get("visual_strategy") if isinstance(agentic_run, dict) else None,
            diagram_specs=agentic_run.get("diagram_specs") if isinstance(agentic_run, dict) else None,
        ),
        encoding="utf-8",
    )
    coverage_matrix_path.write_text(render_coverage_matrix(coverage_rows), encoding="utf-8")
    specialist_sequence_path.write_text(render_specialist_pass_sequence(specialist_passes), encoding="utf-8")
    red_flags_path.write_text(render_red_flags(red_flags), encoding="utf-8")
    agentic_run_path.write_text(json.dumps(agentic_run, indent=2), encoding="utf-8")
    traceability_path.write_text(
        json.dumps([asdict(requirement) for requirement in requirements], indent=2),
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
        agentic_run_path=agentic_run_path,
    )


def run_agentic_review_loop(
    *,
    title: str,
    workspace: Path,
    documents: list[DocumentRecord],
    requirements: list[Requirement],
    assumptions: list[Assumption],
    slides: list[Slide],
    coverage_rows: list[CoverageRow],
    red_flags: list[RedFlag],
    ai_callable: AiCallable,
    diagrams_dir: Path,
) -> tuple[list[Requirement], list[Assumption], list[Slide], list[CoverageRow], list[RedFlag], dict[str, object]]:
    baseline = {
        "workspace": str(workspace),
        "requirements": [asdict(item) for item in requirements],
        "ambiguities": [],
        "assumptions": [],
        "slides": [],
        "coverage_rows": [],
        "red_flags": [asdict(item) for item in red_flags],
        "implied_requirements": [],
        "storyline": [],
        "visual_strategy": {},
        "diagram_specs": [],
    }
    current = json.loads(json.dumps(baseline))
    documents_packet = public_document_packet(documents)
    run: dict[str, object] = {
        "enabled": True,
        "workflow_stage": "in_progress",
        "ready": False,
        "steps": [],
    }

    def call_specialist(task: str, *, stage: str = "initial", feedback: str | None = None, trigger: str | None = None) -> dict[str, object]:
        payload = build_specialist_payload(
            task=task,
            title=title,
            documents=documents_packet,
            baseline=baseline,
            current=current,
            stage=stage,
            feedback=feedback,
        )
        output = ai_callable(payload)
        if not isinstance(output, dict):
            raise RuntimeError(f"AI task {task} must return a JSON object.")
        step: dict[str, object] = {
            "task": task,
            "stage": stage,
            "output_keys": sorted(output.keys()),
        }
        if trigger:
            step["trigger"] = trigger
        cast_steps(run).append(step)
        return output

    workflow_start = call_specialist("workflow_conductor", stage="pre_review")
    run["workflow_stage"] = str(workflow_start.get("stage") or "pre_review")

    requirements_output = call_specialist("requirements_analyst")
    ai_requirements = normalize_ai_requirements(requirements_output.get("requirements"), documents)
    ambiguities = normalize_string_list(requirements_output.get("ambiguities"))
    has_extraction_gap = any(document.status != "extracted" for document in documents)
    if not ai_requirements and not ambiguities and not has_extraction_gap:
        raise RuntimeError("requirements_analyst returned no valid requirements.")
    requirements = ai_requirements
    current["requirements"] = [asdict(item) for item in requirements]
    current["ambiguities"] = ambiguities
    baseline["requirements"] = [asdict(item) for item in requirements]
    baseline["ambiguities"] = ambiguities

    implied_output = call_specialist("implied_requirements_analyst")
    implied_requirements = normalize_requirement_fragments(implied_output.get("implied_requirements"), kind="implied", documents=documents)
    response_implications = normalize_string_list(implied_output.get("response_implications"))
    if not implied_requirements and response_implications:
        raise RuntimeError("implied_requirements_analyst returned implications without implied requirements.")
    requirements = merge_requirements(requirements, implied_requirements)
    current["requirements"] = [asdict(item) for item in requirements]
    current["implied_requirements"] = [asdict(item) for item in implied_requirements]
    current["response_implications"] = response_implications

    assumptions_output = call_specialist("assumptions_guardian")
    ai_assumptions = normalize_ai_assumptions(assumptions_output.get("assumptions"))
    if not ai_assumptions:
        raise RuntimeError("assumptions_guardian returned no valid assumptions.")
    assumptions = ai_assumptions
    current["assumptions"] = [asdict(item) for item in assumptions]

    storyboard_output = call_specialist("storyboard_architect")
    storyline = normalize_storyline(storyboard_output.get("storyline"))
    if not storyline:
        raise RuntimeError("storyboard_architect returned no valid storyline.")
    current["storyline"] = storyline
    current["narrative_summary"] = str(storyboard_output.get("narrative_summary") or "").strip()

    slides_output = call_specialist("slide_strategist")
    ai_slides = normalize_ai_slides(slides_output.get("slides"), assumptions)
    if not ai_slides:
        raise RuntimeError("slide_strategist returned no valid slides.")
    slides = apply_ambiguity_slide_guardrails(ai_slides, requirements, ambiguities)
    current["slides"] = [asdict(item) for item in slides]

    visual_output = call_specialist("visual_strategist")
    visual_strategy = normalize_visual_strategy(visual_output)
    if not visual_strategy.get("slide_visuals") and not visual_strategy.get("supplemental_diagrams"):
        raise RuntimeError("visual_strategist returned no usable visual strategy.")
    current["visual_strategy"] = visual_strategy
    expected_diagrams = [
        item
        for item in [*visual_strategy.get("slide_visuals", []), *visual_strategy.get("supplemental_diagrams", [])]
        if isinstance(item, dict) and str(item.get("visual") or "").strip().lower() not in {"", "none"}
    ]

    diagram_output = call_specialist("diagram_architect")
    diagram_specs = normalize_diagram_specs(diagram_output.get("diagram_specs"))
    if expected_diagrams and not diagram_specs:
        raise RuntimeError("diagram_architect returned no diagram specs.")
    slides = apply_diagram_architect_output(slides, diagram_output)
    current["slides"] = [asdict(item) for item in slides]
    current["diagram_specs"] = diagram_specs
    render_ai_diagram_specs(diagram_specs, diagrams_dir)

    coverage_output = call_specialist("coverage_mapper")
    ai_coverage = normalize_ai_coverage_rows(coverage_output.get("coverage_rows"))
    if requirements and not ai_coverage:
        raise RuntimeError("coverage_mapper returned no valid coverage rows.")
    coverage_rows = ai_coverage
    current["coverage_rows"] = [asdict(item) for item in coverage_rows]

    red_team_output = call_specialist("response_red_team")
    revision_brief = str(red_team_output.get("revision_brief") or "").strip()
    revision_applied = False
    if red_team_output.get("revision_required") and revision_brief:
        revised_slides_output = call_specialist(
            "slide_strategist",
            stage="revision",
            feedback=revision_brief,
            trigger=revision_brief,
        )
        revised_slides = normalize_ai_slides(revised_slides_output.get("slides"), assumptions)
        if not revised_slides:
            raise RuntimeError("slide_strategist revision returned no valid slides.")
        slides = apply_ambiguity_slide_guardrails(revised_slides, requirements, ambiguities)
        current["slides"] = [asdict(item) for item in slides]
        revision_applied = True

    if revision_applied:
        revised_visuals = call_specialist("visual_strategist", stage="revision", feedback=revision_brief, trigger=revision_brief)
        visual_strategy = normalize_visual_strategy(revised_visuals)
        if not visual_strategy.get("slide_visuals") and not visual_strategy.get("supplemental_diagrams"):
            raise RuntimeError("visual_strategist revision returned no usable visual strategy.")
        current["visual_strategy"] = visual_strategy
        expected_diagrams = [
            item
            for item in [*visual_strategy.get("slide_visuals", []), *visual_strategy.get("supplemental_diagrams", [])]
            if isinstance(item, dict) and str(item.get("visual") or "").strip().lower() not in {"", "none"}
        ]

        revised_diagrams = call_specialist("diagram_architect", stage="revision", feedback=revision_brief, trigger=revision_brief)
        revised_diagram_specs = normalize_diagram_specs(revised_diagrams.get("diagram_specs"))
        if expected_diagrams and not revised_diagram_specs:
            raise RuntimeError("diagram_architect revision returned no diagram specs.")
        slides = apply_diagram_architect_output(slides, revised_diagrams)
        current["slides"] = [asdict(item) for item in slides]
        current["diagram_specs"] = revised_diagram_specs
        render_ai_diagram_specs(revised_diagram_specs, diagrams_dir)

        revised_coverage = call_specialist("coverage_mapper", stage="revision", feedback=revision_brief, trigger=revision_brief)
        ai_revised_coverage = normalize_ai_coverage_rows(revised_coverage.get("coverage_rows"))
        if requirements and not ai_revised_coverage:
            raise RuntimeError("coverage_mapper revision returned no valid coverage rows.")
        coverage_rows = ai_revised_coverage
        current["coverage_rows"] = [asdict(item) for item in coverage_rows]

    red_flag_output = call_specialist("red_flag_auditor")
    ai_red_flags = normalize_ai_red_flags(red_flag_output.get("red_flags"))
    red_flags = merge_red_flags(red_flags, ai_red_flags)
    current["red_flags"] = [asdict(item) for item in red_flags]

    workflow_end = call_specialist("workflow_conductor", stage="final")
    run["workflow_stage"] = str(workflow_end.get("stage") or "ready_for_human_review")
    run["ready"] = bool(workflow_end.get("ready", False))
    if workflow_end.get("missing_passes"):
        run["missing_passes"] = workflow_end.get("missing_passes")
    if workflow_end.get("next_artifact"):
        run["next_artifact"] = workflow_end.get("next_artifact")

    slides = ensure_assumptions_slide(slides, assumptions)
    renumber_slides(slides)
    coverage_rows = normalize_ai_coverage_rows(current.get("coverage_rows"))
    if requirements and not coverage_rows:
        raise RuntimeError("coverage rows were lost before finalization.")
    red_flags = merge_red_flags(build_red_flags(documents, requirements, assumptions, coverage_rows, ambiguities), ai_red_flags)
    current["coverage_rows"] = [asdict(item) for item in coverage_rows]
    current["red_flags"] = [asdict(item) for item in red_flags]
    run["ambiguities"] = ambiguities
    run["implied_requirements"] = [asdict(item) for item in implied_requirements]
    run["response_implications"] = response_implications
    run["storyline"] = storyline
    run["visual_strategy"] = visual_strategy
    run["diagram_specs"] = diagram_specs if not revision_applied else current.get("diagram_specs", [])
    return requirements, assumptions, slides, coverage_rows, red_flags, run


def cast_steps(run: dict[str, object]) -> list[dict[str, object]]:
    steps = run.setdefault("steps", [])
    if not isinstance(steps, list):
        run["steps"] = []
    return run["steps"]  # type: ignore[return-value]


def normalize_ai_requirements(payload: object, documents: list[DocumentRecord]) -> list[Requirement]:
    return normalize_requirement_fragments(payload, kind=None, documents=documents)


def normalize_requirement_fragments(payload: object, *, kind: str | None, documents: list[DocumentRecord]) -> list[Requirement]:
    if not isinstance(payload, list):
        return []
    default_source = documents[0].path if documents else ""
    output: list[Requirement] = []
    for index, item in enumerate(payload, start=1):
        if not isinstance(item, dict):
            continue
        text = str(item.get("text") or "").strip()
        if not text:
            continue
        output.append(
            Requirement(
                req_id=f"REQ-{index:03d}",
                kind=(kind or str(item.get("kind") or "explicit")).strip().lower() or "explicit",
                category=str(item.get("category") or categorize_sentence(text)).strip().lower() or "general",
                text=text,
                source_path=str(item.get("source_path") or default_source),
                source_excerpt=str(item.get("source_excerpt") or text),
            )
        )
    return output


def merge_requirements(primary: list[Requirement], secondary: list[Requirement]) -> list[Requirement]:
    merged = list(primary)
    seen = {(item.kind, normalize_sentence(item.text)) for item in primary}
    next_index = len(primary) + 1
    for item in secondary:
        key = (item.kind, normalize_sentence(item.text))
        if key in seen:
            continue
        seen.add(key)
        merged.append(
            Requirement(
                req_id=f"REQ-{next_index:03d}",
                kind=item.kind,
                category=item.category,
                text=item.text,
                source_path=item.source_path,
                source_excerpt=item.source_excerpt,
            )
        )
        next_index += 1
    return merged


def normalize_ai_assumptions(payload: object) -> list[Assumption]:
    if not isinstance(payload, list):
        return []
    assumptions: list[Assumption] = []
    for item in payload:
        if not isinstance(item, dict):
            continue
        statement = str(item.get("statement") or "").strip()
        reasoning = str(item.get("reasoning") or "").strip()
        if not statement or not reasoning:
            continue
        assumptions.append(Assumption(statement=statement, reasoning=reasoning))
    return dedupe_assumptions(assumptions)



def normalize_string_list(payload: object) -> list[str]:
    if not isinstance(payload, list):
        return []
    return [str(item).strip() for item in payload if str(item).strip()]


def normalize_storyline(payload: object) -> list[dict[str, str]]:
    if not isinstance(payload, list):
        return []
    output: list[dict[str, str]] = []
    for item in payload:
        if not isinstance(item, dict):
            continue
        title = str(item.get("title") or "").strip()
        purpose = str(item.get("purpose") or "").strip()
        priority = str(item.get("priority") or "supporting").strip().lower() or "supporting"
        if not title or not purpose:
            continue
        output.append({"title": title, "purpose": purpose, "priority": priority})
    return output


def normalize_visual_strategy(payload: object) -> dict[str, list[dict[str, str]] | list[str]]:
    if not isinstance(payload, dict):
        return {"slide_visuals": [], "supplemental_diagrams": [], "visual_themes": []}
    slide_visuals: list[dict[str, str]] = []
    supplemental_diagrams: list[dict[str, str]] = []
    for item in payload.get("slide_visuals", []):
        if not isinstance(item, dict):
            continue
        title = str(item.get("title") or "").strip()
        visual = str(item.get("visual") or "").strip()
        rationale = str(item.get("rationale") or "").strip()
        if not title:
            continue
        slide_visuals.append({"title": title, "visual": visual, "rationale": rationale})
    for item in payload.get("supplemental_diagrams", []):
        if not isinstance(item, dict):
            continue
        title = str(item.get("title") or "").strip()
        visual = str(item.get("visual") or "").strip()
        purpose = str(item.get("purpose") or "").strip()
        filename_hint = str(item.get("filename_hint") or "").strip()
        if not title or not visual:
            continue
        supplemental_diagrams.append({"title": title, "visual": visual, "purpose": purpose, "filename_hint": filename_hint})
    return {
        "slide_visuals": slide_visuals,
        "supplemental_diagrams": supplemental_diagrams,
        "visual_themes": normalize_string_list(payload.get("visual_themes")),
    }


def normalize_diagram_specs(payload: object) -> list[dict[str, str]]:
    if not isinstance(payload, list):
        return []
    output: list[dict[str, str]] = []
    for item in payload:
        if not isinstance(item, dict):
            continue
        filename = str(item.get("filename") or "").strip()
        title = str(item.get("title") or "").strip()
        visual = str(item.get("visual") or "").strip()
        content = str(item.get("content") or "").strip()
        if not filename or not title or not content:
            continue
        output.append({"filename": filename, "title": title, "visual": visual, "content": content})
    return output


def normalize_ai_slides(payload: object, assumptions: list[Assumption]) -> list[Slide]:
    if not isinstance(payload, list):
        return []
    slides: list[Slide] = []
    for index, item in enumerate(payload, start=1):
        if not isinstance(item, dict):
            continue
        title = str(item.get("title") or "").strip()
        message = str(item.get("message") or "").strip()
        bullets = [str(bullet).strip() for bullet in item.get("bullets", []) if str(bullet).strip()] if isinstance(item.get("bullets"), list) else []
        visual_raw = item.get("visual")
        visual = str(visual_raw).strip() if isinstance(visual_raw, str) and str(visual_raw).strip() else None
        if not title or not message:
            continue
        slides.append(Slide(number=index, title=title, message=message, bullets=bullets, visual=visual))
    return ensure_assumptions_slide(slides, assumptions)


def apply_diagram_architect_output(slides: list[Slide], output: dict[str, object]) -> list[Slide]:
    payload = output.get("slides")
    if not isinstance(payload, list):
        return slides
    by_title = {slide.title.lower(): slide for slide in slides}
    for item in payload:
        if not isinstance(item, dict):
            continue
        title = str(item.get("title") or "").strip().lower()
        if not title or title not in by_title:
            continue
        visual_raw = item.get("visual")
        by_title[title].visual = str(visual_raw).strip() if isinstance(visual_raw, str) and str(visual_raw).strip() else None
    return slides


def render_ai_diagram_specs(payload: object, diagrams_dir: Path) -> None:
    if not isinstance(payload, list):
        return
    diagrams_dir.mkdir(parents=True, exist_ok=True)
    for existing in diagrams_dir.glob("*.md"):
        existing.unlink()
    for existing in diagrams_dir.glob("*.mmd"):
        existing.unlink()
    for item in payload:
        if not isinstance(item, dict):
            continue
        filename = str(item.get("filename") or "").strip()
        content = str(item.get("content") or "").strip()
        if not filename or not content:
            continue
        if not filename.endswith(".md"):
            filename = f"{Path(filename).stem}.md"
        (diagrams_dir / filename).write_text(content + ("\n" if not content.endswith("\n") else ""), encoding="utf-8")


def build_extraction_status_red_flags(documents: list[DocumentRecord]) -> list[RedFlag]:
    flags: list[RedFlag] = []
    placeholders = [document for document in documents if document.status != "extracted"]
    for document in placeholders:
        flags.append(
            RedFlag(
                severity="blocking",
                title="MarkItDown extraction gap",
                detail=f"{Path(document.path).name} could not be extracted. MarkItDown extraction or an approved fallback artifact is required before trusting the proposal outputs.",
            )
        )
    return flags


def normalize_ai_coverage_rows(payload: object) -> list[CoverageRow]:
    if not isinstance(payload, list):
        return []
    rows: list[CoverageRow] = []
    for item in payload:
        if not isinstance(item, dict):
            continue
        req_id = str(item.get("req_id") or "").strip()
        requirement = str(item.get("requirement") or "").strip()
        category = str(item.get("category") or "general").strip().lower() or "general"
        status = str(item.get("status") or "not covered").strip().lower() or "not covered"
        evidence = str(item.get("evidence") or "No mapped slide").strip() or "No mapped slide"
        if not req_id or not requirement:
            continue
        rows.append(CoverageRow(req_id=req_id, requirement=requirement, category=category, status=status, evidence=evidence))
    return rows


def normalize_ai_red_flags(payload: object) -> list[RedFlag]:
    if not isinstance(payload, list):
        return []
    output: list[RedFlag] = []
    for item in payload:
        if not isinstance(item, dict):
            continue
        severity = str(item.get("severity") or "warning").strip().lower() or "warning"
        title = str(item.get("title") or "").strip()
        detail = str(item.get("detail") or "").strip()
        if not title or not detail:
            continue
        output.append(RedFlag(severity=severity, title=title, detail=detail))
    return output


def merge_red_flags(primary: list[RedFlag], secondary: list[RedFlag]) -> list[RedFlag]:
    merged: list[RedFlag] = []
    seen: set[tuple[str, str, str]] = set()
    for flag in [*primary, *secondary]:
        key = (flag.severity, flag.title, flag.detail)
        if key in seen:
            continue
        seen.add(key)
        merged.append(flag)
    return merged


def ensure_assumptions_slide(slides: list[Slide], assumptions: list[Assumption]) -> list[Slide]:
    output = [Slide(number=slide.number, title=slide.title, message=slide.message, bullets=list(slide.bullets), visual=slide.visual) for slide in slides]
    assumptions_title = "assumptions"
    for slide in output:
        if slide.title.strip().lower() == assumptions_title:
            slide.message = slide.message or "State the proposal assumptions that protect scope and delivery confidence."
            slide.bullets = [assumption.statement for assumption in assumptions]
            slide.visual = None
            return renumber_slides(output)
    output.append(
        Slide(
            number=len(output) + 1,
            title="Assumptions",
            message="State the proposal assumptions that protect scope and delivery confidence.",
            bullets=[assumption.statement for assumption in assumptions],
            visual=None,
        )
    )
    return renumber_slides(output)


def architecture_requirement_is_strong(requirement: Requirement) -> bool:
    if requirement.category != "architecture":
        return False
    lowered = requirement.text.lower()
    strong_signals = (
        "architecture",
        "target-state",
        "target state",
        "solution shape",
        "system landscape",
        "landscape",
        "reference architecture",
    )
    return any(signal in lowered for signal in strong_signals)


def is_architecture_slide(slide: Slide) -> bool:
    haystack = f"{slide.title} {slide.message} {slide.visual or ''}".lower()
    return "architecture" in haystack or "landscape" in haystack


def apply_ambiguity_slide_guardrails(
    slides: list[Slide],
    requirements: list[Requirement],
    ambiguities: list[str],
) -> list[Slide]:
    if not ambiguities:
        return renumber_slides(slides)
    if any(architecture_requirement_is_strong(requirement) for requirement in requirements):
        return renumber_slides(slides)
    filtered = [slide for slide in slides if not is_architecture_slide(slide)]
    return renumber_slides(filtered)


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
    flattened = []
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
                requirement_key = ("explicit", category, normalized)
                if requirement_key not in seen:
                    seen.add(requirement_key)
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
                requirement_key = ("implied", category, normalized)
                if requirement_key in seen:
                    continue
                seen.add(requirement_key)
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


def dedupe_assumptions(assumptions: list[Assumption]) -> list[Assumption]:
    seen: set[str] = set()
    output: list[Assumption] = []
    for assumption in assumptions:
        normalized = normalize_sentence(assumption.statement)
        if normalized in seen:
            continue
        seen.add(normalized)
        output.append(assumption)
    return output


def slide_supports_category(slide: Slide, category: str) -> bool:
    if slide.title in {"Executive Summary", "Understanding of Client Requirements", "Assumptions"}:
        return False
    haystack = f"{slide.title} {slide.message} {' '.join(slide.bullets)} {slide.visual or ''}".lower()
    for definition in CATEGORY_DEFINITIONS:
        if definition["name"] == category:
            return any(token in haystack for token in definition["coverage_tokens"])
    return category == "general" and "requirement" in haystack


def build_coverage_matrix(requirements: list[Requirement], slides: list[Slide]) -> list[CoverageRow]:
    rows: list[CoverageRow] = []
    summary_slides = {"Executive Summary", "Understanding of Client Requirements"}
    for requirement in requirements:
        matched_slides = [
            slide.number
            for slide in slides
            if slide.title not in summary_slides and slide.title != "Assumptions" and any(requirement.text == bullet for bullet in slide.bullets)
        ]
        if matched_slides:
            status = "covered"
            evidence = ", ".join(f"Slide {number}" for number in matched_slides)
        else:
            thematic_slides = [slide.number for slide in slides if slide_supports_category(slide, requirement.category)]
            if thematic_slides:
                status = "partially covered"
                evidence = ", ".join(f"Slide {number}" for number in thematic_slides)
            else:
                status = "not covered"
                evidence = "No mapped slide"
        rows.append(
            CoverageRow(
                req_id=requirement.req_id,
                requirement=requirement.text,
                category=requirement.category,
                status=status,
                evidence=evidence,
            )
        )
    return rows


def build_specialist_pass_sequence() -> list[SpecialistPass]:
    return [
        SpecialistPass(1, "Requirements Analyst", "Validate extracted asks, themes, and ambiguities.", ["working/extracted/documents.json", "working/extracted/*.md", "working/extracted/*.json", "outputs/requirements.md"], "Requirement coverage and extraction quality"),
        SpecialistPass(2, "Implied Requirements Analyst", "Surface hidden asks, implied requirements, and response implications.", ["working/extracted/*.md", "working/extracted/*.json", "outputs/requirements.md", "outputs/traceability.json"], "Hidden requirements and proposal implications"),
        SpecialistPass(3, "Assumptions Guardian", "Tighten proposal assumptions and remove non-protective items.", ["working/extracted/*.md", "working/extracted/*.json", "outputs/requirements.md", "outputs/assumptions.md"], "Protective assumptions with clear reasoning"),
        SpecialistPass(4, "Storyboard Architect", "Shape the response narrative before detailed slide drafting.", ["outputs/requirements.md", "outputs/assumptions.md", "outputs/traceability.json", "outputs/review/agentic-run.json"], "Persuasive deck arc and must-have slides"),
        SpecialistPass(5, "Slide Strategist", "Shape the deck into presentation-quality slide content.", ["outputs/requirements.md", "outputs/assumptions.md", "outputs/slide-pack.md", "outputs/coverage-matrix.md"], "Sharper titles, messages, and bullets"),
        SpecialistPass(6, "Visual Strategist", "Select the right mix of visuals and supporting diagrams.", ["outputs/slide-pack.md", "outputs/traceability.json", "outputs/review/agentic-run.json"], "Purposeful visual variety across the response"),
        SpecialistPass(7, "Diagram Architect", "Generate and refine the diagram set in markdown form.", ["working/extracted/*.md", "working/extracted/*.json", "outputs/visual-plan.md", "outputs/diagrams/*.md"], "Only justified visuals with the right type"),
        SpecialistPass(8, "Coverage Mapper", "Verify every requirement has an answer path.", ["outputs/requirements.md", "outputs/slide-pack.md", "outputs/coverage-matrix.md"], "Requirement-to-slide coverage mapping"),
        SpecialistPass(9, "Response Red Team", "Challenge unsupported claims, weak slides, and missing evidence.", ["working/extracted/documents.json", "working/extracted/*.md", "working/extracted/*.json", "outputs/slide-pack.md", "outputs/review/red-flags.md"], "Prioritized issues and risks"),
        SpecialistPass(10, "Red-Flag Auditor", "Summarize blockers and non-blocking risks before human review.", ["outputs/coverage-matrix.md", "outputs/review/red-flags.md", "outputs/traceability.json"], "Clear blockers and warnings for the pursuit team"),
    ]


def build_red_flags(
    documents: list[DocumentRecord],
    requirements: list[Requirement],
    assumptions: list[Assumption],
    coverage_rows: list[CoverageRow],
    ambiguities: list[str],
) -> list[RedFlag]:
    flags: list[RedFlag] = []

    placeholders = [document for document in documents if document.status != "extracted"]
    for document in placeholders:
        flags.append(
            RedFlag(
                severity="blocking",
                title="MarkItDown extraction gap",
                detail=f"{Path(document.path).name} could not be extracted. MarkItDown extraction or an approved fallback artifact is required before trusting the proposal outputs.",
            )
        )

    uncovered = [row for row in coverage_rows if row.status == "not covered"]
    for row in uncovered:
        flags.append(
            RedFlag(
                severity="blocking",
                title="Requirement not covered",
                detail=f"{row.req_id} is not mapped to any proposal slide. Requirement: {row.requirement}",
            )
        )

    partial = [row for row in coverage_rows if row.status == "partially covered"]
    for row in partial:
        flags.append(
            RedFlag(
                severity="warning",
                title="Requirement only partially covered",
                detail=f"{row.req_id} is only mapped thematically to {row.evidence}. Requirement: {row.requirement}",
            )
        )

    if requirements and not assumptions:
        flags.append(
            RedFlag(
                severity="warning",
                title="No proposal assumptions generated",
                detail="The proposal has requirements but no assumptions, which weakens protection against unclear scope and dependencies.",
            )
        )

    for ambiguity in ambiguities:
        flags.append(
            RedFlag(
                severity="warning",
                title="Requirement ambiguity needs clarification",
                detail=ambiguity,
            )
        )

    return flags


def render_requirements(requirements: Iterable[Requirement]) -> str:
    lines = ["Requirements\n"]
    requirements = list(requirements)
    if not requirements:
        lines.append("No explicit requirement sentences were extracted.\n")
        return "\n".join(lines)

    explicit = [requirement for requirement in requirements if requirement.kind == "explicit"]
    implied = [requirement for requirement in requirements if requirement.kind == "implied"]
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


def render_assumptions(assumptions: Iterable[Assumption]) -> str:
    lines = ["Assumptions\n"]
    for index, assumption in enumerate(assumptions, start=1):
        lines.append(f"{index}. Assumption: {assumption.statement}")
        lines.append(f"   Reasoning: {assumption.reasoning}")
        lines.append("")
    return "\n".join(lines).strip() + "\n"


def render_slides(slides: Iterable[Slide]) -> str:
    lines = ["Slide Pack\n"]
    for slide in slides:
        visual = slide.visual.title() if slide.visual else "None"
        lines.append(f"Slide {slide.number}: {slide.title}")
        lines.append(f"Message: {slide.message}")
        lines.append(f"Visual: {visual}")
        for bullet in slide.bullets:
            lines.append(f"- {bullet}")
        lines.append("")
    return "\n".join(lines).strip() + "\n"


def render_visual_plan(
    slides: Iterable[Slide],
    *,
    visual_strategy: object | None = None,
    diagram_specs: object | None = None,
) -> str:
    lines = ["Visual Plan\n"]
    slide_visuals = []
    supplemental_diagrams = []
    visual_themes: list[str] = []
    if isinstance(visual_strategy, dict):
        raw_slide_visuals = visual_strategy.get("slide_visuals", [])
        raw_supplemental = visual_strategy.get("supplemental_diagrams", [])
        visual_themes = normalize_string_list(visual_strategy.get("visual_themes"))
        if isinstance(raw_slide_visuals, list):
            slide_visuals = [item for item in raw_slide_visuals if isinstance(item, dict)]
        if isinstance(raw_supplemental, list):
            supplemental_diagrams = [item for item in raw_supplemental if isinstance(item, dict)]

    if visual_themes:
        lines.append("Visual themes:")
        for theme in visual_themes:
            lines.append(f"- {theme}")
        lines.append("")

    if slide_visuals:
        lines.append("Primary slide visuals:")
        for item in slide_visuals:
            title = str(item.get("title") or "").strip()
            visual = str(item.get("visual") or "None").strip() or "None"
            rationale = str(item.get("rationale") or "").strip()
            lines.append(f"- {title} -> {visual}")
            if rationale:
                lines.append(f"  Why: {rationale}")
        lines.append("")
    else:
        visuals = [slide for slide in slides if slide.visual]
        if visuals:
            lines.append("Primary slide visuals:")
            for slide in visuals:
                lines.append(f"- Slide {slide.number}: {slide.title} -> {slide.visual}")
            lines.append("")

    if supplemental_diagrams:
        lines.append("Supplemental diagrams:")
        for item in supplemental_diagrams:
            title = str(item.get("title") or "").strip()
            visual = str(item.get("visual") or "").strip()
            purpose = str(item.get("purpose") or "").strip()
            lines.append(f"- {title} -> {visual}")
            if purpose:
                lines.append(f"  Purpose: {purpose}")
        lines.append("")

    normalized_specs = normalize_diagram_specs(diagram_specs)
    if normalized_specs:
        lines.append("Generated diagram artifacts:")
        for item in normalized_specs:
            lines.append(f"- {item['filename']} ({item['visual'] or 'diagram'})")
        lines.append("")

    if len(lines) == 1:
        lines.append("No visuals recommended for this slide pack.\n")
        return "\n".join(lines)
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
        lines.append(f"Step {item.step}: {item.agent}")
        lines.append(f"Purpose: {item.purpose}")
        lines.append(f"Artifacts reviewed: {', '.join(item.artifacts_reviewed)}")
        lines.append(f"Output focus: {item.output_focus}")
        lines.append("")
    return "\n".join(lines).strip() + "\n"


def render_red_flags(flags: Iterable[RedFlag]) -> str:
    flags = list(flags)
    lines = ["Red-Flag Report\n"]
    if not flags:
        lines.append("No blocking red flags were detected in this run.\n")
        return "\n".join(lines)
    blocking = [flag for flag in flags if flag.severity == "blocking"]
    warnings = [flag for flag in flags if flag.severity != "blocking"]
    if blocking:
        lines.append("Blocking red flags:")
        for flag in blocking:
            lines.append(f"- {flag.title}: {flag.detail}")
        lines.append("")
    else:
        lines.append("No blocking red flags were detected in this run.")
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


def renumber_slides(slides: list[Slide]) -> list[Slide]:
    for index, slide in enumerate(slides, start=1):
        slide.number = index
    return slides
