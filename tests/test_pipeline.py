import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from rfp_architect.cli import doctor_payload
from rfp_architect.pipeline import analyze_workspace
from rfp_architect.workspace import init_workspace


class PipelineTests(unittest.TestCase):
    def test_doctor_payload_reports_fallback_modes(self) -> None:
        payload = doctor_payload()

        self.assertIn("docling_available", payload)
        self.assertIn("native-text", payload["fallback_modes"])
        self.assertIn("sidecar-text", payload["fallback_modes"])
        self.assertTrue({".pdf", ".docx", ".xlsx", ".pptx", ".jpg", ".png", ".epub", ".eml", ".msg", ".vtt"}.issubset(set(payload["docling_supported_suffixes"])))

    def test_init_workspace_creates_expected_structure(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            workspace = Path(tmp) / "client-rfp"

            init_workspace(workspace)

            self.assertTrue((workspace / "inputs" / "raw").is_dir())
            self.assertTrue((workspace / "outputs").is_dir())
            self.assertTrue((workspace / "config" / "project.yaml").exists())

    def test_analyze_workspace_produces_requirements_assumptions_slides_and_visual_plan(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            workspace = Path(tmp) / "client-rfp"
            init_workspace(workspace)
            sample = workspace / "inputs" / "raw" / "rfp.txt"
            sample.write_text(
                """
                The vendor must provide a target-state solution architecture.
                The solution should integrate with the client's ERP and CRM platforms through available APIs.
                The proposed platform must support role-based access control and audit logging.
                We require a phased delivery roadmap and clear implementation dependencies.
                The response will be delivered as a presentation.
                """.strip(),
                encoding="utf-8",
            )

            result = analyze_workspace(workspace, title="Sample Client RFP")

            self.assertTrue(result.requirements_path.exists())
            self.assertTrue(result.assumptions_path.exists())
            self.assertTrue(result.slide_pack_path.exists())
            self.assertTrue(result.visual_plan_path.exists())
            self.assertTrue(result.traceability_path.exists())
            self.assertTrue(result.coverage_matrix_path.exists())
            self.assertTrue(result.specialist_sequence_path.exists())
            self.assertTrue(result.red_flags_path.exists())

            assumptions_text = result.assumptions_path.read_text(encoding="utf-8")
            self.assertIn("Assumption:", assumptions_text)
            self.assertIn("Reasoning:", assumptions_text)
            self.assertTrue("APIs" in assumptions_text or "interfaces" in assumptions_text)

            slides_text = result.slide_pack_path.read_text(encoding="utf-8")
            self.assertIn("Slide 1", slides_text)
            self.assertIn("Visual:", slides_text)
            self.assertIn("architecture", slides_text.lower())

            visual_text = result.visual_plan_path.read_text(encoding="utf-8")
            self.assertIn("integration diagram", visual_text.lower())
            self.assertIn("roadmap", visual_text.lower())

            coverage_text = result.coverage_matrix_path.read_text(encoding="utf-8").lower()
            self.assertIn("coverage matrix", coverage_text)
            self.assertIn("covered", coverage_text)
            self.assertIn("slide 3", coverage_text)

            specialist_text = result.specialist_sequence_path.read_text(encoding="utf-8").lower()
            self.assertIn("specialist pass sequence", specialist_text)
            self.assertIn("requirements analyst", specialist_text)
            self.assertIn("response red team", specialist_text)

            red_flags_text = result.red_flags_path.read_text(encoding="utf-8").lower()
            self.assertIn("red-flag report", red_flags_text)
            self.assertIn("no blocking red flags", red_flags_text)

    def test_analyze_workspace_uses_sidecar_text_for_binary_documents(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            workspace = Path(tmp) / "client-rfp"
            init_workspace(workspace)
            binary_file = workspace / "inputs" / "raw" / "architecture.pdf"
            binary_file.write_bytes(b"%PDF-1.4 placeholder")
            sidecar = workspace / "inputs" / "raw" / "architecture.pdf.txt"
            sidecar.write_text(
                "The vendor must provide a dependency map and a target-state architecture.",
                encoding="utf-8",
            )

            result = analyze_workspace(workspace, title="Sidecar Test")

            extracted = json.loads((workspace / "working" / "extracted" / "documents.json").read_text(encoding="utf-8"))
            self.assertEqual(extracted[0]["extraction_method"], "sidecar-text")
            self.assertIn("dependency map", result.slide_pack_path.read_text(encoding="utf-8").lower())

    def test_analyze_workspace_uses_docling_output_and_persists_extracted_artifact(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            workspace = Path(tmp) / "client-rfp"
            init_workspace(workspace)
            binary_file = workspace / "inputs" / "raw" / "solution.pdf"
            binary_file.write_bytes(b"%PDF-1.4 placeholder")

            with mock.patch("rfp_architect.pipeline.DoclingExtractor.available", new_callable=mock.PropertyMock, return_value=True):
                with mock.patch(
                    "rfp_architect.pipeline.DoclingExtractor.extract",
                    return_value={
                        "markdown": "# Requirements\nThe vendor must provide an integration landscape.",
                        "document_json": {"texts": [{"text": "The vendor must provide an integration landscape."}]},
                    },
                ):
                    analyze_workspace(workspace, title="Docling Test")

            extracted = json.loads((workspace / "working" / "extracted" / "documents.json").read_text(encoding="utf-8"))
            self.assertEqual(extracted[0]["extraction_method"], "docling")
            artifact_path = extracted[0].get("artifact_path")
            structured_artifact_path = extracted[0].get("structured_artifact_path")
            self.assertTrue(artifact_path)
            self.assertTrue(structured_artifact_path)
            self.assertTrue(Path(artifact_path).exists())
            self.assertTrue(Path(structured_artifact_path).exists())
            self.assertIn("integration landscape", Path(artifact_path).read_text(encoding="utf-8").lower())
            self.assertIn("texts", Path(structured_artifact_path).read_text(encoding="utf-8").lower())

    def test_analyze_workspace_creates_security_slide_when_controls_are_requested(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            workspace = Path(tmp) / "client-rfp"
            init_workspace(workspace)
            sample = workspace / "inputs" / "raw" / "rfp.txt"
            sample.write_text(
                """
                The proposed platform must support role-based access control and audit logging.
                """.strip(),
                encoding="utf-8",
            )

            result = analyze_workspace(workspace, title="Security Test")

            slides_text = result.slide_pack_path.read_text(encoding="utf-8")
            self.assertIn("Security and Controls", slides_text)
            self.assertIn("role-based access control", slides_text.lower())

    def test_analyze_workspace_adds_client_responsibility_assumption_when_access_is_missing(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            workspace = Path(tmp) / "client-rfp"
            init_workspace(workspace)
            sample = workspace / "inputs" / "raw" / "rfp.txt"
            sample.write_text(
                """
                The vendor must design the target-state platform.
                The solution should support migration of current data sets.
                """.strip(),
                encoding="utf-8",
            )

            result = analyze_workspace(workspace, title="Assumption Test")

            assumptions_text = result.assumptions_path.read_text(encoding="utf-8").lower()
            self.assertIn("client will provide", assumptions_text)
            self.assertIn("current-state", assumptions_text)

    def test_analyze_workspace_creates_dependency_visual_when_dependencies_are_requested(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            workspace = Path(tmp) / "client-rfp"
            init_workspace(workspace)
            sample = workspace / "inputs" / "raw" / "rfp.txt"
            sample.write_text(
                """
                We require a clear dependency map across systems, workstreams, and delivery milestones.
                """.strip(),
                encoding="utf-8",
            )

            result = analyze_workspace(workspace, title="Dependency Visual Test")

            slide_text = result.slide_pack_path.read_text(encoding="utf-8").lower()
            self.assertIn("dependency map", slide_text)
            visual_text = result.visual_plan_path.read_text(encoding="utf-8").lower()
            self.assertIn("dependency map", visual_text)

    def test_analyze_workspace_flags_placeholder_documents_in_red_flag_report(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            workspace = Path(tmp) / "client-rfp"
            init_workspace(workspace)
            binary_file = workspace / "inputs" / "raw" / "unparsed.pdf"
            binary_file.write_bytes(b"%PDF-1.4 placeholder")

            result = analyze_workspace(workspace, title="Red Flag Test")

            red_flags_text = result.red_flags_path.read_text(encoding="utf-8").lower()
            self.assertIn("blocking red flags", red_flags_text)
            self.assertIn("unparsed.pdf", red_flags_text)
            self.assertIn("docling extraction", red_flags_text)

    def test_agents_directory_contains_specialist_personas(self) -> None:
        agents_dir = Path(__file__).resolve().parent.parent / "agents"
        expected = {
            "rfp-architect.md",
            "requirements-analyst.md",
            "assumptions-guardian.md",
            "slide-strategist.md",
            "diagram-architect.md",
            "response-red-team.md",
            "coverage-mapper.md",
            "workflow-conductor.md",
            "red-flag-auditor.md",
        }

        self.assertTrue(expected.issubset({path.name for path in agents_dir.glob('*.md')}))

    def test_agents_define_behavior_contracts(self) -> None:
        agents_dir = Path(__file__).resolve().parent.parent / "agents"
        expected_sections = {
            "rfp-architect.md": ["Mandatory operating sequence", "Output contract", "Quality gates"],
            "requirements-analyst.md": ["Inputs to review", "Output contract", "Quality gates"],
            "assumptions-guardian.md": ["Required output style", "Output contract", "Quality gates"],
            "slide-strategist.md": ["Inputs to review", "Output contract", "Quality gates"],
            "diagram-architect.md": ["Allowed visual types", "Output contract", "Quality gates"],
            "response-red-team.md": ["Inputs to review", "Output contract", "Quality gates"],
            "coverage-mapper.md": ["Inputs to review", "Output contract", "Quality gates"],
            "workflow-conductor.md": ["Inputs to review", "Output contract", "Quality gates"],
            "red-flag-auditor.md": ["Inputs to review", "Output contract", "Quality gates"],
        }

        for filename, markers in expected_sections.items():
            content = (agents_dir / filename).read_text(encoding="utf-8")
            for marker in markers:
                self.assertIn(marker, content, msg=f"{filename} missing {marker}")

    def test_analyze_workspace_marks_content_only_slides_when_visual_not_needed(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            workspace = Path(tmp) / "client-rfp"
            init_workspace(workspace)
            sample = workspace / "inputs" / "raw" / "rfp.txt"
            sample.write_text(
                """
                The response should include an executive summary, proposal assumptions, and governance approach.
                The vendor should describe delivery methodology and team collaboration model.
                """.strip(),
                encoding="utf-8",
            )

            result = analyze_workspace(workspace, title="Content Only Test")

            slides_text = result.slide_pack_path.read_text(encoding="utf-8")
            self.assertIn("Visual: None", slides_text)


if __name__ == "__main__":
    unittest.main()
