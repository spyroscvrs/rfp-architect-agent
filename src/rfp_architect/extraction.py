from __future__ import annotations

import csv
import json
import re
from html import unescape
from pathlib import Path
from typing import Iterable

from .models import (
    CATEGORY_DEFINITIONS,
    DocumentRecord,
    MARKITDOWN_SUFFIXES,
    NON_REQUIREMENT_HINTS,
    PRIORITY_SIGNAL_PATTERNS,
    REQUIREMENT_PATTERNS,
    Requirement,
    TEXT_SUFFIXES,
)

LIST_PREFIX_PATTERN = re.compile(r"^(?:[-*+]\s+|\d+[.)]\s+|[a-zA-Z][.)]\s+)")
TABLE_SEPARATOR_PATTERN = re.compile(r"^[\s|:-]+$")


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
            return {"markdown": markdown, "document_json": document_json}
        except Exception:
            return None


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
    raw = read_text_with_fallbacks(path)
    if suffix == ".csv":
        return csv_to_markdown(raw)
    if suffix in {".html", ".htm"}:
        return html_to_text(raw)
    if suffix == ".json":
        return json_to_text(raw)
    return raw


def read_text_with_fallbacks(path: Path) -> str:
    last_error: UnicodeDecodeError | None = None
    for encoding in ("utf-8", "cp1252", "latin-1"):
        try:
            return path.read_text(encoding=encoding)
        except UnicodeDecodeError as exc:
            last_error = exc
    if last_error is not None:
        raise last_error
    return path.read_text(encoding="utf-8", errors="ignore")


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
    flattened: list[str] = []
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
                key = ("explicit", category, normalized)
                if key not in seen:
                    seen.add(key)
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
                key = ("implied", category, normalized)
                if key in seen:
                    continue
                seen.add(key)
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


def split_sentences(text: str) -> list[str]:
    segments: list[str] = []
    paragraph_lines: list[str] = []

    def flush_paragraph() -> None:
        if not paragraph_lines:
            return
        paragraph = " ".join(line.strip() for line in paragraph_lines if line.strip())
        paragraph_lines.clear()
        for chunk in split_prose(paragraph):
            if chunk:
                segments.append(chunk)

    for raw_line in text.splitlines():
        line = raw_line.strip()
        if not line:
            flush_paragraph()
            continue

        table_cells = markdown_table_cells(line)
        if table_cells is not None:
            flush_paragraph()
            segments.extend(table_cells)
            continue

        cleaned_list_item = strip_list_prefix(line)
        if cleaned_list_item != line:
            flush_paragraph()
            segments.append(cleaned_list_item)
            continue

        if is_heading_line(line):
            flush_paragraph()
            continue

        paragraph_lines.append(line)

    flush_paragraph()
    return [segment for segment in (clean_requirement_text(item) for item in segments) if segment]


def split_prose(text: str) -> list[str]:
    cleaned = re.sub(r"\s+", " ", text).strip()
    if not cleaned:
        return []
    return [chunk.strip() for chunk in re.split(r"(?<=[.!?;])\s+", cleaned) if chunk.strip()]


def markdown_table_cells(line: str) -> list[str] | None:
    if not line.startswith("|") or line.count("|") < 2:
        return None
    if TABLE_SEPARATOR_PATTERN.fullmatch(line):
        return []
    cells = [clean_requirement_text(cell) for cell in line.strip("|").split("|")]
    filtered = [cell for cell in cells if cell and cell.lower() not in {"area", "requirement"}]
    return filtered


def strip_list_prefix(text: str) -> str:
    return LIST_PREFIX_PATTERN.sub("", text).strip()


def clean_requirement_text(text: str) -> str:
    cleaned = strip_list_prefix(text.strip())
    cleaned = re.sub(r"\s+", " ", cleaned).strip("| -:\t")
    return cleaned


def is_heading_line(text: str) -> bool:
    if text.startswith("#"):
        return True
    return (
        len(text.split()) <= 6
        and not is_requirement_sentence(normalize_sentence(text))
        and not text.endswith((".", "!", "?", ";"))
    )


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
