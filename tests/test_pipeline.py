import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from rfp_architect.cli import doctor_payload
from rfp_architect.pipeline import analyze_workspace
from rfp_architect.workspace import init_workspace


class PipelineTests(unittest.TestCase):
    def test_doctor_reports_local_copilot_operated_mode(self) -> None:
        payload = doctor_payload()

        self.assertIn("markitdown_available", payload)
        self.assertIn("workspace_ready", payload)
        self.assertEqual(payload["workflow_mode"], "vscode-copilot")
        self.assertEqual(payload["llm_selection"], "managed-in-editor")
        self.assertIn("markitdown-local", payload["extraction_support_modes"])
        self.assertIn("native-text", payload["extraction_support_modes"])
        self.assertIn("sidecar-text", payload["extraction_support_modes"])
        self.assertTrue({".pdf", ".docx", ".xlsx", ".pptx", ".jpg", ".png", ".epub", ".msg", ".xml", ".zip"}.issubset(set(payload["markitdown_supported_suffixes"])))
        self.assertNotIn("ai_command_configured", payload)
        self.assertNotIn("agentic_runtime_ready", payload)

    def test_doctor_creates_workspace_structure(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            workspace = Path(tmp) / "doctor-created-rfp"

            payload = doctor_payload(workspace)

            self.assertTrue((workspace / "inputs" / "raw").is_dir())
            self.assertTrue((workspace / "outputs" / "review").is_dir())
            self.assertTrue((workspace / "config" / "project.yaml").exists())
            self.assertEqual(payload["workspace"], str(workspace))
            self.assertEqual(payload["workspace_status"], "created")

    def test_init_workspace_creates_structure(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            workspace = Path(tmp) / "client-rfp"

            init_workspace(workspace)

            self.assertTrue((workspace / "inputs" / "raw").is_dir())
            self.assertTrue((workspace / "outputs" / "review").is_dir())
            self.assertTrue((workspace / "config" / "project.yaml").exists())

    def test_analyze_requires_existing_workspace_and_outputs(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            workspace = Path(tmp) / "new-client-rfp"
            with self.assertRaisesRegex(RuntimeError, "Run doctor .* before analyze"):
                analyze_workspace(workspace, title="Sample Client RFP")

            doctor_payload(workspace)

            raw_dir = workspace / "inputs" / "raw"
            sample = raw_dir / "rfp.txt"
            sample.write_text(
                """
                The vendor must provide a target-state solution architecture.
                The solution should integrate with the client's ERP, CRM, and identity platforms through available APIs.
                The proposed platform must support role-based access control and audit logging.
                We require a phased delivery roadmap, development approach, and clear implementation dependencies.
                """.strip(),
                encoding="utf-8",
            )

            result = analyze_workspace(workspace, title="Sample Client RFP")

            self.assertTrue((workspace / "outputs").is_dir())
            self.assertTrue(result.requirements_path.exists())
            self.assertTrue(result.assumptions_path.exists())
            self.assertTrue(result.slide_pack_path.exists())
            self.assertTrue(result.visual_plan_path.exists())
            self.assertTrue(result.traceability_path.exists())
            self.assertTrue(result.coverage_matrix_path.exists())
            self.assertTrue(result.specialist_sequence_path.exists())
            self.assertTrue(result.red_flags_path.exists())
            self.assertTrue(result.workflow_status_path.exists())
            self.assertTrue(result.copilot_runbook_path.exists())

    def test_analyze_uses_sidecar_text_for_binary_documents(self) -> None:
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
            self.assertIn("dependency map", result.requirements_path.read_text(encoding="utf-8").lower())

    def test_analyze_persists_markitdown_artifacts(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            workspace = Path(tmp) / "client-rfp"
            init_workspace(workspace)
            binary_file = workspace / "inputs" / "raw" / "solution.pdf"
            binary_file.write_bytes(b"%PDF-1.4 placeholder")

            with mock.patch("rfp_architect.pipeline.MarkItDownExtractor.available", new_callable=mock.PropertyMock, return_value=True):
                with mock.patch(
                    "rfp_architect.pipeline.MarkItDownExtractor.extract",
                    return_value={
                        "markdown": "# Requirements\nThe vendor must provide an integration landscape.",
                        "document_json": {
                            "backend": "markitdown",
                            "title": "Requirements",
                            "text_preview": "The vendor must provide an integration landscape.",
                            "conversion_api": "convert_local",
                            "markdown_char_count": 64,
                        },
                    },
                ):
                    analyze_workspace(workspace, title="MarkItDown Test")

            extracted = json.loads((workspace / "working" / "extracted" / "documents.json").read_text(encoding="utf-8"))
            self.assertEqual(extracted[0]["extraction_method"], "markitdown")
            structured_artifact_path = extracted[0].get("structured_artifact_path")
            self.assertTrue(structured_artifact_path)
            structured_text = Path(structured_artifact_path).read_text(encoding="utf-8").lower()
            self.assertIn("markitdown", structured_text)
            self.assertIn("convert_local", structured_text)
            self.assertIn("markdown_char_count", structured_text)

    @unittest.skipUnless(hasattr(Path, "resolve"), "path resolution is not available on this platform")
    def test_analyze_blocks_files_resolving_outside_raw_root(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            workspace = Path(tmp) / "client-rfp"
            init_workspace(workspace)
            outside_file = Path(tmp) / "outside.pdf"
            outside_file.write_bytes(b"%PDF-1.4 outside")
            symlink_path = workspace / "inputs" / "raw" / "outside-link.pdf"
            symlink_path.symlink_to(outside_file)

            result = analyze_workspace(workspace, title="Path Guard Test")

            extracted = json.loads((workspace / "working" / "extracted" / "documents.json").read_text(encoding="utf-8"))
            self.assertEqual(extracted[0]["extraction_method"], "path-guard")
            self.assertIn("outside inputs/raw", extracted[0]["content"].lower())
            red_flags_text = result.red_flags_path.read_text(encoding="utf-8").lower()
            self.assertIn("markitdown extraction gap", red_flags_text)

    def test_runbook_enforces_segmented_phase_by_phase_flow(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            workspace = Path(tmp) / "client-rfp"
            init_workspace(workspace)
            sample = workspace / "inputs" / "raw" / "rfp.txt"
            sample.write_text("The vendor must provide a target-state solution architecture.", encoding="utf-8")

            result = analyze_workspace(workspace, title="Segmented Flow Test")

            runbook_text = result.copilot_runbook_path.read_text(encoding="utf-8").lower()
            self.assertIn("phase 1", runbook_text)
            self.assertIn("phase 2", runbook_text)
            self.assertIn("stop after this phase", runbook_text)
            self.assertIn("wait for user confirmation", runbook_text)

            workflow_status = json.loads(result.workflow_status_path.read_text(encoding="utf-8"))
            self.assertEqual(workflow_status["current_phase"], "phase_1_workspace_and_extraction_review")
            self.assertEqual(workflow_status["proposal_drafting_status"], "segmented_editor_workflow")

    def test_slide_pack_scaffold_is_rich_and_technical(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            workspace = Path(tmp) / "client-rfp"
            init_workspace(workspace)
            sample = workspace / "inputs" / "raw" / "rfp.txt"
            sample.write_text(
                """
                The vendor must provide a target-state solution architecture.
                The solution should integrate with ERP, CRM, identity, and reporting systems through available APIs.
                The proposed platform must support role-based access control, audit logging, and secure development practices.
                The response should cover deployment, testing, migration, and phased delivery.
                """.strip(),
                encoding="utf-8",
            )

            result = analyze_workspace(workspace, title="Technical Slide Scaffold Test")
            slides_text = result.slide_pack_path.read_text(encoding="utf-8").lower()

            self.assertIn("target slide count", slides_text)
            self.assertIn("solution architecture overview", slides_text)
            self.assertIn("integration architecture", slides_text)
            self.assertIn("security architecture and controls", slides_text)
            self.assertIn("development and delivery approach", slides_text)
            self.assertIn("technology focus", slides_text)
            self.assertNotIn("commercial", slides_text)

    def test_slide_pack_scaffold_scales_with_rfp_size(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            workspace = Path(tmp) / "client-rfp"
            init_workspace(workspace)
            sample = workspace / "inputs" / "raw" / "rfp.txt"
            sample.write_text(
                """
                The vendor must provide a target-state architecture for a multi-property platform.
                The solution should integrate with PMS, CRM, ERP, finance, identity, reporting, loyalty, and mobile systems.
                The proposed platform must support role-based access control, audit logging, encryption, secure SDLC, CI/CD, automated testing, migration, cutover, observability, and 24x7 resilience.
                The response must include deployment environments, data migration, interface sequencing, support processes, operating model touchpoints, and phased delivery.
                The client places particular emphasis on operational resilience, future acquisitions, onboarding speed, and developer productivity.
                """.strip(),
                encoding="utf-8",
            )

            result = analyze_workspace(workspace, title="Large RFP Slide Count Test")
            slides_text = result.slide_pack_path.read_text(encoding="utf-8")

            self.assertIn("Target slide count:", slides_text)
            self.assertGreaterEqual(slides_text.count("Slide "), 10)

    def test_assumptions_scaffold_is_richer_for_complex_rfp(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            workspace = Path(tmp) / "client-rfp"
            init_workspace(workspace)
            sample = workspace / "inputs" / "raw" / "rfp.txt"
            sample.write_text(
                """
                The vendor must provide a target-state architecture for a multi-property platform.
                The solution should integrate with PMS, CRM, finance, reporting, and identity systems.
                The response must include security controls, data migration, deployment, testing, and a phased delivery approach.
                The platform should support 24x7 operations across multiple regions.
                """.strip(),
                encoding="utf-8",
            )

            result = analyze_workspace(workspace, title="Rich Assumptions Test")
            assumptions_text = result.assumptions_path.read_text(encoding="utf-8").lower()

            self.assertIn("target assumption count", assumptions_text)
            self.assertIn("environment and infrastructure readiness", assumptions_text)
            self.assertIn("integration and interface readiness", assumptions_text)
            self.assertIn("security and identity prerequisites", assumptions_text)
            self.assertIn("testing and quality engineering", assumptions_text)
            self.assertIn("migration and cutover readiness", assumptions_text)
            self.assertIn("non-functional and operational targets", assumptions_text)

    def test_readme_and_agents_enforce_segmented_interaction_and_technical_focus(self) -> None:
        repo_root = Path(__file__).resolve().parent.parent
        readme = (repo_root / "README.md").read_text(encoding="utf-8").lower()
        agents = (repo_root / "AGENTS.md").read_text(encoding="utf-8").lower()
        front_door = (repo_root / "agents" / "rfp-architect.md").read_text(encoding="utf-8").lower()

        self.assertIn("first message", readme)
        self.assertIn("second message", readme)
        self.assertIn("fifth message", readme)
        self.assertIn("sixth message", readme)
        self.assertIn("doctor <workspace>", readme)
        self.assertIn("doctor creates the workspace", readme)
        self.assertIn("analyze does not create the workspace", readme)
        self.assertIn("stop after this phase", readme)
        self.assertIn("wait for user confirmation", readme)
        self.assertIn("bad opening prompts", readme)
        self.assertIn("these are starter artifacts and scaffolds, not a finished proposal response", readme)
        self.assertIn("outputs/diagrams/*.md", readme)
        self.assertIn("technology", readme)
        self.assertIn("integration", readme)
        self.assertIn("architecture", readme)
        self.assertIn("do not continue into the next major phase unless the user asks", agents)
        self.assertIn("technology, solution architecture, integration, engineering", agents)
        self.assertIn("do not run the full end-to-end specialist sequence from one vague prompt", front_door)
        self.assertIn("favor technology, solution architecture, integration, development", front_door)


if __name__ == "__main__":
    unittest.main()
