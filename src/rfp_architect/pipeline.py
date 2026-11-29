from __future__ import annotations

import csv
import json
import re
from dataclasses import asdict, dataclass
from html import unescape
from pathlib import Path
from typing import Iterable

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
}
OPTIONAL_DOCLING_SUFFIXES = {
    ".pdf",
    ".docx",
    ".doc",
    ".pptx",
    ".ppt",
    ".odt",
    ".odp",
    ".xlsx",
    ".xls",
    ".ods",
    ".png",
    ".jpg",
    ".jpeg",
    ".tiff",
    ".bmp",
    ".webp",
    ".epub",
    ".eml",
    ".msg",
    ".vtt",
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
        "keywords": ("security", "access control", "audit", "identity", "compliance", "role-based"),
        "coverage_tokens": ("security", "control"),
    },
    {
        "name": "migration",
        "keywords": ("migration", "cutover", "legacy", "current-state", "current state", "data migration"),
        "coverage_tokens": ("migration", "cutover", "transition"),
    },
    {
        "name": "architecture",
        "keywords": ("architecture", "target-state", "target state", "landscape", "platform"),
        "coverage_tokens": ("architecture", "landscape"),
    },
    {
        "name": "governance",
        "keywords": ("governance", "team", "collaboration", "operating model"),
        "coverage_tokens": ("governance", "operating model", "team"),
    },
]

SLIDE_REGISTRY = {
    "architecture": {
        "title": "Proposed Solution Architecture",
        "message": "Present the recommended target-state solution shape.",
        "visual": "architecture diagram",
        "fallback": "Describe the target-state architecture and key building blocks.",
    },
    "integration": {
        "title": "Integration Approach",
        "message": "Explain how core systems and interfaces fit together.",
        "visual": "integration diagram",
        "fallback": "Describe how systems exchange data and where dependencies sit.",
    },
    "dependency": {
        "title": "Dependencies and Sequencing",
        "message": "Highlight the dependencies that shape delivery and sequencing decisions.",
        "visual": "dependency map",
        "fallback": "Describe the key dependencies and sequencing constraints.",
    },
    "security": {
        "title": "Security and Controls",
        "message": "Show how the proposal addresses access, auditability, and control needs.",
        "visual": "heat map",
        "fallback": "Describe the main security controls and governance checkpoints.",
    },
    "delivery": {
        "title": "Delivery Roadmap",
        "message": "Show the phased implementation approach and main dependencies.",
        "visual": "roadmap",
        "fallback": "Describe phases, milestones, and dependencies.",
    },
}

VISUAL_TEMPLATES = {
    "architecture diagram": (
        "target-architecture.mmd",
        """flowchart LR
    Client[Client Users] --> Portal[Presentation / Proposal Solution]
    Portal --> Integration[Integration Services]
    Integration --> Core[Core Business Services]
    Core --> Data[(Data Stores)]
    Security[Security Controls] -.-> Portal
    Security -.-> Integration
    Security -.-> Core
""",
    ),
    "integration diagram": (
        "integration-view.mmd",
        """flowchart LR
    ERP[ERP] --> Hub[Integration Layer]
    CRM[CRM] --> Hub
    Hub --> Platform[Proposed Platform]
    Platform --> Reporting[Reporting / Outputs]
""",
    ),
    "dependency map": (
        "dependency-map.mmd",
        """flowchart TD
    Scope[Scope confirmation] --> Design[Target-state design]
    Design --> Integration[Interface alignment]
    Integration --> Build[Build and configuration]
    Build --> Testing[Validation and testing]
    Testing --> Cutover[Cutover readiness]
""",
    ),
    "roadmap": (
        "delivery-roadmap.mmd",
        """gantt
    title Delivery Roadmap
    dateFormat  YYYY-MM-DD
    section Discovery
    Confirm scope and assumptions :done, a1, 2027-01-01, 14d
    section Design
    Target-state architecture and integrations :a2, after a1, 21d
    section Delivery
    Build, validate, and transition :a3, after a2, 30d
""",
    ),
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


class DoclingExtractor:
    def __init__(self) -> None:
        self._converter = None
        try:
            from docling.document_converter import DocumentConverter  # type: ignore
        except Exception:
            DocumentConverter = None  # type: ignore

        if DocumentConverter is not None:
            try:
                self._converter = DocumentConverter()
            except Exception:
                self._converter = None

    @property
    def available(self) -> bool:
        return self._converter is not None

    def extract(self, path: Path) -> dict[str, object] | None:
        if not self._converter:
            return None
        try:
            result = self._converter.convert(str(path))
            document = getattr(result, "document", None)
            if document is None:
                return None
            markdown = document.export_to_markdown() if hasattr(document, "export_to_markdown") else str(document)
            document_json = document.export_to_dict() if hasattr(document, "export_to_dict") else None
            return {
                "markdown": markdown,
                "document_json": document_json,
            }
        except Exception:
            return None


def analyze_workspace(workspace: Path, title: str | None = None) -> AnalysisResult:
    workspace = init_workspace(Path(workspace))
    extracted_dir = workspace / "working" / "extracted"
    outputs_dir = workspace / "outputs"
    diagrams_dir = outputs_dir / "diagrams"
    diagrams_dir.mkdir(parents=True, exist_ok=True)

    documents = load_documents(workspace / "inputs" / "raw")
    write_extracted_artifacts(documents, extracted_dir)
    requirements = extract_requirements(documents)
    assumptions = build_assumptions(documents, requirements)
    slides = build_slides(title or workspace.name, requirements, assumptions)
    coverage_rows = build_coverage_matrix(requirements, slides)
    specialist_passes = build_specialist_pass_sequence()
    red_flags = build_red_flags(documents, requirements, assumptions, coverage_rows)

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

    extracted_path.write_text(
        json.dumps([document.public_dict() for document in documents], indent=2),
        encoding="utf-8",
    )
    requirements_path.write_text(render_requirements(requirements), encoding="utf-8")
    assumptions_path.write_text(render_assumptions(assumptions), encoding="utf-8")
    slide_pack_path.write_text(render_slides(slides), encoding="utf-8")
    visual_plan_path.write_text(render_visual_plan(slides), encoding="utf-8")
    coverage_matrix_path.write_text(render_coverage_matrix(coverage_rows), encoding="utf-8")
    specialist_sequence_path.write_text(render_specialist_pass_sequence(specialist_passes), encoding="utf-8")
    red_flags_path.write_text(render_red_flags(red_flags), encoding="utf-8")
    traceability_path.write_text(
        json.dumps([asdict(requirement) for requirement in requirements], indent=2),
        encoding="utf-8",
    )

    render_diagram_specs(slides, diagrams_dir)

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
    )


def load_documents(raw_dir: Path) -> list[DocumentRecord]:
    extractor = DoclingExtractor()
    documents: list[DocumentRecord] = []

    for path in sorted(raw_dir.rglob("*")):
        if not path.is_file():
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

        if suffix in OPTIONAL_DOCLING_SUFFIXES and extractor.available:
            payload = extractor.extract(path)
            if payload:
                documents.append(
                    DocumentRecord(
                        path=str(path),
                        suffix=suffix,
                        status="extracted",
                        content=str(payload.get("markdown", "")).strip(),
                        extraction_method="docling",
                        structured_content=payload.get("document_json") if isinstance(payload.get("document_json"), dict) else None,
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
                    "Docling is required for this toolkit. If one file still fails on a prepared workstation, add a sidecar text file such as <file>.txt or <file>.md for that document."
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
    return candidate.suffix.lower() in OPTIONAL_DOCLING_SUFFIXES and candidate.exists()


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
    seen: set[str] = set()
    counter = 1
    for document in documents:
        if document.status != "extracted":
            continue
        for sentence in split_sentences(document.content):
            normalized = normalize_sentence(sentence)
            if not normalized:
                continue
            if not is_requirement_sentence(normalized):
                continue
            if normalized in seen:
                continue
            seen.add(normalized)
            requirements.append(
                Requirement(
                    req_id=f"REQ-{counter:03d}",
                    category=categorize_sentence(sentence),
                    text=sentence.strip(),
                    source_path=document.path,
                    source_excerpt=sentence.strip(),
                )
            )
            counter += 1
    return requirements


def build_assumptions(documents: list[DocumentRecord], requirements: list[Requirement]) -> list[Assumption]:
    text_blob = "\n".join(document.content.lower() for document in documents if document.status == "extracted")
    categories = {requirement.category for requirement in requirements}
    assumptions: list[Assumption] = []

    if "integration" in categories or any(token in text_blob for token in ("api", "integration", "interface", "erp", "crm")):
        assumptions.append(
            Assumption(
                statement="Required third-party systems, APIs, and interfaces are available, documented, and accessible for integration.",
                reasoning="The response can only commit to the described integration approach if the referenced platforms expose the necessary interfaces and access methods.",
            )
        )

    if "security" in categories or any(token in text_blob for token in ("security", "audit", "access control", "identity")):
        assumptions.append(
            Assumption(
                statement="Client security, identity, and access requirements will be confirmed in enough detail to validate the final control design.",
                reasoning="The proposal can describe a security approach now, but detailed implementation depends on confirmed policies, access patterns, and approval processes.",
            )
        )

    if "migration" in categories or any(token in text_blob for token in ("migration", "current state", "current-state", "legacy", "cutover")):
        assumptions.append(
            Assumption(
                statement="The client will provide current-state documentation, data extracts, and access to knowledgeable SMEs needed to validate migration scope and transition planning.",
                reasoning="Migration design depends on understanding the current-state estate, data condition, and operational dependencies before delivery commitments can be finalized.",
            )
        )

    if "delivery" in categories or "dependency" in categories or any(token in text_blob for token in ("roadmap", "phase", "timeline", "delivery", "dependency")):
        assumptions.append(
            Assumption(
                statement="Client stakeholders will provide timely access to SMEs, decisions, and supporting information needed to shape the phased delivery plan.",
                reasoning="A realistic delivery roadmap depends on validating scope, dependencies, and sequencing with the people who own the current estate and target priorities.",
            )
        )

    if not any(token in text_blob for token in ("aws", "azure", "gcp", "cloud", "on-prem", "on premises", "hosting", "deployment model")):
        assumptions.append(
            Assumption(
                statement="The final hosting and deployment model will be confirmed during discovery and aligned to client standards.",
                reasoning="The documents analyzed in this run do not define enough hosting detail to lock the solution to one runtime pattern without introducing avoidable delivery risk.",
            )
        )

    if not assumptions:
        assumptions.append(
            Assumption(
                statement="The provided RFP documentation reflects the current scope and priorities for the proposal response.",
                reasoning="A response can only be shaped against the information supplied in the RFP pack, so any later material changes would need to be reflected in the proposal.",
            )
        )

    return dedupe_assumptions(assumptions)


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


def build_slides(title: str, requirements: list[Requirement], assumptions: list[Assumption]) -> list[Slide]:
    categories = {requirement.category for requirement in requirements}
    slides: list[Slide] = [
        Slide(
            number=1,
            title="Executive Summary",
            message=f"Response framing for {title}.",
            bullets=top_requirement_bullets(requirements, fallback="Summarize the client goals, our response posture, and proposal value."),
            visual=None,
        ),
        Slide(
            number=2,
            title="Understanding of Client Requirements",
            message="Show the major requirement themes identified from the RFP pack.",
            bullets=grouped_requirement_bullets(requirements),
            visual="heat map" if len(categories) >= 3 else None,
        ),
    ]

    for category in ("architecture", "integration", "dependency", "security", "delivery"):
        if category not in categories:
            continue
        config = SLIDE_REGISTRY[category]
        slides.append(
            Slide(
                number=len(slides) + 1,
                title=config["title"],
                message=config["message"],
                bullets=category_bullets(requirements, category, fallback=config["fallback"]),
                visual=config["visual"],
            )
        )

    slides.append(
        Slide(
            number=len(slides) + 1,
            title="Assumptions",
            message="State the proposal assumptions that protect scope and delivery confidence.",
            bullets=[assumption.statement for assumption in assumptions],
            visual=None,
        )
    )

    return renumber_slides(slides)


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
            thematic_slides = [slide.number for slide in slides if slide.title != "Assumptions" and slide_matches_category(slide, requirement.category)]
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
        SpecialistPass(2, "Assumptions Guardian", "Tighten proposal assumptions and remove non-protective items.", ["working/extracted/*.md", "working/extracted/*.json", "outputs/requirements.md", "outputs/assumptions.md"], "Protective assumptions with clear reasoning"),
        SpecialistPass(3, "Slide Strategist", "Shape the deck into presentation-quality slide content.", ["outputs/requirements.md", "outputs/assumptions.md", "outputs/slide-pack.md", "outputs/coverage-matrix.md"], "Sharper titles, messages, and bullets"),
        SpecialistPass(4, "Diagram Architect", "Validate visual choices and diagram alignment.", ["working/extracted/*.md", "working/extracted/*.json", "outputs/visual-plan.md", "outputs/diagrams/*.mmd"], "Only justified visuals with the right type"),
        SpecialistPass(5, "Coverage Mapper", "Verify every requirement has an answer path.", ["outputs/requirements.md", "outputs/slide-pack.md", "outputs/coverage-matrix.md"], "Requirement-to-slide coverage mapping"),
        SpecialistPass(6, "Response Red Team", "Challenge unsupported claims, weak slides, and missing evidence.", ["working/extracted/documents.json", "working/extracted/*.md", "working/extracted/*.json", "outputs/slide-pack.md", "outputs/review/red-flags.md"], "Prioritized issues and risks"),
        SpecialistPass(7, "Red-Flag Auditor", "Summarize blockers and non-blocking risks before human review.", ["outputs/coverage-matrix.md", "outputs/review/red-flags.md", "outputs/traceability.json"], "Clear blockers and warnings for the pursuit team"),
    ]


def build_red_flags(
    documents: list[DocumentRecord],
    requirements: list[Requirement],
    assumptions: list[Assumption],
    coverage_rows: list[CoverageRow],
) -> list[RedFlag]:
    flags: list[RedFlag] = []

    placeholders = [document for document in documents if document.status != "extracted"]
    for document in placeholders:
        flags.append(
            RedFlag(
                severity="blocking",
                title="Docling extraction gap",
                detail=f"{Path(document.path).name} could not be extracted. Docling extraction or an approved fallback artifact is required before trusting the proposal outputs.",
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

    return flags


def render_diagram_specs(slides: Iterable[Slide], diagrams_dir: Path) -> None:
    for slide in slides:
        template = VISUAL_TEMPLATES.get(slide.visual or "")
        if not template:
            continue
        filename, content = template
        (diagrams_dir / filename).write_text(content, encoding="utf-8")


def render_requirements(requirements: Iterable[Requirement]) -> str:
    lines = ["Requirements\n"]
    for requirement in requirements:
        lines.append(f"{requirement.req_id} | {requirement.category} | {requirement.text}")
        lines.append(f"  Source: {requirement.source_path}")
        lines.append("")
    if len(lines) == 1:
        lines.append("No explicit requirement sentences were extracted.\n")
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


def render_visual_plan(slides: Iterable[Slide]) -> str:
    lines = ["Visual Plan\n"]
    visuals = [slide for slide in slides if slide.visual]
    if not visuals:
        lines.append("No visuals recommended for this slide pack.\n")
        return "\n".join(lines)
    for slide in visuals:
        lines.append(f"Slide {slide.number}: {slide.title} -> {slide.visual}")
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
    if any(token in lowered for token in ("dependency map", "sequencing", "workstream")):
        return "dependency"
    if any(token in lowered for token in ("roadmap", "phase", "delivery milestone", "timeline", "milestone")):
        return "delivery"
    for definition in CATEGORY_DEFINITIONS:
        if any(token in lowered for token in definition["keywords"]):
            return definition["name"]
    return "general"


def top_requirement_bullets(requirements: list[Requirement], fallback: str) -> list[str]:
    if not requirements:
        return [fallback]
    return [requirement.text for requirement in requirements[:3]]


def grouped_requirement_bullets(requirements: list[Requirement]) -> list[str]:
    if not requirements:
        return ["Review the provided client material and summarize the main requirement themes."]
    grouped: dict[str, int] = {}
    for requirement in requirements:
        grouped[requirement.category] = grouped.get(requirement.category, 0) + 1
    return [f"{category.title()}: {count} requirement(s) detected" for category, count in sorted(grouped.items())]


def slide_matches_category(slide: Slide, category: str) -> bool:
    if slide.title == "Executive Summary":
        return False
    haystack = f"{slide.title} {slide.visual or ''}".lower()
    for definition in CATEGORY_DEFINITIONS:
        if definition["name"] == category:
            return any(token in haystack for token in definition["coverage_tokens"])
    return category == "general" and "requirement" in haystack


def category_bullets(requirements: list[Requirement], category: str, fallback: str) -> list[str]:
    matches = [requirement.text for requirement in requirements if requirement.category == category]
    return matches or [fallback]


def renumber_slides(slides: list[Slide]) -> list[Slide]:
    for index, slide in enumerate(slides, start=1):
        slide.number = index
    return slides
