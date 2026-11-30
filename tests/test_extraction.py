import tempfile
import unittest
from pathlib import Path

from rfp_architect.pipeline import DocumentRecord, extract_requirements, read_text_document


class ExtractionBehaviorTests(unittest.TestCase):
    def test_extract_requirements_splits_bullets_and_numbered_items(self) -> None:
        document = DocumentRecord(
            path="sample.md",
            suffix=".md",
            status="extracted",
            extraction_method="native-text",
            content="""
Requirements
- Vendor must provide SSO
- Vendor shall support audit logging
1. Need phased migration
2. The solution should integrate with ERP APIs
""".strip(),
        )

        requirements = extract_requirements([document])

        self.assertEqual(
            [requirement.text for requirement in requirements if requirement.kind == "explicit"],
            [
                "Vendor must provide SSO",
                "Vendor shall support audit logging",
                "Need phased migration",
                "The solution should integrate with ERP APIs",
            ],
        )

    def test_extract_requirements_reads_markdown_table_rows(self) -> None:
        document = DocumentRecord(
            path="requirements.md",
            suffix=".md",
            status="extracted",
            extraction_method="native-text",
            content="""
| Area | Requirement |
| --- | --- |
| Security | The platform must support role-based access control |
| Integration | The solution should integrate with the ERP through APIs |
""".strip(),
        )

        requirements = extract_requirements([document])

        explicit_requirements = [requirement.text for requirement in requirements if requirement.kind == "explicit"]
        self.assertIn("The platform must support role-based access control", explicit_requirements)
        self.assertIn("The solution should integrate with the ERP through APIs", explicit_requirements)

    def test_read_text_document_falls_back_to_cp1252(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "cp1252.txt"
            path.write_bytes("Vendor must support caf\xe9 migration".encode("cp1252"))

            text = read_text_document(path)

            self.assertIn("café", text)


if __name__ == "__main__":
    unittest.main()
