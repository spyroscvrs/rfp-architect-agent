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

    def test_init_workspace_creates_structure(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            workspace = Path(tmp) / "client-rfp"

            init_workspace(workspace)

            self.assertTrue((workspace / "inputs" / "raw").is_dir())
            self.assertTrue((workspace / "outputs" / "review").is_dir())
            self.assertTrue((workspace / "config" / "project.yaml").exists())

    def test_analyze_writes_copilot_ready_outputs(self) -> None:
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
            self.assertTrue(result.workflow_status_path.exists())
            self.assertTrue(result.copilot_runbook_path.exists())

            requirements_text = result.requirements_path.read_text(encoding="utf-8").lower()
            self.assertIn("explicit requirements", requirements_text)
            self.assertIn("target-state solution architecture", requirements_text)

            assumptions_text = result.assumptions_path.read_text(encoding="utf-8").lower()
            self.assertIn("copilot drafting required", assumptions_text)
            self.assertIn("protective assumptions", assumptions_text)

            slides_text = result.slide_pack_path.read_text(encoding="utf-8").lower()
            self.assertIn("copilot drafting workspace", slides_text)
            self.assertIn("vendor response", slides_text)

            visual_text = result.visual_plan_path.read_text(encoding="utf-8").lower()
            self.assertIn("visual planning workspace", visual_text)
            self.assertIn("integration", visual_text)

            coverage_text = result.coverage_matrix_path.read_text(encoding="utf-8").lower()
            self.assertIn("pending copilot drafting", coverage_text)

            specialist_text = result.specialist_sequence_path.read_text(encoding="utf-8").lower()
            self.assertIn("specialist pass sequence", specialist_text)
            self.assertIn("implied requirements analyst", specialist_text)

            runbook_text = result.copilot_runbook_path.read_text(encoding="utf-8").lower()
            self.assertIn("github copilot", runbook_text)
            self.assertIn("workflow conductor", runbook_text)
            self.assertIn("slide strategist", runbook_text)

            workflow_status = json.loads(result.workflow_status_path.read_text(encoding="utf-8"))
            self.assertEqual(workflow_status["workflow_mode"], "vscode-copilot")
            self.assertEqual(workflow_status["proposal_drafting_status"], "pending_in_editor")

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
            artifact_path = extracted[0].get("artifact_path")
            structured_artifact_path = extracted[0].get("structured_artifact_path")
            self.assertTrue(artifact_path)
            self.assertTrue(structured_artifact_path)
            self.assertTrue(Path(artifact_path).exists())
            self.assertTrue(Path(structured_artifact_path).exists())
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

    def test_analyze_does_not_require_ai_bridge(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            workspace = Path(tmp) / "client-rfp"
            init_workspace(workspace)
            sample = workspace / "inputs" / "raw" / "rfp.txt"
            sample.write_text("The vendor must provide a target-state solution architecture.", encoding="utf-8")

            result = analyze_workspace(workspace, title="No Bridge Test")

            workflow_status = json.loads(result.workflow_status_path.read_text(encoding="utf-8"))
            self.assertEqual(workflow_status["workflow_mode"], "vscode-copilot")
            self.assertEqual(workflow_status["proposal_drafting_status"], "pending_in_editor")

    def test_readme_and_agents_remove_bridge_setup(self) -> None:
        repo_root = Path(__file__).resolve().parent.parent
        readme = (repo_root / "README.md").read_text(encoding="utf-8")
        agents = (repo_root / "AGENTS.md").read_text(encoding="utf-8")
        front_door = (repo_root / "agents" / "rfp-architect.md").read_text(encoding="utf-8")

        self.assertNotIn("RFP_ARCHITECT_LLM_COMMAND", readme)
        self.assertNotIn("--ai-command", readme)
        self.assertIn("github copilot", readme.lower())
        self.assertNotIn("RFP_ARCHITECT_LLM_COMMAND", agents)
        self.assertNotIn("--ai-command", agents)
        self.assertNotIn("AI command bridge", front_door)
        self.assertIn("github copilot", front_door.lower())

    def test_agents_directory_contains_personas(self) -> None:
        agents_dir = Path(__file__).resolve().parent.parent / "agents"
        expected = {
            "rfp-architect.md",
            "requirements-analyst.md",
            "implied-requirements-analyst.md",
            "assumptions-guardian.md",
            "storyboard-architect.md",
            "slide-strategist.md",
            "visual-strategist.md",
            "diagram-architect.md",
            "response-red-team.md",
            "coverage-mapper.md",
            "workflow-conductor.md",
            "red-flag-auditor.md",
        }

        self.assertTrue(expected.issubset({path.name for path in agents_dir.glob('*.md')}))


if __name__ == "__main__":
    unittest.main()
