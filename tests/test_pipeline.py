import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from rfp_architect.cli import doctor_payload
from rfp_architect.pipeline import analyze_workspace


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

    def test_analyze_requires_doctor_created_workspace(self) -> None:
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

            self.assertTrue((workspace / "working" / "extracted" / "documents.json").exists())
            self.assertTrue(result.red_flags_path.exists())
            self.assertTrue(result.specialist_sequence_path.exists())
            self.assertTrue(result.workflow_status_path.exists())
            self.assertTrue(result.copilot_runbook_path.exists())
            self.assertTrue(result.extraction_review_path.exists())
            self.assertFalse(result.requirements_path.exists())
            self.assertFalse(result.assumptions_path.exists())
            self.assertFalse(result.slide_pack_path.exists())
            self.assertFalse(result.visual_plan_path.exists())
            self.assertFalse(result.traceability_path.exists())
            self.assertFalse(result.coverage_matrix_path.exists())

    def test_analyze_uses_sidecar_text_for_binary_documents(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            workspace = Path(tmp) / "client-rfp"
            doctor_payload(workspace)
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
            self.assertIn("dependency map", result.extraction_review_path.read_text(encoding="utf-8").lower())
            self.assertFalse(result.requirements_path.exists())

    def test_analyze_persists_markitdown_artifacts(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            workspace = Path(tmp) / "client-rfp"
            doctor_payload(workspace)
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
            doctor_payload(workspace)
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

    def test_runbook_enforces_segmented_named_agent_flow(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            workspace = Path(tmp) / "client-rfp"
            doctor_payload(workspace)
            sample = workspace / "inputs" / "raw" / "rfp.txt"
            sample.write_text("The vendor must provide a target-state solution architecture.", encoding="utf-8")

            result = analyze_workspace(workspace, title="Segmented Flow Test")

            runbook_text = result.copilot_runbook_path.read_text(encoding="utf-8").lower()
            self.assertIn("phase 1", runbook_text)
            self.assertIn("phase 2", runbook_text)
            self.assertIn("stop after this phase", runbook_text)
            self.assertIn("wait for explicit user approval", runbook_text)
            self.assertIn("agent activation banner", runbook_text)
            self.assertIn("atlas", runbook_text)
            self.assertIn("scribe", runbook_text)

            workflow_status = json.loads(result.workflow_status_path.read_text(encoding="utf-8"))
            self.assertEqual(workflow_status["current_phase"], "phase_1_workspace_and_extraction_review")
            self.assertEqual(workflow_status["proposal_drafting_status"], "segmented_editor_workflow")
            self.assertTrue(workflow_status["user_confirmation_required"])

    def test_phase_one_review_bundle_reads_extracted_files_cleanly(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            workspace = Path(tmp) / "client-rfp"
            doctor_payload(workspace)
            raw = workspace / "inputs" / "raw"
            (raw / "overview.txt").write_text("Client needs integration with ERP and CRM.", encoding="utf-8")
            (raw / "security.txt").write_text("The platform must support audit logging and role-based access control.", encoding="utf-8")

            result = analyze_workspace(workspace, title="Extraction Review Test")
            review_text = result.extraction_review_path.read_text(encoding="utf-8").lower()

            self.assertIn("read order", review_text)
            self.assertIn("working/extracted/documents.json", review_text)
            self.assertIn("001-overview-txt.md", review_text)
            self.assertIn("002-security-txt.md", review_text)
            self.assertIn("native-text", review_text)

    def test_prompt_files_and_agent_docs_enforce_phased_ui_flow(self) -> None:
        repo_root = Path(__file__).resolve().parent.parent
        readme = (repo_root / "README.md").read_text(encoding="utf-8").lower()
        agents = (repo_root / "AGENTS.md").read_text(encoding="utf-8").lower()
        front_door = (repo_root / "agents" / "rfp-architect.md").read_text(encoding="utf-8").lower()
        copilot_instructions = (repo_root / ".github" / "copilot-instructions.md").read_text(encoding="utf-8").lower()
        phase_one_prompt = (repo_root / ".github" / "prompts" / "phase-01-extraction-review.prompt.md").read_text(encoding="utf-8").lower()
        phase_five_prompt = (repo_root / ".github" / "prompts" / "phase-05-visuals-and-diagrams.prompt.md").read_text(encoding="utf-8").lower()
        vscode_settings = (repo_root / ".vscode" / "settings.json").read_text(encoding="utf-8").lower()

        self.assertIn("after the repo is installed, stay inside the copilot ui", readme)
        self.assertIn("no duplicated terminal workflow", readme)
        self.assertIn("prompt files", readme)
        self.assertIn("doctor <workspace>", readme)
        self.assertIn("analyze does not create the workspace", readme)
        self.assertIn("do not continue into the next major phase unless the user asks", agents)
        self.assertIn("do not run the full end-to-end specialist sequence from one vague prompt", front_door)
        self.assertIn("agent activation banner", copilot_instructions)
        self.assertIn("explicit user approval", copilot_instructions)
        self.assertIn("rewrite the whole target file", copilot_instructions)
        self.assertIn("atlas", phase_one_prompt)
        self.assertIn("announce the active agent", phase_one_prompt)
        self.assertIn("no <br>", phase_five_prompt)
        self.assertIn("more than one diagram family", phase_five_prompt)
        self.assertIn("chat.promptfiles", vscode_settings)


if __name__ == "__main__":
    unittest.main()
