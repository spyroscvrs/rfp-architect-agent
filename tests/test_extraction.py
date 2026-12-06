import signal
import tempfile
import time
import unittest
import zipfile
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

from rfp_architect.extraction import (
    MarkItDownExtractor,
    load_documents,
    read_text_document,
    run_in_subprocess_with_timeout,
)


def slow_subprocess_value() -> str:
    time.sleep(0.2)
    return "late"


def large_subprocess_value() -> str:
    return "x" * (1024 * 1024)


class ExtractionBehaviorTests(unittest.TestCase):
    def test_portable_subprocess_timeout_stops_a_stalled_operation(self) -> None:
        started = time.monotonic()

        with self.assertRaises(TimeoutError):
            run_in_subprocess_with_timeout(slow_subprocess_value, (), 0.05)

        self.assertLess(time.monotonic() - started, 2.0)

    def test_portable_subprocess_timeout_reads_large_results_without_deadlock(self) -> None:
        result = run_in_subprocess_with_timeout(large_subprocess_value, (), 1.0)

        self.assertEqual(len(result), 1024 * 1024)

    def test_read_text_document_falls_back_to_cp1252(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "cp1252.txt"
            path.write_bytes("Explain the caf\xe9 outcome".encode("cp1252"))

            text = read_text_document(path)

            self.assertIn("café", text)

    def test_load_documents_assigns_extraction_recovery_metadata(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            raw = Path(tmp)
            (raw / "context.txt").write_text("Explain how outcome A will be achieved.", encoding="utf-8")
            (raw / "source.pdf").write_bytes(b"%PDF-1.4 placeholder")
            (raw / "source.pdf.txt").write_text(
                "Explain how outcome B will be achieved.",
                encoding="utf-8",
            )

            documents = load_documents(raw)

            by_name = {Path(document.path).name: document for document in documents}
            self.assertEqual(by_name["context.txt"].extraction_recovery_mode, "native-text")
            self.assertEqual(by_name["context.txt"].extraction_confidence, "high")
            self.assertEqual(by_name["source.pdf"].extraction_recovery_mode, "sidecar-text")
            self.assertEqual(by_name["source.pdf"].extraction_confidence, "medium")

    def test_load_documents_distinguishes_ocr_sidecar_recovery(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            raw = Path(tmp)
            (raw / "scan.pdf").write_bytes(b"%PDF-1.4 scanned placeholder")
            (raw / "scan.pdf.ocr.txt").write_text(
                "OCR recovered text for outcome C.",
                encoding="utf-8",
            )

            documents = load_documents(raw)

            self.assertEqual(len(documents), 1)
            self.assertEqual(documents[0].extraction_method, "ocr-sidecar-text")
            self.assertEqual(documents[0].extraction_recovery_mode, "ocr-sidecar-text")
            self.assertEqual(documents[0].extraction_confidence, "low")

    def test_load_documents_uses_rapidocr_for_scanned_pdf_when_available(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            raw = Path(tmp)
            (raw / "scan.pdf").write_bytes(b"%PDF-1.4 scanned placeholder")

            with (
                mock.patch(
                    "rfp_architect.extraction.MarkItDownExtractor.available",
                    new_callable=mock.PropertyMock,
                    return_value=False,
                ),
                mock.patch(
                    "rfp_architect.extraction.RapidOCRExtractor.available",
                    new_callable=mock.PropertyMock,
                    return_value=True,
                ),
                mock.patch(
                    "rfp_architect.extraction.RapidOCRExtractor.extract",
                    return_value={
                        "markdown": "OCR recovered PDF text for outcome D.",
                        "document_json": {
                            "backend": "rapidocr",
                            "render_backend": "pymupdf",
                            "page_count": 1,
                        },
                    },
                ),
            ):
                documents = load_documents(raw)

            self.assertEqual(len(documents), 1)
            self.assertEqual(documents[0].extraction_method, "rapidocr-ocr")
            self.assertEqual(documents[0].extraction_recovery_mode, "rapidocr-ocr")
            self.assertEqual(documents[0].extraction_confidence, "low")

    def test_load_documents_rejects_files_over_the_input_byte_limit(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            raw = Path(tmp)
            (raw / "oversized.txt").write_bytes(b"x" * 11)

            with mock.patch("rfp_architect.extraction.MAX_INPUT_BYTES", 10, create=True):
                documents = load_documents(raw)

            self.assertEqual(documents[0].status, "placeholder")
            self.assertEqual(documents[0].extraction_method, "extraction-limit")
            self.assertIn("byte limit", documents[0].content)

    def test_native_extraction_rejects_output_over_the_character_limit(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            raw = Path(tmp)
            (raw / "amplified.json").write_text(
                '{"long-key": {"nested-key": "value"}}',
                encoding="utf-8",
            )

            with mock.patch("rfp_architect.extraction.MAX_EXTRACTED_CHARS", 10):
                documents = load_documents(raw)

            self.assertEqual(documents[0].status, "placeholder")
            self.assertEqual(documents[0].extraction_method, "extraction-limit")
            self.assertIn("extracted character limit", documents[0].content)

    def test_load_documents_rejects_workspaces_over_the_document_count_limit(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            raw = Path(tmp)
            for index in range(3):
                (raw / f"source-{index}.txt").write_text("content", encoding="utf-8")

            with (
                mock.patch("rfp_architect.extraction.MAX_DOCUMENT_COUNT", 2, create=True),
                self.assertRaisesRegex(RuntimeError, "document count limit"),
            ):
                load_documents(raw)

    def test_load_documents_rejects_workspaces_over_the_aggregate_byte_limit(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            raw = Path(tmp)
            (raw / "source-a.txt").write_bytes(b"123456")
            (raw / "source-b.txt").write_bytes(b"123456")

            with (
                mock.patch("rfp_architect.extraction.MAX_WORKSPACE_INPUT_BYTES", 10, create=True),
                self.assertRaisesRegex(RuntimeError, "aggregate input byte limit"),
            ):
                load_documents(raw)

    def test_load_documents_rejects_archives_over_the_expanded_byte_limit(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            raw = Path(tmp)
            archive = raw / "expanded.zip"
            with zipfile.ZipFile(archive, "w", compression=zipfile.ZIP_DEFLATED) as bundle:
                bundle.writestr("payload.txt", "x" * 20)

            with mock.patch("rfp_architect.extraction.MAX_ARCHIVE_EXPANDED_BYTES", 10, create=True):
                documents = load_documents(raw)

            self.assertEqual(documents[0].status, "placeholder")
            self.assertEqual(documents[0].extraction_method, "extraction-limit")
            self.assertIn("archive expansion limit", documents[0].content)

    @unittest.skipUnless(hasattr(signal, "setitimer"), "conversion timeout needs POSIX interval timers")
    def test_markitdown_conversion_stops_at_the_time_limit(self) -> None:
        extractor = MarkItDownExtractor()
        converter = mock.Mock()
        converter.convert_local.side_effect = lambda _path: (time.sleep(0.2), SimpleNamespace(markdown="late"))[1]
        extractor._converter = converter

        started = time.monotonic()
        with mock.patch("rfp_architect.extraction.CONVERSION_TIMEOUT_SECONDS", 0.01, create=True):
            result = extractor.extract(Path("slow.pdf"))

        self.assertIsNone(result)
        self.assertLess(time.monotonic() - started, 0.15)

    def test_markitdown_conversion_uses_portable_timeout_when_interval_timers_are_unavailable(self) -> None:
        extractor = MarkItDownExtractor()
        extractor._converter = mock.Mock()
        portable_result = {"markdown": "portable", "title": "Portable result"}

        with (
            mock.patch(
                "rfp_architect.extraction.signal_time_limit_available",
                return_value=False,
                create=True,
            ),
            mock.patch(
                "rfp_architect.extraction.run_in_subprocess_with_timeout",
                return_value=portable_result,
            ) as portable_runner,
        ):
            result = extractor.extract(Path("portable.pdf"))

        portable_runner.assert_called_once()
        self.assertIsNotNone(result)
        assert result is not None
        self.assertEqual(result["markdown"], "portable")

    def test_markitdown_conversion_rejects_excessive_output(self) -> None:
        extractor = MarkItDownExtractor()
        converter = mock.Mock()
        converter.convert_local.return_value = SimpleNamespace(markdown="x" * 11)
        extractor._converter = converter

        with mock.patch("rfp_architect.extraction.MAX_EXTRACTED_CHARS", 10, create=True):
            result = extractor.extract(Path("large.pdf"))

        self.assertIsNone(result)


if __name__ == "__main__":
    unittest.main()
