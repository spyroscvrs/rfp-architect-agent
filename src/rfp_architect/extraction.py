from __future__ import annotations

import csv
import json
import multiprocessing
import re
import signal
import threading
import warnings
import zipfile
from contextlib import contextmanager
from html import unescape
from pathlib import Path
from typing import Callable, Iterable, Iterator, TypeVar, cast

from .models import (
    DocumentRecord,
    MARKITDOWN_SUFFIXES,
    TEXT_SUFFIXES,
)

LIST_PREFIX_PATTERN = re.compile(r"^(?:[-*+]\s+|\d+[.)]\s+|[a-zA-Z][.)]\s+)")
TABLE_SEPARATOR_PATTERN = re.compile(r"^[\s|:-]+$")
LABELLED_LINE_PATTERN = re.compile(r"^[^:]{1,80}:\s*\S")
MAX_INPUT_BYTES = 32 * 1024 * 1024
MAX_DOCUMENT_COUNT = 1000
MAX_WORKSPACE_INPUT_BYTES = 256 * 1024 * 1024
MAX_ARCHIVE_MEMBERS = 1000
MAX_ARCHIVE_EXPANDED_BYTES = 64 * 1024 * 1024
MAX_ARCHIVE_EXPANSION_RATIO = 100
CONVERSION_TIMEOUT_SECONDS = 60.0
MAX_EXTRACTED_CHARS = 32 * 1024 * 1024
RAPIDOCR_IMAGE_SUFFIXES = {".png", ".jpg", ".jpeg"}
T = TypeVar("T")


def _subprocess_call(
    function: Callable[..., object],
    args: tuple[object, ...],
    result_connection: object,
) -> None:
    try:
        result_connection.send(("ok", function(*args)))  # type: ignore[attr-defined]
    except BaseException as exc:
        result_connection.send(  # type: ignore[attr-defined]
            ("error", f"{type(exc).__name__}: {exc}")
        )
    finally:
        result_connection.close()  # type: ignore[attr-defined]


def run_in_subprocess_with_timeout(
    function: Callable[..., T],
    args: tuple[object, ...],
    timeout_seconds: float,
) -> T:
    """Run a picklable operation with a portable hard timeout."""
    if timeout_seconds <= 0:
        return function(*args)
    context = multiprocessing.get_context("spawn")
    result_connection, child_connection = context.Pipe(duplex=False)
    process = context.Process(
        target=_subprocess_call,
        args=(function, args, child_connection),
    )
    process.start()
    child_connection.close()
    if not result_connection.poll(timeout_seconds):
        process.terminate()
        process.join()
        result_connection.close()
        raise TimeoutError("operation exceeded the time limit")
    try:
        status, payload = result_connection.recv()
    except EOFError as exc:
        exit_code = process.exitcode
        process.join()
        result_connection.close()
        raise RuntimeError(f"subprocess exited without a result (exit code {exit_code})") from exc
    process.join()
    result_connection.close()
    if status == "error":
        raise RuntimeError(str(payload))
    return cast(T, payload)


def signal_time_limit_available() -> bool:
    return (
        hasattr(signal, "setitimer")
        and hasattr(signal, "SIGALRM")
        and threading.current_thread() is threading.main_thread()
    )


def _convert_markitdown_path(path_value: str) -> dict[str, str]:
    with warnings.catch_warnings():
        warnings.filterwarnings(
            "ignore",
            message="Couldn't find ffmpeg or avconv.*",
            category=RuntimeWarning,
        )
        from markitdown import MarkItDown  # type: ignore

    converter = MarkItDown(enable_plugins=False)
    result = converter.convert_local(Path(path_value))
    return {
        "markdown": str(
            getattr(result, "markdown", None)
            or getattr(result, "text_content", None)
            or ""
        ).strip(),
        "title": str(getattr(result, "title", "") or "").strip(),
    }


@contextmanager
def conversion_time_limit(seconds: float) -> Iterator[None]:
    if (
        seconds <= 0
        or not signal_time_limit_available()
    ):
        yield
        return

    def timeout_handler(_signum: int, _frame: object) -> None:
        raise TimeoutError("document conversion exceeded the time limit")

    previous_handler = signal.signal(signal.SIGALRM, timeout_handler)
    signal.setitimer(signal.ITIMER_REAL, seconds)
    try:
        yield
    finally:
        signal.setitimer(signal.ITIMER_REAL, 0)
        signal.signal(signal.SIGALRM, previous_handler)


class MarkItDownExtractor:
    def __init__(self) -> None:
        self._converter = None
        try:
            with warnings.catch_warnings():
                warnings.filterwarnings(
                    "ignore",
                    message="Couldn't find ffmpeg or avconv.*",
                    category=RuntimeWarning,
                )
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
            if signal_time_limit_available():
                with conversion_time_limit(CONVERSION_TIMEOUT_SECONDS):
                    result = self._converter.convert_local(path.resolve())
                markdown = str(
                    getattr(result, "markdown", None)
                    or getattr(result, "text_content", None)
                    or ""
                ).strip()
                title = str(getattr(result, "title", "") or "").strip()
            else:
                portable_result = run_in_subprocess_with_timeout(
                    _convert_markitdown_path,
                    (str(path.resolve()),),
                    CONVERSION_TIMEOUT_SECONDS,
                )
                markdown = portable_result["markdown"]
                title = portable_result["title"]
            if not markdown:
                return None
            if len(markdown) > MAX_EXTRACTED_CHARS:
                return None
            document_json = {
                "backend": "markitdown",
                "conversion_api": "convert_local",
                "plugins_enabled": False,
                "title": title,
                "source_path": str(path),
                "markdown_char_count": len(markdown),
                "text_preview": markdown[:1000],
            }
            return {"markdown": markdown, "document_json": document_json}
        except Exception:
            return None


class RapidOCRExtractor:
    def __init__(self) -> None:
        self._engine_factory = None
        self._engine = None
        self._pymupdf = None
        try:
            from rapidocr import RapidOCR  # type: ignore
        except Exception:
            RapidOCR = None  # type: ignore
        try:
            import pymupdf  # type: ignore
        except Exception:
            pymupdf = None  # type: ignore
        self._engine_factory = RapidOCR
        self._pymupdf = pymupdf

    @property
    def available(self) -> bool:
        return self._engine_factory is not None and self._pymupdf is not None

    def supports(self, path: Path) -> bool:
        suffix = path.suffix.lower()
        return suffix in RAPIDOCR_IMAGE_SUFFIXES or suffix == ".pdf"

    def _engine_instance(self) -> object | None:
        if self._engine is None and self._engine_factory is not None:
            try:
                self._engine = self._engine_factory()
            except Exception:
                self._engine = None
        return self._engine

    def extract(self, path: Path) -> dict[str, object] | None:
        if not self.available or not self.supports(path):
            return None
        engine = self._engine_instance()
        if engine is None:
            return None
        try:
            if path.suffix.lower() == ".pdf":
                return self._extract_pdf(path, engine)
            return self._extract_image(path, engine)
        except Exception:
            return None

    def _extract_image(self, path: Path, engine: object) -> dict[str, object] | None:
        result = engine(path)  # type: ignore[operator]
        lines = rapidocr_text_lines(result)
        if not lines:
            return None
        markdown = "\n".join(lines).strip()
        if not markdown or len(markdown) > MAX_EXTRACTED_CHARS:
            return None
        document_json = {
            "backend": "rapidocr",
            "render_backend": None,
            "source_path": str(path),
            "ocr_line_count": len(lines),
            "text_preview": markdown[:1000],
        }
        return {"markdown": markdown, "document_json": document_json}

    def _extract_pdf(self, path: Path, engine: object) -> dict[str, object] | None:
        if self._pymupdf is None:
            return None
        document = self._pymupdf.open(path)
        page_chunks: list[str] = []
        line_count = 0
        try:
            for page_index, page in enumerate(document, start=1):
                pixmap = page.get_pixmap(alpha=False)
                result = engine(pixmap.tobytes("png"))  # type: ignore[operator]
                lines = rapidocr_text_lines(result)
                if not lines:
                    continue
                line_count += len(lines)
                page_chunks.append(f"# Page {page_index}\n" + "\n".join(lines).strip())
        finally:
            document.close()
        markdown = "\n\n".join(chunk for chunk in page_chunks if chunk).strip()
        if not markdown or len(markdown) > MAX_EXTRACTED_CHARS:
            return None
        document_json = {
            "backend": "rapidocr",
            "render_backend": "pymupdf",
            "source_path": str(path),
            "page_count": len(page_chunks),
            "ocr_line_count": line_count,
            "text_preview": markdown[:1000],
        }
        return {"markdown": markdown, "document_json": document_json}


def rapidocr_text_lines(result: object) -> list[str]:
    txts = getattr(result, "txts", ())
    if not isinstance(txts, (list, tuple)):
        return []
    return [str(item).strip() for item in txts if str(item).strip()]


def path_resolves_within(root: Path, candidate: Path) -> bool:
    try:
        candidate.resolve().relative_to(root.resolve())
        return True
    except ValueError:
        return False


def extraction_recovery_metadata(extraction_method: str, status: str) -> tuple[str, str]:
    if status != "extracted":
        return ("blocked", "blocked")
    if extraction_method == "native-text":
        return ("native-text", "high")
    if extraction_method == "rapidocr-ocr":
        return ("rapidocr-ocr", "low")
    if extraction_method == "ocr-sidecar-text":
        return ("ocr-sidecar-text", "low")
    if extraction_method == "sidecar-text":
        return ("sidecar-text", "medium")
    if extraction_method == "markitdown":
        return ("markitdown", "medium")
    return ("blocked", "blocked")


def load_documents(raw_dir: Path) -> list[DocumentRecord]:
    extractor = MarkItDownExtractor()
    ocr_extractor = RapidOCRExtractor()
    documents: list[DocumentRecord] = []
    resolved_raw_dir = raw_dir.resolve()
    candidate_paths: list[Path] = []
    aggregate_input_bytes = 0

    for candidate in raw_dir.rglob("*"):
        if not candidate.is_file():
            continue
        candidate_paths.append(candidate)
        if len(candidate_paths) > MAX_DOCUMENT_COUNT:
            raise RuntimeError(
                f"{raw_dir}: document count limit exceeded ({MAX_DOCUMENT_COUNT})."
            )
        if path_resolves_within(resolved_raw_dir, candidate):
            aggregate_input_bytes += candidate.stat().st_size
            if aggregate_input_bytes > MAX_WORKSPACE_INPUT_BYTES:
                raise RuntimeError(
                    f"{raw_dir}: aggregate input byte limit exceeded ({MAX_WORKSPACE_INPUT_BYTES})."
                )

    for path in sorted(candidate_paths):
        if not path_resolves_within(resolved_raw_dir, path):
            recovery_mode, extraction_confidence = extraction_recovery_metadata("path-guard", "placeholder")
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
                    extraction_recovery_mode=recovery_mode,
                    extraction_confidence=extraction_confidence,
                )
            )
            continue
        if path.stat().st_size > MAX_INPUT_BYTES:
            recovery_mode, extraction_confidence = extraction_recovery_metadata("extraction-limit", "placeholder")
            documents.append(
                DocumentRecord(
                    path=str(path),
                    suffix=path.suffix.lower(),
                    status="placeholder",
                    content=f"File {path.name} exceeds the extraction byte limit and was skipped for safety.",
                    extraction_method="extraction-limit",
                    extraction_recovery_mode=recovery_mode,
                    extraction_confidence=extraction_confidence,
                )
            )
            continue
        if path.suffix.lower() == ".zip":
            archive_limit = archive_limit_reason(path)
            if archive_limit:
                recovery_mode, extraction_confidence = extraction_recovery_metadata("extraction-limit", "placeholder")
                documents.append(
                    DocumentRecord(
                        path=str(path),
                        suffix=path.suffix.lower(),
                        status="placeholder",
                        content=f"File {path.name} exceeded the archive expansion limit: {archive_limit}.",
                        extraction_method="extraction-limit",
                        extraction_recovery_mode=recovery_mode,
                        extraction_confidence=extraction_confidence,
                    )
                )
                continue
        if is_sidecar_file(path):
            continue

        suffix = path.suffix.lower()
        if suffix in TEXT_SUFFIXES:
            content = read_text_document(path).strip()
            if len(content) > MAX_EXTRACTED_CHARS:
                recovery_mode, extraction_confidence = extraction_recovery_metadata("extraction-limit", "placeholder")
                documents.append(
                    DocumentRecord(
                        path=str(path),
                        suffix=suffix,
                        status="placeholder",
                        content=f"File {path.name} exceeds the extracted character limit and was skipped for safety.",
                        extraction_method="extraction-limit",
                        extraction_recovery_mode=recovery_mode,
                        extraction_confidence=extraction_confidence,
                    )
                )
                continue
            recovery_mode, extraction_confidence = extraction_recovery_metadata("native-text", "extracted")
            documents.append(
                DocumentRecord(
                    path=str(path),
                    suffix=suffix,
                    status="extracted",
                    content=content,
                    extraction_method="native-text",
                    extraction_recovery_mode=recovery_mode,
                    extraction_confidence=extraction_confidence,
                )
            )
            continue

        sidecar_info = find_sidecar_text(path, resolved_raw_dir)
        if sidecar_info:
            sidecar, sidecar_method = sidecar_info
            sidecar_content = read_text_document(sidecar).strip()
            if len(sidecar_content) > MAX_EXTRACTED_CHARS:
                recovery_mode, extraction_confidence = extraction_recovery_metadata("extraction-limit", "placeholder")
                documents.append(
                    DocumentRecord(
                        path=str(path),
                        suffix=suffix,
                        status="placeholder",
                        content=f"File {path.name} exceeds the extracted character limit and was skipped for safety.",
                        extraction_method="extraction-limit",
                        extraction_recovery_mode=recovery_mode,
                        extraction_confidence=extraction_confidence,
                    )
                )
                continue
            recovery_mode, extraction_confidence = extraction_recovery_metadata(sidecar_method, "extracted")
            documents.append(
                DocumentRecord(
                    path=str(path),
                    suffix=suffix,
                    status="extracted",
                    content=sidecar_content,
                    extraction_method=sidecar_method,
                    extraction_recovery_mode=recovery_mode,
                    extraction_confidence=extraction_confidence,
                )
            )
            continue

        if suffix in MARKITDOWN_SUFFIXES and extractor.available:
            payload = extractor.extract(path)
            if payload:
                structured_content = payload.get("document_json")
                recovery_mode, extraction_confidence = extraction_recovery_metadata("markitdown", "extracted")
                documents.append(
                    DocumentRecord(
                        path=str(path),
                        suffix=suffix,
                        status="extracted",
                        content=str(payload.get("markdown", "")).strip(),
                        extraction_method="markitdown",
                        extraction_recovery_mode=recovery_mode,
                        extraction_confidence=extraction_confidence,
                        structured_content=structured_content if isinstance(structured_content, dict) else None,
                    )
                )
                continue

        if ocr_extractor.available and ocr_extractor.supports(path):
            payload = ocr_extractor.extract(path)
            if payload:
                structured_content = payload.get("document_json")
                recovery_mode, extraction_confidence = extraction_recovery_metadata("rapidocr-ocr", "extracted")
                documents.append(
                    DocumentRecord(
                        path=str(path),
                        suffix=suffix,
                        status="extracted",
                        content=str(payload.get("markdown", "")).strip(),
                        extraction_method="rapidocr-ocr",
                        extraction_recovery_mode=recovery_mode,
                        extraction_confidence=extraction_confidence,
                        structured_content=structured_content if isinstance(structured_content, dict) else None,
                    )
                )
                continue

        recovery_mode, extraction_confidence = extraction_recovery_metadata("placeholder", "placeholder")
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
                extraction_recovery_mode=recovery_mode,
                extraction_confidence=extraction_confidence,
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


def build_source_fragments(documents: Iterable[DocumentRecord]) -> list[dict[str, object]]:
    fragments: list[dict[str, object]] = []
    counter = 1
    for document in documents:
        if document.status != "extracted":
            continue
        document_fragments = segment_document(document)
        for fragment in document_fragments:
            fragment["fragment_id"] = f"FRAG-{counter:05d}"
            fragments.append(fragment)
            counter += 1
    return fragments


def segment_document(document: DocumentRecord) -> list[dict[str, object]]:
    fragments: list[dict[str, object]] = []
    paragraph_lines: list[tuple[int, str]] = []
    current_section = ""
    table_headers: list[str] | None = None

    def add_fragment(fragment_type: str, text: str, line_start: int, line_end: int, **extra: object) -> None:
        fragments.append(
            {
                "document_path": document.path,
                "artifact_path": document.artifact_path,
                "fragment_type": fragment_type,
                "section": current_section,
                "line_start": line_start,
                "line_end": line_end,
                "text": text.strip(),
                **extra,
            }
        )

    def flush_paragraph() -> None:
        if not paragraph_lines:
            return
        for fragment_text, line_start, line_end in split_reviewable_prose_lines(paragraph_lines):
            add_fragment("paragraph", fragment_text, line_start, line_end)
        paragraph_lines.clear()

    for line_number, raw_line in enumerate(document.content.splitlines(), start=1):
        line = raw_line.strip()
        if not line:
            flush_paragraph()
            table_headers = None
            continue

        if line.startswith("#"):
            flush_paragraph()
            current_section = line.lstrip("#").strip()
            add_fragment("heading", current_section, line_number, line_number)
            table_headers = None
            continue

        table_cells = markdown_table_row(line)
        if table_cells is not None:
            flush_paragraph()
            if TABLE_SEPARATOR_PATTERN.fullmatch(line):
                continue
            if table_headers is None:
                table_headers = table_cells
                continue
            add_fragment(
                "table_row",
                " | ".join(table_cells),
                line_number,
                line_number,
                table_headers=table_headers,
                table_cells=table_cells,
            )
            continue

        cleaned_list_item = strip_list_prefix(line)
        if cleaned_list_item != line:
            flush_paragraph()
            add_fragment("list_item", cleaned_list_item, line_number, line_number)
            table_headers = None
            continue

        if LABELLED_LINE_PATTERN.match(line):
            flush_paragraph()
            add_fragment("labelled_line", line, line_number, line_number)
            table_headers = None
            continue

        paragraph_lines.append((line_number, line))
        table_headers = None

    flush_paragraph()
    return fragments


def markdown_table_row(line: str) -> list[str] | None:
    if not line.startswith("|") or line.count("|") < 2:
        return None
    return [clean_requirement_text(cell) for cell in line.strip("|").split("|")]


def split_reviewable_prose_lines(lines: list[tuple[int, str]]) -> list[tuple[str, int, int]]:
    text_parts: list[str] = []
    line_ranges: list[tuple[int, int, int]] = []
    cursor = 0
    for line_number, raw_line in lines:
        line = re.sub(r"\s+", " ", raw_line).strip()
        if not line:
            continue
        if text_parts:
            cursor += 1
        start = cursor
        text_parts.append(line)
        cursor += len(line)
        line_ranges.append((start, cursor, line_number))

    text = " ".join(text_parts)
    if not text:
        return []

    def line_number_for(offset: int) -> int:
        for start, end, line_number in line_ranges:
            if start <= offset < end:
                return line_number
        return line_ranges[-1][2]

    boundaries = [match.span() for match in re.finditer(r"(?<=[.!?;])\s+(?=\S)", text)]
    slices: list[tuple[int, int]] = []
    start = 0
    for boundary_start, boundary_end in boundaries:
        slices.append((start, boundary_start))
        start = boundary_end
    slices.append((start, len(text)))

    fragments: list[tuple[str, int, int]] = []
    for start, end in slices:
        raw_fragment = text[start:end]
        fragment = raw_fragment.strip()
        if not fragment:
            continue
        leading = len(raw_fragment) - len(raw_fragment.lstrip())
        trailing = len(raw_fragment) - len(raw_fragment.rstrip())
        content_start = start + leading
        content_end = end - trailing - 1
        fragments.append((fragment, line_number_for(content_start), line_number_for(content_end)))
    return fragments


def is_sidecar_file(path: Path) -> bool:
    if path.suffix.lower() not in {".txt", ".md"}:
        return False
    appended_source = Path(str(path)[: -len(path.suffix)])
    if appended_source.suffix.lower() == ".ocr":
        appended_source = Path(str(appended_source)[: -len(appended_source.suffix)])
    if appended_source.suffix.lower() in MARKITDOWN_SUFFIXES and appended_source.is_file():
        return True
    return any(path.with_suffix(suffix).is_file() for suffix in MARKITDOWN_SUFFIXES)


def find_sidecar_text(path: Path, raw_root: Path) -> tuple[Path, str] | None:
    candidates = [
        (Path(f"{path}.ocr.txt"), "ocr-sidecar-text"),
        (Path(f"{path}.ocr.md"), "ocr-sidecar-text"),
        (Path(f"{path}.txt"), "sidecar-text"),
        (Path(f"{path}.md"), "sidecar-text"),
        (path.with_suffix(".txt"), "sidecar-text"),
        (path.with_suffix(".md"), "sidecar-text"),
    ]
    for candidate, method in candidates:
        if (
            candidate.exists()
            and candidate.is_file()
            and path_resolves_within(raw_root, candidate)
            and candidate.stat().st_size <= MAX_INPUT_BYTES
        ):
            return (candidate, method)
    return None


def archive_limit_reason(path: Path) -> str | None:
    try:
        with zipfile.ZipFile(path) as archive:
            members = archive.infolist()
    except (OSError, zipfile.BadZipFile):
        return "the archive is invalid"
    if len(members) > MAX_ARCHIVE_MEMBERS:
        return f"member count {len(members)} exceeds {MAX_ARCHIVE_MEMBERS}"
    expanded_bytes = sum(member.file_size for member in members)
    compressed_bytes = sum(member.compress_size for member in members)
    if expanded_bytes > MAX_ARCHIVE_EXPANDED_BYTES:
        return f"expanded bytes {expanded_bytes} exceed {MAX_ARCHIVE_EXPANDED_BYTES}"
    if expanded_bytes > max(compressed_bytes, 1) * MAX_ARCHIVE_EXPANSION_RATIO:
        return f"expansion ratio exceeds {MAX_ARCHIVE_EXPANSION_RATIO}:1"
    for member in members:
        member_path = Path(member.filename)
        if member.flag_bits & 0x1:
            return "encrypted members are not supported"
        if member_path.is_absolute() or ".." in member_path.parts:
            return "a member path escapes the archive root"
        if member_path.suffix.lower() == ".zip":
            return "nested archives are not supported"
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


def strip_list_prefix(text: str) -> str:
    return LIST_PREFIX_PATTERN.sub("", text).strip()


def clean_requirement_text(text: str) -> str:
    cleaned = strip_list_prefix(text.strip())
    cleaned = re.sub(r"\s+", " ", cleaned).strip("| -:\t")
    return cleaned


def slugify_source_name(name: str) -> str:
    slug = re.sub(r"[^a-zA-Z0-9]+", "-", name).strip("-").lower()
    return slug or "document"
