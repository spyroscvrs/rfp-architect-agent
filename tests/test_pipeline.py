import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from rfp_architect.cli import doctor_payload
from rfp_architect.pipeline import analyze_workspace, approve_current_phase, run_phase


RICH_RFP_TEXT = "\n".join(
    [
        "The vendor must provide a target-state solution architecture.",
        "The solution should integrate with the client's ERP, CRM, and identity platforms through available APIs.",
        "The proposed platform must support role-based access control and audit logging.",
        "We require a phased delivery roadmap, development approach, and clear implementation dependencies.",
        "The programme should include migration planning, cutover sequencing, and environment readiness.",
    ]
)


class PipelineTests(unittest.TestCase):
    def create_workspace(self) -> tuple[tempfile.TemporaryDirectory[str], Path]:
        temp_dir = tempfile.TemporaryDirectory()
        workspace = Path(temp_dir.name) / "client-rfp"
        doctor_payload(workspace)
        return temp_dir, workspace

    def write_rich_rfp(self, workspace: Path) -> Path:
        sample = workspace / "inputs" / "raw" / "rfp.txt"
        sample.write_text(RICH_RFP_TEXT, encoding="utf-8")
        return sample

    def prepare_phase_one_workspace(self) -> tuple[tempfile.TemporaryDirectory[str], Path]:
        temp_dir, workspace = self.create_workspace()
        self.write_rich_rfp(workspace)
        analyze_workspace(workspace, title="Sample Client RFP")
        return temp_dir, workspace

    def test_doctor_reports_runtime_enforced_mode(self) -> None:
        payload = doctor_payload()

        self.assertIn("markitdown_available", payload)
        self.assertIn("workspace_ready", payload)
        self.assertEqual(payload["workflow_mode"], "vscode-copilot")
        self.assertEqual(payload["phase_runtime"], "enforced")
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

    def test_analyze_creates_phase_one_bundle_only(self) -> None:
        temp_dir, workspace = self.prepare_phase_one_workspace()
        self.addCleanup(temp_dir.cleanup)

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

        workflow_status = json.loads(result.workflow_status_path.read_text(encoding="utf-8"))
        self.assertEqual(workflow_status["current_phase"], "phase_1_workspace_and_extraction_review")
        self.assertEqual(workflow_status["phase_state"], "completed_pending_approval")
        self.assertEqual(workflow_status["next_phase"], "phase_2_requirement_framing")
        self.assertEqual(workflow_status["allowed_actions"], ["approve-phase"])
        self.assertEqual(workflow_status["completed_phases"], ["phase_1_workspace_and_extraction_review"])
        self.assertEqual(workflow_status["approved_phases"], [])
        self.assertTrue(workflow_status["user_confirmation_required"])

    def test_analyze_uses_sidecar_text_for_binary_documents(self) -> None:
        temp_dir, workspace = self.create_workspace()
        self.addCleanup(temp_dir.cleanup)
        binary_file = workspace / "inputs" / "raw" / "architecture.pdf"
        binary_file.write_bytes(b"%PDF-1.4 placeholder")
        sidecar = workspace / "inputs" / "raw" / "architecture.pdf.txt"
        sidecar.write_text("The vendor must provide a dependency map and a target-state architecture.", encoding="utf-8")

        result = analyze_workspace(workspace, title="Sidecar Test")

        extracted = json.loads((workspace / "working" / "extracted" / "documents.json").read_text(encoding="utf-8"))
        self.assertEqual(extracted[0]["extraction_method"], "sidecar-text")
        self.assertIn("dependency map", result.extraction_review_path.read_text(encoding="utf-8").lower())
        self.assertFalse(result.requirements_path.exists())

    def test_analyze_persists_markitdown_artifacts(self) -> None:
        temp_dir, workspace = self.create_workspace()
        self.addCleanup(temp_dir.cleanup)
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

    def test_phase_one_review_bundle_reads_extracted_files_cleanly(self) -> None:
        temp_dir, workspace = self.create_workspace()
        self.addCleanup(temp_dir.cleanup)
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

    def test_run_phase_requires_previous_approval(self) -> None:
        temp_dir, workspace = self.prepare_phase_one_workspace()
        self.addCleanup(temp_dir.cleanup)

        with self.assertRaisesRegex(RuntimeError, "awaiting explicit approval"):
            run_phase(workspace, "phase_2_requirement_framing")

    def test_approve_phase_unlocks_next_phase(self) -> None:
        temp_dir, workspace = self.prepare_phase_one_workspace()
        self.addCleanup(temp_dir.cleanup)

        status_path = approve_current_phase(workspace)
        status = json.loads(status_path.read_text(encoding="utf-8"))

        self.assertEqual(status["phase_state"], "approved")
        self.assertFalse(status["user_confirmation_required"])
        self.assertEqual(status["approved_phases"], ["phase_1_workspace_and_extraction_review"])
        self.assertIn("run-phase phase_2_requirement_framing", status["allowed_actions"])

    def test_phase_two_runtime_creates_requirements_traceability_and_architecture_model(self) -> None:
        temp_dir, workspace = self.prepare_phase_one_workspace()
        self.addCleanup(temp_dir.cleanup)
        approve_current_phase(workspace)

        result = run_phase(workspace, "phase_2_requirement_framing")

        self.assertEqual(result.phase, "phase_2_requirement_framing")
        created = {path.name for path in result.created_paths}
        self.assertEqual(created, {"requirements.md", "traceability.json", "architecture-model.json"})
        self.assertTrue((workspace / "outputs" / "requirements.md").exists())
        self.assertTrue((workspace / "outputs" / "traceability.json").exists())
        architecture_model_path = workspace / "outputs" / "architecture-model.json"
        self.assertTrue(architecture_model_path.exists())
        architecture_model = json.loads(architecture_model_path.read_text(encoding="utf-8"))
        self.assertEqual(architecture_model["requirements"][0]["req_id"], "REQ-001")
        self.assertTrue(architecture_model["systems"])
        self.assertTrue(architecture_model["integrations"])
        status = json.loads(result.workflow_status_path.read_text(encoding="utf-8"))
        self.assertEqual(status["current_phase"], "phase_2_requirement_framing")
        self.assertTrue(status["user_confirmation_required"])
        self.assertEqual(status["next_phase"], "phase_3_assumptions")

    def test_runtime_progression_creates_evidence_driven_artifacts_and_real_coverage(self) -> None:
        temp_dir, workspace = self.prepare_phase_one_workspace()
        self.addCleanup(temp_dir.cleanup)

        approve_current_phase(workspace)
        run_phase(workspace, "phase_2_requirement_framing")
        approve_current_phase(workspace)
        run_phase(workspace, "phase_3_assumptions")
        approve_current_phase(workspace)
        run_phase(workspace, "phase_4_storyboard_and_slides")
        approve_current_phase(workspace)
        visual_result = run_phase(workspace, "phase_5_visuals_and_diagrams")
        approve_current_phase(workspace)
        final_result = run_phase(workspace, "phase_6_red_team_and_revision")

        self.assertTrue((workspace / "outputs" / "architecture-model.json").exists())
        self.assertTrue((workspace / "outputs" / "assumptions.md").exists())
        self.assertTrue((workspace / "outputs" / "slide-pack.md").exists())
        self.assertTrue((workspace / "outputs" / "visual-plan.md").exists())
        self.assertTrue((workspace / "outputs" / "coverage-matrix.md").exists())
        self.assertTrue((workspace / "outputs" / "diagrams" / "diagram-specs.json").exists())
        self.assertTrue((workspace / "outputs" / "review" / "red-team-findings.md").exists())

        diagram_paths = sorted((workspace / "outputs" / "diagrams").glob("*.md"))
        self.assertGreaterEqual(len(diagram_paths), 4)
        self.assertTrue(any("integration" in path.name for path in diagram_paths))
        for path in diagram_paths:
            text = path.read_text(encoding="utf-8")
            self.assertNotIn("<br>", text.lower())
            self.assertNotIn("<div", text.lower())

        diagram_specs = json.loads((workspace / "outputs" / "diagrams" / "diagram-specs.json").read_text(encoding="utf-8"))
        self.assertTrue(any(node.get("label") == "ERP" for spec in diagram_specs for node in spec.get("nodes", [])))
        self.assertTrue(any(edge.get("target_label") == "ERP" for spec in diagram_specs for edge in spec.get("edges", [])))

        slide_pack_text = (workspace / "outputs" / "slide-pack.md").read_text(encoding="utf-8").lower()
        self.assertIn("linked requirement ids:", slide_pack_text)
        self.assertIn("rfp response intent:", slide_pack_text)
        self.assertIn("subtitle:", slide_pack_text)

        coverage_matrix_text = (workspace / "outputs" / "coverage-matrix.md").read_text(encoding="utf-8").lower()
        self.assertIn("slide references:", coverage_matrix_text)
        self.assertNotIn("pending copilot drafting", coverage_matrix_text)
        self.assertRegex(coverage_matrix_text, r"\| (covered|partial|not covered|assumption-based) \|")

        visual_plan_text = (workspace / "outputs" / "visual-plan.md").read_text(encoding="utf-8").lower()
        self.assertIn("diagram spec source", visual_plan_text)
        self.assertIn("plain text labels only", visual_plan_text)
        self.assertIn("more than one diagram family", visual_plan_text)

        self.assertEqual(visual_result.phase, "phase_5_visuals_and_diagrams")
        final_status = json.loads(final_result.workflow_status_path.read_text(encoding="utf-8"))
        self.assertEqual(final_status["current_phase"], "phase_6_red_team_and_revision")
        self.assertEqual(final_status["current_agent"], "Ledger + Anvil + Beacon")

    def test_later_phases_consume_approved_architecture_model(self) -> None:
        temp_dir, workspace = self.prepare_phase_one_workspace()
        self.addCleanup(temp_dir.cleanup)
        approve_current_phase(workspace)
        run_phase(workspace, "phase_2_requirement_framing")

        architecture_model_path = workspace / "outputs" / "architecture-model.json"
        architecture_model = json.loads(architecture_model_path.read_text(encoding="utf-8"))
        architecture_model["systems"].append({"name": "WMS", "kind": "external", "reason": "Approved operator change"})
        architecture_model["integrations"].append(
            {
                "name": "Warehouse synchronization",
                "source": "Solution Platform",
                "target": "WMS",
                "method": "APIs",
                "reason": "Approved operator change",
            }
        )
        architecture_model_path.write_text(json.dumps(architecture_model, indent=2), encoding="utf-8")

        approve_current_phase(workspace)
        run_phase(workspace, "phase_3_assumptions")
        approve_current_phase(workspace)
        run_phase(workspace, "phase_4_storyboard_and_slides")
        approve_current_phase(workspace)
        run_phase(workspace, "phase_5_visuals_and_diagrams")

        diagram_specs_text = (workspace / "outputs" / "diagrams" / "diagram-specs.json").read_text(encoding="utf-8")
        self.assertIn("WMS", diagram_specs_text)

    def test_phase_six_rewrites_weak_slide_pack_and_refreshes_coverage(self) -> None:
        temp_dir, workspace = self.prepare_phase_one_workspace()
        self.addCleanup(temp_dir.cleanup)

        approve_current_phase(workspace)
        run_phase(workspace, "phase_2_requirement_framing")
        approve_current_phase(workspace)
        run_phase(workspace, "phase_3_assumptions")
        approve_current_phase(workspace)
        run_phase(workspace, "phase_4_storyboard_and_slides")
        approve_current_phase(workspace)
        run_phase(workspace, "phase_5_visuals_and_diagrams")

        weak_slide_pack = workspace / "outputs" / "slide-pack.md"
        weak_slide_pack.write_text("We will leverage best practices.\n", encoding="utf-8")

        approve_current_phase(workspace)
        run_phase(workspace, "phase_6_red_team_and_revision")

        final_slide_pack = weak_slide_pack.read_text(encoding="utf-8")
        self.assertNotIn("We will leverage best practices.", final_slide_pack)
        self.assertIn("RFP response intent:", final_slide_pack)
        findings_text = (workspace / "outputs" / "review" / "red-team-findings.md").read_text(encoding="utf-8").lower()
        self.assertIn("rewrite actions applied", findings_text)
        coverage_text = (workspace / "outputs" / "coverage-matrix.md").read_text(encoding="utf-8").lower()
        self.assertIn("slide references:", coverage_text)

    def test_phase_six_preserves_intentional_editor_slide_edits_when_rewrite_is_not_needed(self) -> None:
        temp_dir, workspace = self.prepare_phase_one_workspace()
        self.addCleanup(temp_dir.cleanup)

        approve_current_phase(workspace)
        run_phase(workspace, "phase_2_requirement_framing")
        approve_current_phase(workspace)
        run_phase(workspace, "phase_3_assumptions")
        approve_current_phase(workspace)
        run_phase(workspace, "phase_4_storyboard_and_slides")
        approve_current_phase(workspace)
        run_phase(workspace, "phase_5_visuals_and_diagrams")

        slide_pack_path = workspace / "outputs" / "slide-pack.md"
        custom_slide = """
## Slide 99: Custom Delivery Deep Dive
Subtitle: Preserved editor-authored content
RFP response intent: Keep an operator-authored slide that adds valid detail without breaking traceability.
Linked requirement IDs: REQ-004
Recommended visual: None

Content:
Delivery will sequence the implementation workstream around approval gates, environment readiness, and integration proving so the response remains realistic.
""".strip()
        slide_pack_path.write_text(slide_pack_path.read_text(encoding="utf-8") + "\n\n" + custom_slide + "\n", encoding="utf-8")

        approve_current_phase(workspace)
        run_phase(workspace, "phase_6_red_team_and_revision")

        final_slide_pack = slide_pack_path.read_text(encoding="utf-8")
        self.assertIn("## Slide 99: Custom Delivery Deep Dive", final_slide_pack)
        self.assertIn("Preserved editor-authored content", final_slide_pack)

    def test_phase_six_removes_stale_diagram_files_when_spec_set_shrinks(self) -> None:
        temp_dir, workspace = self.prepare_phase_one_workspace()
        self.addCleanup(temp_dir.cleanup)

        approve_current_phase(workspace)
        run_phase(workspace, "phase_2_requirement_framing")
        approve_current_phase(workspace)
        run_phase(workspace, "phase_3_assumptions")
        approve_current_phase(workspace)
        run_phase(workspace, "phase_4_storyboard_and_slides")
        approve_current_phase(workspace)
        run_phase(workspace, "phase_5_visuals_and_diagrams")

        diagrams_dir = workspace / "outputs" / "diagrams"
        initial_diagrams = sorted(path.name for path in diagrams_dir.glob("*.md"))
        self.assertGreaterEqual(len(initial_diagrams), 4)

        architecture_model_path = workspace / "outputs" / "architecture-model.json"
        architecture_model = json.loads(architecture_model_path.read_text(encoding="utf-8"))
        architecture_model["integrations"] = []
        architecture_model["environments"] = []
        architecture_model["controls"] = []
        architecture_model["dependencies"] = []
        architecture_model_path.write_text(json.dumps(architecture_model, indent=2), encoding="utf-8")

        approve_current_phase(workspace)
        run_phase(workspace, "phase_6_red_team_and_revision")

        final_diagrams = sorted(path.name for path in diagrams_dir.glob("*.md"))
        self.assertEqual(final_diagrams, ["01-target-state-architecture.md"])

    def test_reanalyze_clears_stale_later_phase_artifacts(self) -> None:
        temp_dir, workspace = self.prepare_phase_one_workspace()
        self.addCleanup(temp_dir.cleanup)

        approve_current_phase(workspace)
        run_phase(workspace, "phase_2_requirement_framing")
        approve_current_phase(workspace)
        run_phase(workspace, "phase_3_assumptions")
        approve_current_phase(workspace)
        run_phase(workspace, "phase_4_storyboard_and_slides")

        self.assertTrue((workspace / "outputs" / "requirements.md").exists())
        self.assertTrue((workspace / "outputs" / "assumptions.md").exists())
        self.assertTrue((workspace / "outputs" / "slide-pack.md").exists())

        analyze_workspace(workspace, title="Fresh Phase One Reset")

        self.assertFalse((workspace / "outputs" / "requirements.md").exists())
        self.assertFalse((workspace / "outputs" / "assumptions.md").exists())
        self.assertFalse((workspace / "outputs" / "slide-pack.md").exists())
        status = json.loads((workspace / "outputs" / "review" / "workflow-status.json").read_text(encoding="utf-8"))
        self.assertEqual(status["current_phase"], "phase_1_workspace_and_extraction_review")
        self.assertTrue(status["user_confirmation_required"])

    def test_prompt_files_and_tasks_enforce_phased_runtime_flow(self) -> None:
        repo_root = Path(__file__).resolve().parent.parent
        readme = (repo_root / "README.md").read_text(encoding="utf-8").lower()
        agents = (repo_root / "AGENTS.md").read_text(encoding="utf-8").lower()
        front_door = (repo_root / "agents" / "rfp-architect.md").read_text(encoding="utf-8").lower()
        slide_strategist = (repo_root / "agents" / "slide-strategist.md").read_text(encoding="utf-8").lower()
        copilot_instructions = (repo_root / ".github" / "copilot-instructions.md").read_text(encoding="utf-8").lower()
        phase_one_prompt = (repo_root / ".github" / "prompts" / "phase-01-extraction-review.prompt.md").read_text(encoding="utf-8").lower()
        phase_five_prompt = (repo_root / ".github" / "prompts" / "phase-05-visuals-and-diagrams.prompt.md").read_text(encoding="utf-8").lower()
        vscode_settings = (repo_root / ".vscode" / "settings.json").read_text(encoding="utf-8").lower()
        vscode_tasks = (repo_root / ".vscode" / "tasks.json").read_text(encoding="utf-8").lower()

        self.assertIn("local, evidence-first rfp response toolkit", readme)
        self.assertIn("prompt files", readme)
        self.assertIn("approve-phase", readme)
        self.assertIn("run-phase", readme)
        self.assertIn("clickable phase controls", readme)
        self.assertIn("complete one major phase, stop, approve it, then unlock the next phase", readme)
        self.assertIn("do not continue into the next major phase unless the user asks", agents)
        self.assertIn("do not run the full end-to-end specialist sequence from one vague prompt", front_door)
        self.assertIn("agent activation banner", copilot_instructions)
        self.assertIn("explicit user approval", copilot_instructions)
        self.assertIn("rewrite the whole target file", copilot_instructions)
        self.assertIn("atlas", phase_one_prompt)
        self.assertIn("announce the active agent", phase_one_prompt)
        self.assertIn("avoid default first-person wording such as we", slide_strategist)
        self.assertIn("use bullets only where they improve scan value", slide_strategist)
        self.assertNotIn("prefer wording such as we will", slide_strategist)
        self.assertIn("no <br>", phase_five_prompt)
        self.assertIn("more than one diagram family", phase_five_prompt)
        self.assertIn("chat.promptfiles", vscode_settings)
        self.assertIn("approve current phase", vscode_tasks)
        self.assertIn("run phase 5", vscode_tasks)
        self.assertNotIn("init workspace", vscode_tasks)

    def test_slide_pack_guidance_prefers_consulting_firm_wording_over_default_we_bullets(self) -> None:
        temp_dir, workspace = self.prepare_phase_one_workspace()
        self.addCleanup(temp_dir.cleanup)
        approve_current_phase(workspace)
        run_phase(workspace, "phase_2_requirement_framing")
        approve_current_phase(workspace)
        run_phase(workspace, "phase_3_assumptions")
        approve_current_phase(workspace)
        result = run_phase(workspace, "phase_4_storyboard_and_slides")

        slide_pack_text = result.created_paths[0].read_text(encoding="utf-8").lower()
        self.assertIn("avoid default first-person phrasing such as we, our, or we'll", slide_pack_text)
        self.assertIn("prefer consulting-firm response wording", slide_pack_text)
        self.assertIn("use bullets only where they improve scan value", slide_pack_text)
        self.assertIn("keep short prose or speaker-ready text", slide_pack_text)


if __name__ == "__main__":
    unittest.main()
