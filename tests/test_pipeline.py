import io
import json
import shutil
import tempfile
import unittest
from contextlib import redirect_stderr
from pathlib import Path
from unittest import mock

from rfp_architect.architecture import parse_slide_pack_markdown
from rfp_architect.cli import build_parser, doctor_payload
from rfp_architect.models import PHASE_SEQUENCE
from rfp_architect.pipeline import (
    analyze_workspace,
    approve_current_phase,
    build_specialist_pass_sequence,
    run_phase,
)
from rfp_architect.workflow import (
    APPROVED_HASH_FIELDS,
    final_review_digest_for_workspace,
    load_workflow_status,
    phase_three_digest,
    reopen_phase,
)
from rfp_architect.workspace import path_is_symlink_or_junction


def platform_supports_symlinks() -> bool:
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        target = root / "target"
        link = root / "link"
        target.write_text("test", encoding="utf-8")
        try:
            link.symlink_to(target)
            return link.is_symlink()
        except (NotImplementedError, OSError):
            return False


SYMLINKS_AVAILABLE = platform_supports_symlinks()


# Test-only arbitrary source. Production code never imports test fixtures.
DOMAIN_NEUTRAL_TEST_TEXT = "\n".join(
    [
        "The response must explain how outcome A will be achieved.",
        "The response must explain how outcome B will be achieved.",
        "The response must explain how outcome C will be achieved.",
        "The response must explain how outcome D will be achieved.",
        "The response must explain how outcome E will be achieved.",
    ]
)


class PipelineTests(unittest.TestCase):
    def create_workspace(self) -> tuple[tempfile.TemporaryDirectory[str], Path]:
        temp_dir = tempfile.TemporaryDirectory()
        workspace = Path(temp_dir.name) / "client-rfp"
        doctor_payload(workspace)
        return temp_dir, workspace

    def write_domain_neutral_test_input(self, workspace: Path) -> Path:
        sample = workspace / "inputs" / "raw" / "rfp.txt"
        sample.write_text(DOMAIN_NEUTRAL_TEST_TEXT, encoding="utf-8")
        return sample

    def prepare_phase_one_workspace(self) -> tuple[tempfile.TemporaryDirectory[str], Path]:
        temp_dir, workspace = self.create_workspace()
        self.write_domain_neutral_test_input(workspace)
        analyze_workspace(workspace, title="Sample Client RFP")
        self.complete_agent_requirement_review(workspace)
        return temp_dir, workspace

    def complete_agent_requirement_review(self, workspace: Path) -> None:
        fragments_path = workspace / "working" / "extracted" / "evidence-fragments.json"
        review_path = workspace / "working" / "technical-requirements-review.json"
        fragments = json.loads(fragments_path.read_text(encoding="utf-8"))
        review = json.loads(review_path.read_text(encoding="utf-8"))
        source_fragment = next(item for item in fragments if item["fragment_type"] == "paragraph")
        for disposition in review["fragment_dispositions"]:
            disposition["classification"] = (
                "technical_requirement"
                if disposition["fragment_id"] == source_fragment["fragment_id"]
                else "technical_context"
            )
            disposition["confidence"] = "high"
            disposition["reasoning"] = "Reviewed against the source fixture."
        categories = ["domain-a", "domain-b", "domain-c", "domain-d", "domain-e"]
        review["review_status"] = "completed"
        review["requirements"] = [
            {
                "req_id": f"REQ-{index:03d}",
                "kind": "explicit",
                "category": category,
                "text": text,
                "source_fragment_ids": [source_fragment["fragment_id"]],
                "confidence": "high",
                "client_requirement_id": None,
                "mandatory": None,
                "response_expected": "solution_description",
                "status": "active",
            }
            for index, (category, text) in enumerate(zip(categories, DOMAIN_NEUTRAL_TEST_TEXT.splitlines()), start=1)
        ]
        review_path.write_text(json.dumps(review, indent=2), encoding="utf-8")

    def complete_solution_review(self, workspace: Path) -> None:
        model_path = workspace / "outputs" / "response-model.json"
        model = json.loads(model_path.read_text(encoding="utf-8"))
        model["response_review_status"] = "completed"
        model["response_scope_confirmed_empty"] = False
        model["response_decisions"] = [
            {
                "decision_id": f"DEC-{index:03d}",
                "statement": f"Address {requirement['req_id']} using only its reviewed evidence.",
                "source_requirement_ids": [requirement["req_id"]],
                "source_fragment_ids": requirement["source_fragment_ids"],
                "confidence": "high",
                "review_status": "approved",
            }
            for index, requirement in enumerate(model["requirements"], start=1)
        ]
        model_path.write_text(json.dumps(model, indent=2), encoding="utf-8")

    def complete_slide_draft(self, workspace: Path) -> None:
        model = json.loads((workspace / "outputs" / "response-model.json").read_text(encoding="utf-8"))
        requirement_ids = ", ".join(item["req_id"] for item in model["requirements"])
        decision_ids = ", ".join(item["decision_id"] for item in model["response_decisions"])
        (workspace / "outputs" / "slide-pack.md").write_text(
            "\n".join(
                [
                    "## Slide 1: LLM-authored response",
                    "Subtitle: Evidence-backed response",
                    "RFP response intent: Address every approved requirement without a predefined domain template.",
                    f"Linked requirement IDs: {requirement_ids}",
                    f"Linked response decision IDs: {decision_ids}",
                    "Recommended visual: None",
                    "",
                    "Content:",
                    "The reviewed response decisions address the approved requirements using only current-RFP evidence.",
                    "",
                ]
            ),
            encoding="utf-8",
        )

    def complete_visual_review(self, workspace: Path, *, include_diagram: bool = False) -> None:
        model_path = workspace / "outputs" / "response-model.json"
        model = json.loads(model_path.read_text(encoding="utf-8"))
        slide_text = (workspace / "outputs" / "slide-pack.md").read_text(encoding="utf-8")
        model["slides"] = parse_slide_pack_markdown(slide_text)
        model["visual_decisions"] = []
        for index, slide in enumerate(model["slides"], start=1):
            visual_required = include_diagram and index == 1
            model["visual_decisions"].append(
                {
                    "visual_decision_id": f"VIS-{index:03d}",
                    "slide_number": slide["slide_number"],
                    "visual_required": visual_required,
                    "rationale": (
                        "The approved message requires a relationship view."
                        if visual_required
                        else "The approved message is clearer as content-only."
                    ),
                    "visual_form": "Source-derived relationship view" if visual_required else None,
                    "source_requirement_ids": slide["linked_requirement_ids"],
                    "source_decision_ids": slide["source_decision_ids"],
                    "diagram_slug": "approved-view" if visual_required else None,
                    "review_status": "approved",
                }
            )
        model["diagram_specs"] = []
        if include_diagram:
            requirement_id = model["slides"][0]["linked_requirement_ids"][0]
            decision_id = model["slides"][0]["source_decision_ids"][0]
            model["diagram_specs"] = [
                {
                    "slug": "approved-view",
                    "title": "Approved View",
                    "visual_form": "Source-derived relationship view",
                    "direction": "LR",
                    "visual_decision_id": "VIS-001",
                    "source_requirement_ids": [requirement_id],
                    "source_decision_ids": [decision_id],
                    "nodes": [
                        {
                            "id": "a",
                            "label": "Element A",
                            "source_requirement_ids": [requirement_id],
                            "source_decision_ids": [decision_id],
                        },
                        {
                            "id": "b",
                            "label": "Element B",
                            "source_requirement_ids": [requirement_id],
                            "source_decision_ids": [decision_id],
                        },
                    ],
                    "edges": [
                        {
                            "source": "a",
                            "target": "b",
                            "label": "Approved relationship",
                            "source_requirement_ids": [requirement_id],
                            "source_decision_ids": [decision_id],
                        }
                    ],
                }
            ]
        model_path.write_text(json.dumps(model, indent=2), encoding="utf-8")

    def complete_red_team_review(self, workspace: Path) -> None:
        model_path = workspace / "outputs" / "response-model.json"
        model = json.loads(model_path.read_text(encoding="utf-8"))
        review_digest = final_review_digest_for_workspace(workspace)
        model["coverage_review"] = {
            "status": "completed",
            "reviewed_artifact_sha256": review_digest,
            "entries": [
                {
                    "requirement_id": requirement["req_id"],
                    "slide_numbers": [
                        slide["slide_number"]
                        for slide in model["slides"]
                        if requirement["req_id"] in slide["linked_requirement_ids"]
                    ],
                    "status": "covered",
                    "reasoning": "The final slide contains an explicit reviewed response statement.",
                    "evidence_quotes": [
                        "The reviewed response decisions address the approved requirements using only current-RFP evidence."
                    ],
                }
                for requirement in model["requirements"]
            ],
        }
        model["red_team_review"] = {
            "status": "completed",
            "reviewed_artifact_sha256": review_digest,
            "findings": [
                {
                    "finding_id": "FIND-001",
                    "severity": "note",
                    "statement": "The final pack remained inside the reviewed response scope.",
                    "linked_requirement_ids": ["REQ-001"],
                    "resolution_status": "resolved",
                }
            ],
        }
        model["red_flag_audit"] = {
            "status": "completed",
            "reviewed_artifact_sha256": review_digest,
            "findings": [
                {
                    "flag_id": "FLAG-001",
                    "severity": "note",
                    "statement": "Beacon found no unresolved readiness issue in the final reviewed pack.",
                    "linked_requirement_ids": ["REQ-001"],
                    "resolution_status": "resolved",
                }
            ],
        }
        model_path.write_text(json.dumps(model, indent=2), encoding="utf-8")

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

    def test_cli_exposes_portable_reopen_and_review_digest_commands(self) -> None:
        parser = build_parser()
        reopen_args = parser.parse_args([
            "reopen-phase",
            "workspace",
            "phase_4_slide_strategy_and_drafting",
        ])
        digest_args = parser.parse_args(["review-digest", "workspace"])
        self.assertEqual(reopen_args.command, "reopen-phase")
        self.assertEqual(digest_args.command, "review-digest")

    def test_phase_three_authors_response_decisions_before_assumptions(self) -> None:
        phase_three = [
            item.agent
            for item in build_specialist_pass_sequence()
            if item.phase == "phase_3_assumptions"
        ]

        self.assertEqual(phase_three, ["RFP Architect", "Assumptions Guardian"])

    def test_doctor_creates_workspace_structure(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            workspace = Path(tmp) / "doctor-created-rfp"
            payload = doctor_payload(workspace)

            self.assertTrue((workspace / "inputs" / "raw").is_dir())
            self.assertTrue((workspace / "outputs" / "review").is_dir())
            self.assertTrue((workspace / "config" / "project.yaml").exists())
            self.assertEqual(payload["workspace"], str(workspace))
            self.assertEqual(payload["workspace_status"], "created")

    @unittest.skipUnless(SYMLINKS_AVAILABLE, "symlink creation is unavailable on this platform")
    def test_doctor_rejects_a_symlinked_managed_parent_without_writing_the_target(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            workspace = root / "client-rfp"
            workspace.mkdir()
            external = root / "external-config"
            external.mkdir()
            (workspace / "config").symlink_to(external, target_is_directory=True)

            with self.assertRaisesRegex(RuntimeError, "managed path must not be a symlink or junction"):
                doctor_payload(workspace)

            self.assertFalse((external / "project.yaml").exists())

    def test_windows_reparse_points_are_detected_without_path_is_junction(self) -> None:
        fake_stat = mock.Mock(st_file_attributes=0x400)
        candidate = Path("junction")
        with mock.patch.object(Path, "is_symlink", return_value=False), mock.patch.object(
            Path, "lstat", return_value=fake_stat
        ):
            self.assertTrue(path_is_symlink_or_junction(candidate))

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
        self.assertTrue(result.extraction_review_path.exists())
        self.assertFalse(hasattr(result, "copilot_runbook_path"))
        self.assertFalse(result.requirements_path.exists())
        self.assertFalse(result.assumptions_path.exists())
        self.assertFalse(result.slide_pack_path.exists())
        self.assertFalse(result.visual_plan_path.exists())
        self.assertFalse(result.traceability_path.exists())
        self.assertFalse(result.coverage_matrix_path.exists())

        workflow_status = json.loads(result.workflow_status_path.read_text(encoding="utf-8"))
        self.assertEqual(workflow_status["current_phase"], "phase_1_workspace_and_extraction_review")
        self.assertEqual(workflow_status["current_agent_role"], "RFP Architect")
        self.assertEqual(workflow_status["phase_state"], "completed_pending_approval")
        self.assertEqual(workflow_status["next_phase"], "phase_2_requirement_framing")
        self.assertEqual(workflow_status["allowed_actions"], ["approve-phase"])
        self.assertEqual(workflow_status["completed_phases"], ["phase_1_workspace_and_extraction_review"])
        self.assertEqual(workflow_status["approved_phases"], [])
        self.assertTrue(workflow_status["user_confirmation_required"])

    def test_analyze_uses_sidecar_text_for_binary_documents(self) -> None:
        temp_dir, workspace = self.create_workspace()
        self.addCleanup(temp_dir.cleanup)
        binary_file = workspace / "inputs" / "raw" / "source.pdf"
        binary_file.write_bytes(b"%PDF-1.4 placeholder")
        sidecar = workspace / "inputs" / "raw" / "source.pdf.txt"
        sidecar.write_text("The response must explain how outcome A will be achieved.", encoding="utf-8")

        result = analyze_workspace(workspace, title="Sidecar Test")

        extracted = json.loads((workspace / "working" / "extracted" / "documents.json").read_text(encoding="utf-8"))
        self.assertEqual(extracted[0]["extraction_method"], "sidecar-text")
        self.assertIn("outcome a", result.extraction_review_path.read_text(encoding="utf-8").lower())
        self.assertFalse(result.requirements_path.exists())

    @unittest.skipUnless(SYMLINKS_AVAILABLE, "symlink creation is unavailable on this platform")
    def test_analyze_never_reads_a_sidecar_symlink_outside_raw_root(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            workspace = Path(tmp) / "client-rfp"
            doctor_payload(workspace)
            raw = workspace / "inputs" / "raw"
            (raw / "source.pdf").write_bytes(b"%PDF-1.4 placeholder")
            outside = Path(tmp) / "outside.txt"
            outside.write_text("OUTSIDE-CONTENT-MUST-NOT-BE-READ", encoding="utf-8")
            (raw / "source.pdf.txt").symlink_to(outside)

            analyze_workspace(workspace, title="Sidecar Path Guard")

            documents = json.loads((workspace / "working" / "extracted" / "documents.json").read_text(encoding="utf-8"))
            self.assertFalse(any(item["extraction_method"] == "sidecar-text" for item in documents))
            self.assertFalse(any("OUTSIDE-CONTENT-MUST-NOT-BE-READ" in item["content"] for item in documents))
            self.assertTrue(any(item["extraction_method"] == "path-guard" for item in documents))

    def test_replacement_extension_sidecar_is_not_ingested_twice(self) -> None:
        temp_dir, workspace = self.create_workspace()
        self.addCleanup(temp_dir.cleanup)
        raw = workspace / "inputs" / "raw"
        (raw / "source.pdf").write_bytes(b"%PDF-1.4 placeholder")
        (raw / "source.txt").write_text("Explain how outcome A will be achieved.", encoding="utf-8")

        analyze_workspace(workspace, title="Replacement Sidecar")

        documents = json.loads((workspace / "working" / "extracted" / "documents.json").read_text(encoding="utf-8"))
        self.assertEqual(len(documents), 1)
        self.assertEqual(documents[0]["path"], str(raw / "source.pdf"))
        self.assertEqual(documents[0]["extraction_method"], "sidecar-text")

    def test_analyze_persists_markitdown_artifacts(self) -> None:
        temp_dir, workspace = self.create_workspace()
        self.addCleanup(temp_dir.cleanup)
        binary_file = workspace / "inputs" / "raw" / "solution.pdf"
        binary_file.write_bytes(b"%PDF-1.4 placeholder")

        with mock.patch("rfp_architect.pipeline.MarkItDownExtractor.available", new_callable=mock.PropertyMock, return_value=True):
            with mock.patch(
                "rfp_architect.pipeline.MarkItDownExtractor.extract",
                return_value={
                    "markdown": "# Requirements\nThe response must explain outcome B.",
                    "document_json": {
                        "backend": "markitdown",
                        "title": "Requirements",
                        "text_preview": "The response must explain outcome B.",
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

    @unittest.skipUnless(SYMLINKS_AVAILABLE, "symlink creation is unavailable on this platform")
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

    @unittest.skipUnless(SYMLINKS_AVAILABLE, "symlink creation is unavailable on this platform")
    def test_analyze_rejects_symlinked_managed_directories_without_touching_the_target(self) -> None:
        temp_dir, workspace = self.create_workspace()
        self.addCleanup(temp_dir.cleanup)
        external = Path(temp_dir.name) / "external"
        external.mkdir()
        victim = external / "victim.txt"
        victim.write_text("keep", encoding="utf-8")
        extracted = workspace / "working" / "extracted"
        shutil.rmtree(extracted)
        extracted.symlink_to(external, target_is_directory=True)

        with self.assertRaisesRegex(RuntimeError, "managed path must not be a symlink or junction"):
            analyze_workspace(workspace, title="Symlink boundary")

        self.assertEqual(victim.read_text(encoding="utf-8"), "keep")

    def test_phase_one_review_bundle_reads_extracted_files_cleanly(self) -> None:
        temp_dir, workspace = self.create_workspace()
        self.addCleanup(temp_dir.cleanup)
        raw = workspace / "inputs" / "raw"
        (raw / "context-a.txt").write_text("The current context includes element A.", encoding="utf-8")
        (raw / "context-b.txt").write_text("The response must address outcome B.", encoding="utf-8")

        result = analyze_workspace(workspace, title="Extraction Review Test")
        review_text = result.extraction_review_path.read_text(encoding="utf-8").lower()

        self.assertIn("read order", review_text)
        self.assertIn("working/extracted/documents.json", review_text)
        self.assertIn("001-context-a-txt.md", review_text)
        self.assertIn("002-context-b-txt.md", review_text)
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

    @unittest.skipUnless(SYMLINKS_AVAILABLE, "symlink creation is unavailable on this platform")
    def test_approval_rejects_symlinked_managed_output_files(self) -> None:
        temp_dir, workspace = self.prepare_phase_one_workspace()
        self.addCleanup(temp_dir.cleanup)
        outside = Path(temp_dir.name) / "outside.txt"
        outside.write_text("keep", encoding="utf-8")
        red_flags = workspace / "outputs" / "review" / "red-flags.md"
        red_flags.unlink()
        red_flags.symlink_to(outside)

        with self.assertRaisesRegex(RuntimeError, "managed path must not be a symlink or junction"):
            approve_current_phase(workspace)

        self.assertEqual(outside.read_text(encoding="utf-8"), "keep")

    def test_approval_rejects_a_malformed_blocker_count(self) -> None:
        temp_dir, workspace = self.prepare_phase_one_workspace()
        self.addCleanup(temp_dir.cleanup)
        status_path = workspace / "outputs" / "review" / "workflow-status.json"
        status = json.loads(status_path.read_text(encoding="utf-8"))
        status["blocking_red_flag_count"] = "0"
        status_path.write_text(json.dumps(status, indent=2), encoding="utf-8")

        with self.assertRaisesRegex(RuntimeError, "blocking_red_flag_count must be a non-negative integer"):
            approve_current_phase(workspace)

    def test_workflow_status_rejects_claimed_approvals_without_required_artifact_hashes(self) -> None:
        temp_dir, workspace = self.prepare_phase_one_workspace()
        self.addCleanup(temp_dir.cleanup)
        status_path = workspace / "outputs" / "review" / "workflow-status.json"
        status = json.loads(status_path.read_text(encoding="utf-8"))
        status["completed_phases"] = list(PHASE_SEQUENCE)
        status["approved_phases"] = list(PHASE_SEQUENCE)
        status["current_phase"] = None
        status["next_phase"] = None
        status["user_confirmation_required"] = False
        status["approved_artifact_hashes"] = {}
        status["final_ready"] = True
        status_path.write_text(json.dumps(status, indent=2), encoding="utf-8")

        with self.assertRaisesRegex(RuntimeError, "missing approved artifact hashes for phase_1_workspace_and_extraction_review"):
            load_workflow_status(workspace)

    def test_workflow_status_rejects_a_forged_final_ready_claim_with_zero_hashes(self) -> None:
        temp_dir, workspace = self.prepare_phase_one_workspace()
        self.addCleanup(temp_dir.cleanup)
        status_path = workspace / "outputs" / "review" / "workflow-status.json"
        status = json.loads(status_path.read_text(encoding="utf-8"))
        status["completed_phases"] = list(PHASE_SEQUENCE)
        status["approved_phases"] = list(PHASE_SEQUENCE)
        status["current_phase"] = None
        status["next_phase"] = None
        status["user_confirmation_required"] = False
        status["phase_state"] = "approved"
        status["blocking_red_flag_count"] = 0
        status["final_ready"] = True
        status["approved_artifact_hashes"] = {
            phase: {field: "0" * 64 for field in fields}
            for phase, fields in APPROVED_HASH_FIELDS.items()
        }
        status_path.write_text(json.dumps(status, indent=2), encoding="utf-8")

        with self.assertRaisesRegex(RuntimeError, "final_ready claim does not match approved artifacts"):
            load_workflow_status(workspace)

    def test_workflow_status_requires_a_boolean_final_ready_value(self) -> None:
        for malformed in (1, "true"):
            with self.subTest(malformed=malformed), tempfile.TemporaryDirectory() as tmp:
                workspace = Path(tmp) / "client-rfp"
                doctor_payload(workspace)
                (workspace / "inputs" / "raw" / "rfp.txt").write_text(
                    "Requirement: Explain outcome A.", encoding="utf-8"
                )
                analyze_workspace(workspace, title="Strict status")
                status_path = workspace / "outputs" / "review" / "workflow-status.json"
                status = json.loads(status_path.read_text(encoding="utf-8"))
                status["final_ready"] = malformed
                status_path.write_text(json.dumps(status, indent=2), encoding="utf-8")
                with self.assertRaisesRegex(RuntimeError, "final_ready must be boolean"):
                    load_workflow_status(workspace)

    def test_later_phases_reject_requirements_changed_after_phase_two_approval(self) -> None:
        temp_dir, workspace = self.prepare_phase_one_workspace()
        self.addCleanup(temp_dir.cleanup)

        approve_current_phase(workspace)
        run_phase(workspace, "phase_2_requirement_framing")
        approve_current_phase(workspace)
        model_path = workspace / "outputs" / "response-model.json"
        model = json.loads(model_path.read_text(encoding="utf-8"))
        model["requirements"] = model["requirements"][:-1]
        model_path.write_text(json.dumps(model, indent=2), encoding="utf-8")

        with self.assertRaisesRegex(RuntimeError, "requirements differ from the approved Phase 2 baseline"):
            run_phase(workspace, "phase_3_assumptions")

    def test_later_phases_reject_source_evidence_changed_after_phase_two_approval(self) -> None:
        temp_dir, workspace = self.prepare_phase_one_workspace()
        self.addCleanup(temp_dir.cleanup)
        approve_current_phase(workspace)
        run_phase(workspace, "phase_2_requirement_framing")
        approve_current_phase(workspace)

        source = workspace / "inputs" / "raw" / "rfp.txt"
        source.write_text(source.read_text(encoding="utf-8") + "\nChanged after approval.\n", encoding="utf-8")

        with self.assertRaisesRegex(RuntimeError, "approved source evidence changed"):
            run_phase(workspace, "phase_3_assumptions")

    def test_phase_two_rejects_evidence_changed_after_phase_one_approval(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            workspace = Path(tmp) / "client-rfp"
            doctor_payload(workspace)
            (workspace / "inputs" / "raw" / "rfp.txt").write_text(
                "Requirement: Explain outcome A.", encoding="utf-8"
            )
            analyze_workspace(workspace, title="Evidence integrity")
            approve_current_phase(workspace)
            fragments_path = workspace / "working" / "extracted" / "evidence-fragments.json"
            fragments = json.loads(fragments_path.read_text(encoding="utf-8"))
            fragments[0]["text"] = "Forged requirement: Explain outcome B."
            fragments_path.write_text(json.dumps(fragments, indent=2), encoding="utf-8")

            with self.assertRaisesRegex(RuntimeError, "evidence fragments do not match"):
                run_phase(workspace, "phase_2_requirement_framing")

    def test_phase_two_rejects_raw_source_changed_after_phase_one_approval(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            workspace = Path(tmp) / "client-rfp"
            doctor_payload(workspace)
            source_path = workspace / "inputs" / "raw" / "rfp.txt"
            source_path.write_text("Requirement: Explain outcome A.", encoding="utf-8")
            analyze_workspace(workspace, title="Raw source integrity")
            approve_current_phase(workspace)
            source_path.write_text("Requirement: Explain outcome B.", encoding="utf-8")

            with self.assertRaisesRegex(RuntimeError, "approved Phase 1 source changed"):
                run_phase(workspace, "phase_2_requirement_framing")

    def test_phase_two_runtime_creates_requirements_traceability_and_response_model(self) -> None:
        temp_dir, workspace = self.prepare_phase_one_workspace()
        self.addCleanup(temp_dir.cleanup)
        approve_current_phase(workspace)

        result = run_phase(workspace, "phase_2_requirement_framing")

        self.assertEqual(result.phase, "phase_2_requirement_framing")
        created = {path.name for path in result.created_paths}
        self.assertEqual(created, {"technical-requirements.json", "requirements.md", "traceability.json", "response-model.json"})
        self.assertTrue((workspace / "outputs" / "requirements.md").exists())
        self.assertTrue((workspace / "outputs" / "traceability.json").exists())
        response_model_path = workspace / "outputs" / "response-model.json"
        self.assertTrue(response_model_path.exists())
        response_model = json.loads(response_model_path.read_text(encoding="utf-8"))
        self.assertEqual(response_model["requirements"][0]["req_id"], "REQ-001")
        self.assertEqual(response_model["response_review_status"], "unreviewed")
        self.assertEqual(response_model["response_decisions"], [])
        self.assertNotIn("systems", response_model)
        self.assertNotIn("integrations", response_model)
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
        self.complete_solution_review(workspace)
        approve_current_phase(workspace)
        run_phase(workspace, "phase_4_slide_strategy_and_drafting")
        self.complete_slide_draft(workspace)
        approve_current_phase(workspace)
        visual_result = run_phase(workspace, "phase_5_visuals_and_diagrams")
        self.complete_visual_review(workspace, include_diagram=True)
        approve_current_phase(workspace)
        final_result = run_phase(workspace, "phase_6_red_team_and_revision")
        self.complete_red_team_review(workspace)
        approve_current_phase(workspace)

        self.assertTrue((workspace / "outputs" / "response-model.json").exists())
        self.assertTrue((workspace / "outputs" / "assumptions.md").exists())
        self.assertTrue((workspace / "outputs" / "slide-pack.md").exists())
        self.assertTrue((workspace / "outputs" / "visual-plan.md").exists())
        self.assertTrue((workspace / "outputs" / "coverage-matrix.md").exists())
        self.assertTrue((workspace / "outputs" / "diagrams" / "diagram-specs.json").exists())
        self.assertTrue((workspace / "outputs" / "review" / "red-team-findings.md").exists())
        red_team_text = (workspace / "outputs" / "review" / "red-team-findings.md").read_text(encoding="utf-8")
        self.assertIn("The final pack remained inside the reviewed response scope.", red_team_text)
        red_flags_text = (workspace / "outputs" / "review" / "red-flags.md").read_text(encoding="utf-8")
        self.assertIn("Final readiness: ready", red_flags_text)
        self.assertIn("Beacon found no unresolved readiness issue", red_flags_text)

        diagram_paths = sorted((workspace / "outputs" / "diagrams").glob("*.md"))
        self.assertEqual([path.name for path in diagram_paths], ["01-approved-view.md"])
        for path in diagram_paths:
            text = path.read_text(encoding="utf-8")
            self.assertNotIn("<br>", text.lower())
            self.assertNotIn("<div", text.lower())

        diagram_specs = json.loads((workspace / "outputs" / "diagrams" / "diagram-specs.json").read_text(encoding="utf-8"))
        self.assertTrue(any(node.get("label") == "Element A" for spec in diagram_specs for node in spec.get("nodes", [])))
        self.assertTrue(any(edge.get("label") == "Approved relationship" for spec in diagram_specs for edge in spec.get("edges", [])))

        slide_pack_text = (workspace / "outputs" / "slide-pack.md").read_text(encoding="utf-8").lower()
        self.assertIn("linked requirement ids:", slide_pack_text)
        self.assertIn("rfp response intent:", slide_pack_text)
        self.assertIn("subtitle:", slide_pack_text)

        coverage_matrix_text = (workspace / "outputs" / "coverage-matrix.md").read_text(encoding="utf-8").lower()
        self.assertIn("slide references:", coverage_matrix_text)
        self.assertNotIn("pending copilot drafting", coverage_matrix_text)
        self.assertRegex(coverage_matrix_text, r"\| (covered|partial|not covered|assumption-based) \|")

        visual_plan_text = (workspace / "outputs" / "visual-plan.md").read_text(encoding="utf-8").lower()
        self.assertIn("visual decision source", visual_plan_text)
        self.assertIn("plain text labels only", visual_plan_text)
        self.assertIn("no diagram family or diagram count is mandatory", visual_plan_text)

        self.assertEqual(visual_result.phase, "phase_5_visuals_and_diagrams")
        final_status = json.loads(final_result.workflow_status_path.read_text(encoding="utf-8"))
        self.assertIsNone(final_status["current_phase"])
        self.assertIsNone(final_status["current_agent_role"])
        self.assertTrue(final_status["final_ready"])
        self.assertEqual(
            final_status["approved_artifact_hashes"]["phase_6_red_team_and_revision"]["final_review_sha256"],
            final_review_digest_for_workspace(workspace),
        )

    def test_phase_three_approval_refuses_an_unreviewed_response_model(self) -> None:
        temp_dir, workspace = self.prepare_phase_one_workspace()
        self.addCleanup(temp_dir.cleanup)

        approve_current_phase(workspace)
        run_phase(workspace, "phase_2_requirement_framing")
        approve_current_phase(workspace)
        run_phase(workspace, "phase_3_assumptions")

        with self.assertRaisesRegex(RuntimeError, "response_review_status must be completed"):
            approve_current_phase(workspace)

    def test_phase_four_approval_refuses_an_unwritten_llm_slide_pack(self) -> None:
        temp_dir, workspace = self.prepare_phase_one_workspace()
        self.addCleanup(temp_dir.cleanup)

        approve_current_phase(workspace)
        run_phase(workspace, "phase_2_requirement_framing")
        approve_current_phase(workspace)
        run_phase(workspace, "phase_3_assumptions")
        self.complete_solution_review(workspace)
        approve_current_phase(workspace)
        run_phase(workspace, "phase_4_slide_strategy_and_drafting")

        with self.assertRaisesRegex(RuntimeError, "Slide Strategist must author"):
            approve_current_phase(workspace)

    def test_phase_five_approval_rejects_untraceable_llm_diagram_content(self) -> None:
        temp_dir, workspace = self.prepare_phase_one_workspace()
        self.addCleanup(temp_dir.cleanup)

        approve_current_phase(workspace)
        run_phase(workspace, "phase_2_requirement_framing")
        approve_current_phase(workspace)
        run_phase(workspace, "phase_3_assumptions")
        self.complete_solution_review(workspace)
        approve_current_phase(workspace)
        run_phase(workspace, "phase_4_slide_strategy_and_drafting")
        self.complete_slide_draft(workspace)
        approve_current_phase(workspace)
        run_phase(workspace, "phase_5_visuals_and_diagrams")
        self.complete_visual_review(workspace, include_diagram=True)

        model_path = workspace / "outputs" / "response-model.json"
        model = json.loads(model_path.read_text(encoding="utf-8"))
        model["diagram_specs"][0]["nodes"][0]["source_requirement_ids"] = ["REQ-999"]
        model_path.write_text(json.dumps(model, indent=2), encoding="utf-8")

        with self.assertRaisesRegex(RuntimeError, "unknown requirement"):
            approve_current_phase(workspace)

    def test_phase_five_approval_requires_a_visual_decision_for_every_slide(self) -> None:
        temp_dir, workspace = self.prepare_phase_one_workspace()
        self.addCleanup(temp_dir.cleanup)

        approve_current_phase(workspace)
        run_phase(workspace, "phase_2_requirement_framing")
        approve_current_phase(workspace)
        run_phase(workspace, "phase_3_assumptions")
        self.complete_solution_review(workspace)
        approve_current_phase(workspace)
        run_phase(workspace, "phase_4_slide_strategy_and_drafting")
        self.complete_slide_draft(workspace)
        approve_current_phase(workspace)
        run_phase(workspace, "phase_5_visuals_and_diagrams")

        with self.assertRaisesRegex(RuntimeError, "visual decision for every approved slide"):
            approve_current_phase(workspace)

    def test_phase_four_rechecks_the_approved_response_model(self) -> None:
        temp_dir, workspace = self.prepare_phase_one_workspace()
        self.addCleanup(temp_dir.cleanup)

        approve_current_phase(workspace)
        run_phase(workspace, "phase_2_requirement_framing")
        approve_current_phase(workspace)
        run_phase(workspace, "phase_3_assumptions")
        self.complete_solution_review(workspace)
        approve_current_phase(workspace)

        model_path = workspace / "outputs" / "response-model.json"
        model = json.loads(model_path.read_text(encoding="utf-8"))
        model["response_review_status"] = "unreviewed"
        model_path.write_text(json.dumps(model, indent=2), encoding="utf-8")

        with self.assertRaisesRegex(RuntimeError, "approved Phase 3 artifacts changed"):
            run_phase(workspace, "phase_4_slide_strategy_and_drafting")

    def test_phase_four_rejects_response_decisions_changed_after_phase_three_approval(self) -> None:
        temp_dir, workspace = self.prepare_phase_one_workspace()
        self.addCleanup(temp_dir.cleanup)

        approve_current_phase(workspace)
        run_phase(workspace, "phase_2_requirement_framing")
        approve_current_phase(workspace)
        run_phase(workspace, "phase_3_assumptions")
        self.complete_solution_review(workspace)
        approve_current_phase(workspace)

        model_path = workspace / "outputs" / "response-model.json"
        model = json.loads(model_path.read_text(encoding="utf-8"))
        model["response_decisions"][0]["statement"] = "A valid but unreviewed changed response decision."
        model_path.write_text(json.dumps(model, indent=2), encoding="utf-8")

        with self.assertRaisesRegex(RuntimeError, "approved Phase 3 artifacts changed"):
            run_phase(workspace, "phase_4_slide_strategy_and_drafting")

    def test_phase_five_rejects_slide_pack_changed_after_phase_four_approval(self) -> None:
        temp_dir, workspace = self.prepare_phase_one_workspace()
        self.addCleanup(temp_dir.cleanup)

        approve_current_phase(workspace)
        run_phase(workspace, "phase_2_requirement_framing")
        approve_current_phase(workspace)
        run_phase(workspace, "phase_3_assumptions")
        self.complete_solution_review(workspace)
        approve_current_phase(workspace)
        run_phase(workspace, "phase_4_slide_strategy_and_drafting")
        self.complete_slide_draft(workspace)
        approve_current_phase(workspace)

        slide_path = workspace / "outputs" / "slide-pack.md"
        slide_path.write_text(slide_path.read_text(encoding="utf-8") + "\n", encoding="utf-8")

        with self.assertRaisesRegex(RuntimeError, "approved Phase 4 slide pack changed"):
            run_phase(workspace, "phase_5_visuals_and_diagrams")

    def test_phase_six_rejects_visual_decisions_changed_after_phase_five_approval(self) -> None:
        temp_dir, workspace = self.prepare_phase_one_workspace()
        self.addCleanup(temp_dir.cleanup)

        approve_current_phase(workspace)
        run_phase(workspace, "phase_2_requirement_framing")
        approve_current_phase(workspace)
        run_phase(workspace, "phase_3_assumptions")
        self.complete_solution_review(workspace)
        approve_current_phase(workspace)
        run_phase(workspace, "phase_4_slide_strategy_and_drafting")
        self.complete_slide_draft(workspace)
        approve_current_phase(workspace)
        run_phase(workspace, "phase_5_visuals_and_diagrams")
        self.complete_visual_review(workspace)
        approve_current_phase(workspace)

        model_path = workspace / "outputs" / "response-model.json"
        model = json.loads(model_path.read_text(encoding="utf-8"))
        model["visual_decisions"][0]["rationale"] = "A valid but unreviewed changed rationale."
        model_path.write_text(json.dumps(model, indent=2), encoding="utf-8")

        with self.assertRaisesRegex(RuntimeError, "approved Phase 5 visual artifacts changed"):
            run_phase(workspace, "phase_6_red_team_and_revision")

    def test_phase_six_rejects_derived_diagram_artifacts_changed_after_phase_five_approval(self) -> None:
        temp_dir, workspace = self.prepare_phase_one_workspace()
        self.addCleanup(temp_dir.cleanup)
        approve_current_phase(workspace)
        run_phase(workspace, "phase_2_requirement_framing")
        approve_current_phase(workspace)
        run_phase(workspace, "phase_3_assumptions")
        self.complete_solution_review(workspace)
        approve_current_phase(workspace)
        run_phase(workspace, "phase_4_slide_strategy_and_drafting")
        self.complete_slide_draft(workspace)
        approve_current_phase(workspace)
        run_phase(workspace, "phase_5_visuals_and_diagrams")
        self.complete_visual_review(workspace)
        approve_current_phase(workspace)
        stale = workspace / "outputs" / "diagrams" / "stale" / "old.md"
        stale.parent.mkdir()
        stale.write_text("stale\n", encoding="utf-8")

        with self.assertRaisesRegex(RuntimeError, "approved Phase 5 visual artifacts changed"):
            run_phase(workspace, "phase_6_red_team_and_revision")

    def test_final_approval_rejects_reviews_stale_against_the_final_slide_pack(self) -> None:
        temp_dir, workspace = self.prepare_phase_one_workspace()
        self.addCleanup(temp_dir.cleanup)

        approve_current_phase(workspace)
        run_phase(workspace, "phase_2_requirement_framing")
        approve_current_phase(workspace)
        run_phase(workspace, "phase_3_assumptions")
        self.complete_solution_review(workspace)
        approve_current_phase(workspace)
        run_phase(workspace, "phase_4_slide_strategy_and_drafting")
        self.complete_slide_draft(workspace)
        approve_current_phase(workspace)
        run_phase(workspace, "phase_5_visuals_and_diagrams")
        self.complete_visual_review(workspace)
        approve_current_phase(workspace)
        run_phase(workspace, "phase_6_red_team_and_revision")
        self.complete_red_team_review(workspace)

        model_path = workspace / "outputs" / "response-model.json"
        model = json.loads(model_path.read_text(encoding="utf-8"))
        model["coverage_review"]["reviewed_artifact_sha256"] = "0" * 64
        model_path.write_text(json.dumps(model, indent=2), encoding="utf-8")

        with self.assertRaisesRegex(RuntimeError, "reviewed final artifacts changed"):
            approve_current_phase(workspace)

    def test_final_approval_rejects_mutated_approved_phase_artifacts_even_when_reviews_are_refreshed(self) -> None:
        temp_dir, workspace = self.prepare_phase_one_workspace()
        self.addCleanup(temp_dir.cleanup)
        approve_current_phase(workspace)
        run_phase(workspace, "phase_2_requirement_framing")
        approve_current_phase(workspace)
        run_phase(workspace, "phase_3_assumptions")
        self.complete_solution_review(workspace)
        approve_current_phase(workspace)
        run_phase(workspace, "phase_4_slide_strategy_and_drafting")
        self.complete_slide_draft(workspace)
        approve_current_phase(workspace)
        run_phase(workspace, "phase_5_visuals_and_diagrams")
        self.complete_visual_review(workspace)
        approve_current_phase(workspace)
        run_phase(workspace, "phase_6_red_team_and_revision")

        model_path = workspace / "outputs" / "response-model.json"
        model = json.loads(model_path.read_text(encoding="utf-8"))
        model["response_decisions"][0]["statement"] = ""
        model["visual_decisions"][0]["rationale"] = "Changed after approval."
        model_path.write_text(json.dumps(model, indent=2), encoding="utf-8")
        self.complete_red_team_review(workspace)

        with self.assertRaisesRegex(RuntimeError, "approved Phase 3 artifacts changed"):
            approve_current_phase(workspace)

    def test_final_approval_revalidates_response_decisions_even_if_the_editable_hash_is_replaced(self) -> None:
        temp_dir, workspace = self.prepare_phase_one_workspace()
        self.addCleanup(temp_dir.cleanup)
        approve_current_phase(workspace)
        run_phase(workspace, "phase_2_requirement_framing")
        approve_current_phase(workspace)
        run_phase(workspace, "phase_3_assumptions")
        self.complete_solution_review(workspace)
        approve_current_phase(workspace)
        run_phase(workspace, "phase_4_slide_strategy_and_drafting")
        self.complete_slide_draft(workspace)
        approve_current_phase(workspace)
        run_phase(workspace, "phase_5_visuals_and_diagrams")
        self.complete_visual_review(workspace)
        approve_current_phase(workspace)
        run_phase(workspace, "phase_6_red_team_and_revision")

        model_path = workspace / "outputs" / "response-model.json"
        model = json.loads(model_path.read_text(encoding="utf-8"))
        model["response_decisions"][0]["statement"] = ""
        model_path.write_text(json.dumps(model, indent=2), encoding="utf-8")
        status_path = workspace / "outputs" / "review" / "workflow-status.json"
        status = json.loads(status_path.read_text(encoding="utf-8"))
        status["approved_artifact_hashes"]["phase_3_assumptions"]["response_and_assumptions_sha256"] = phase_three_digest(model)
        status_path.write_text(json.dumps(status, indent=2), encoding="utf-8")
        self.complete_red_team_review(workspace)

        with self.assertRaisesRegex(RuntimeError, "response decision DEC-001 statement must be non-empty text"):
            approve_current_phase(workspace)

    def test_final_status_counts_open_beacon_warnings(self) -> None:
        temp_dir, workspace = self.prepare_phase_one_workspace()
        self.addCleanup(temp_dir.cleanup)
        approve_current_phase(workspace)
        run_phase(workspace, "phase_2_requirement_framing")
        approve_current_phase(workspace)
        run_phase(workspace, "phase_3_assumptions")
        self.complete_solution_review(workspace)
        approve_current_phase(workspace)
        run_phase(workspace, "phase_4_slide_strategy_and_drafting")
        self.complete_slide_draft(workspace)
        approve_current_phase(workspace)
        run_phase(workspace, "phase_5_visuals_and_diagrams")
        self.complete_visual_review(workspace)
        approve_current_phase(workspace)
        run_phase(workspace, "phase_6_red_team_and_revision")
        self.complete_red_team_review(workspace)

        model_path = workspace / "outputs" / "response-model.json"
        model = json.loads(model_path.read_text(encoding="utf-8"))
        model["red_flag_audit"]["findings"] = [
            {
                "flag_id": "RF-001",
                "severity": "warning",
                "statement": "A reviewed warning remains open.",
                "linked_requirement_ids": ["REQ-001"],
                "resolution_status": "open",
            }
        ]
        model_path.write_text(json.dumps(model, indent=2), encoding="utf-8")

        status_path = approve_current_phase(workspace)
        status = json.loads(status_path.read_text(encoding="utf-8"))

        self.assertEqual(status["warning_red_flag_count"], 1)

    def test_blocked_final_approval_persists_recomputed_blocker_counts(self) -> None:
        temp_dir, workspace = self.prepare_phase_one_workspace()
        self.addCleanup(temp_dir.cleanup)
        approve_current_phase(workspace)
        run_phase(workspace, "phase_2_requirement_framing")
        approve_current_phase(workspace)
        run_phase(workspace, "phase_3_assumptions")
        self.complete_solution_review(workspace)
        approve_current_phase(workspace)
        run_phase(workspace, "phase_4_slide_strategy_and_drafting")
        self.complete_slide_draft(workspace)
        approve_current_phase(workspace)
        run_phase(workspace, "phase_5_visuals_and_diagrams")
        self.complete_visual_review(workspace)
        approve_current_phase(workspace)
        run_phase(workspace, "phase_6_red_team_and_revision")
        self.complete_red_team_review(workspace)

        model_path = workspace / "outputs" / "response-model.json"
        model = json.loads(model_path.read_text(encoding="utf-8"))
        model["coverage_review"]["entries"][0]["status"] = "partial"
        model_path.write_text(json.dumps(model, indent=2), encoding="utf-8")

        with self.assertRaisesRegex(RuntimeError, "blocking red flags"):
            approve_current_phase(workspace)

        status = json.loads(
            (workspace / "outputs" / "review" / "workflow-status.json").read_text(encoding="utf-8")
        )
        self.assertEqual(status["coverage_blocker_count"], 1)
        self.assertEqual(status["blocking_red_flag_count"], 1)
        self.assertTrue(status["user_confirmation_required"])

    def test_final_approval_regenerates_requirements_and_assumptions_from_the_approved_model(self) -> None:
        temp_dir, workspace = self.prepare_phase_one_workspace()
        self.addCleanup(temp_dir.cleanup)
        approve_current_phase(workspace)
        run_phase(workspace, "phase_2_requirement_framing")
        approve_current_phase(workspace)
        run_phase(workspace, "phase_3_assumptions")
        self.complete_solution_review(workspace)
        approve_current_phase(workspace)
        run_phase(workspace, "phase_4_slide_strategy_and_drafting")
        self.complete_slide_draft(workspace)
        approve_current_phase(workspace)
        run_phase(workspace, "phase_5_visuals_and_diagrams")
        self.complete_visual_review(workspace)
        approve_current_phase(workspace)
        run_phase(workspace, "phase_6_red_team_and_revision")
        self.complete_red_team_review(workspace)

        requirements_path = workspace / "outputs" / "requirements.md"
        assumptions_path = workspace / "outputs" / "assumptions.md"
        requirements_path.write_text("unsupported requirements text", encoding="utf-8")
        assumptions_path.write_text("unsupported assumptions text", encoding="utf-8")

        approve_current_phase(workspace)

        self.assertNotIn("unsupported", requirements_path.read_text(encoding="utf-8"))
        self.assertEqual(assumptions_path.read_text(encoding="utf-8"), "Assumptions\n")

    def test_later_phases_consume_approved_response_model(self) -> None:
        temp_dir, workspace = self.prepare_phase_one_workspace()
        self.addCleanup(temp_dir.cleanup)
        approve_current_phase(workspace)
        run_phase(workspace, "phase_2_requirement_framing")
        approve_current_phase(workspace)
        run_phase(workspace, "phase_3_assumptions")
        self.complete_solution_review(workspace)
        approve_current_phase(workspace)
        run_phase(workspace, "phase_4_slide_strategy_and_drafting")
        self.complete_slide_draft(workspace)
        approve_current_phase(workspace)
        run_phase(workspace, "phase_5_visuals_and_diagrams")
        self.complete_visual_review(workspace, include_diagram=True)
        approve_current_phase(workspace)

        diagram_specs_text = (workspace / "outputs" / "diagrams" / "diagram-specs.json").read_text(encoding="utf-8")
        self.assertIn("Element B", diagram_specs_text)

    def test_phase_six_never_replaces_llm_authored_content_with_a_deterministic_rewrite(self) -> None:
        temp_dir, workspace = self.prepare_phase_one_workspace()
        self.addCleanup(temp_dir.cleanup)

        approve_current_phase(workspace)
        run_phase(workspace, "phase_2_requirement_framing")
        approve_current_phase(workspace)
        run_phase(workspace, "phase_3_assumptions")
        self.complete_solution_review(workspace)
        approve_current_phase(workspace)
        run_phase(workspace, "phase_4_slide_strategy_and_drafting")
        self.complete_slide_draft(workspace)
        weak_slide_pack = workspace / "outputs" / "slide-pack.md"
        weak_text = weak_slide_pack.read_text(encoding="utf-8").replace(
            "The reviewed response decisions address the approved requirements using only current-RFP evidence.",
            "We will leverage best practices.",
        )
        weak_slide_pack.write_text(weak_text, encoding="utf-8")
        approve_current_phase(workspace)
        run_phase(workspace, "phase_5_visuals_and_diagrams")
        self.complete_visual_review(workspace)
        approve_current_phase(workspace)
        phase_result = run_phase(workspace, "phase_6_red_team_and_revision")

        final_slide_pack = weak_slide_pack.read_text(encoding="utf-8")
        self.assertEqual(final_slide_pack, weak_text)
        findings_text = (workspace / "outputs" / "review" / "red-team-findings.md").read_text(encoding="utf-8").lower()
        self.assertIn("deterministic runtime checks do not rewrite response content", findings_text)
        coverage_text = (workspace / "outputs" / "coverage-matrix.md").read_text(encoding="utf-8").lower()
        self.assertIn("slide references:", coverage_text)
        created = {path.relative_to(workspace).as_posix() for path in phase_result.created_paths}
        self.assertEqual(
            created,
            {"outputs/review/red-team-findings.md", "outputs/coverage-matrix.md"},
        )

    def test_phase_five_rejects_editor_slide_edits_after_phase_four_approval(self) -> None:
        temp_dir, workspace = self.prepare_phase_one_workspace()
        self.addCleanup(temp_dir.cleanup)

        approve_current_phase(workspace)
        run_phase(workspace, "phase_2_requirement_framing")
        approve_current_phase(workspace)
        run_phase(workspace, "phase_3_assumptions")
        self.complete_solution_review(workspace)
        approve_current_phase(workspace)
        run_phase(workspace, "phase_4_slide_strategy_and_drafting")
        self.complete_slide_draft(workspace)
        approve_current_phase(workspace)
        run_phase(workspace, "phase_5_visuals_and_diagrams")

        slide_pack_path = workspace / "outputs" / "slide-pack.md"
        custom_slide = """
## Slide 99: Custom Outcome Deep Dive
Subtitle: Preserved editor-authored content
RFP response intent: Keep an operator-authored slide that adds valid detail without breaking traceability.
Linked requirement IDs: REQ-004
Linked response decision IDs: DEC-004
Recommended visual: None

Content:
The response sequences outcome B around the approved gates so the operator-authored detail remains traceable.
""".strip()
        slide_pack_path.write_text(slide_pack_path.read_text(encoding="utf-8") + "\n\n" + custom_slide + "\n", encoding="utf-8")

        with self.assertRaisesRegex(RuntimeError, "approved Phase 4 slide pack changed"):
            approve_current_phase(workspace)

    def test_phase_six_semantic_coverage_blocks_a_partial_final_pack(self) -> None:
        temp_dir, workspace = self.prepare_phase_one_workspace()
        self.addCleanup(temp_dir.cleanup)

        approve_current_phase(workspace)
        run_phase(workspace, "phase_2_requirement_framing")
        approve_current_phase(workspace)
        run_phase(workspace, "phase_3_assumptions")
        self.complete_solution_review(workspace)
        approve_current_phase(workspace)
        run_phase(workspace, "phase_4_slide_strategy_and_drafting")
        self.complete_slide_draft(workspace)
        approve_current_phase(workspace)
        run_phase(workspace, "phase_5_visuals_and_diagrams")
        self.complete_visual_review(workspace)
        approve_current_phase(workspace)
        run_phase(workspace, "phase_6_red_team_and_revision")
        self.complete_red_team_review(workspace)

        model_path = workspace / "outputs" / "response-model.json"
        model = json.loads(model_path.read_text(encoding="utf-8"))
        model["coverage_review"]["entries"][0]["status"] = "partial"
        model["coverage_review"]["entries"][0]["reasoning"] = (
            "The final pack only partially answers this requirement."
        )
        model["coverage_review"]["entries"][0]["evidence_quotes"] = []
        model_path.write_text(json.dumps(model, indent=2), encoding="utf-8")

        with self.assertRaisesRegex(RuntimeError, "blocking red flags"):
            approve_current_phase(workspace)

    def test_reopen_phase_invalidates_the_target_and_all_downstream_approvals(self) -> None:
        temp_dir, workspace = self.prepare_phase_one_workspace()
        self.addCleanup(temp_dir.cleanup)
        approve_current_phase(workspace)
        run_phase(workspace, "phase_2_requirement_framing")
        approve_current_phase(workspace)
        run_phase(workspace, "phase_3_assumptions")
        self.complete_solution_review(workspace)
        approve_current_phase(workspace)
        run_phase(workspace, "phase_4_slide_strategy_and_drafting")
        self.complete_slide_draft(workspace)
        approve_current_phase(workspace)
        run_phase(workspace, "phase_5_visuals_and_diagrams")
        self.complete_visual_review(workspace)
        approve_current_phase(workspace)

        status_path = reopen_phase(workspace, "phase_4_slide_strategy_and_drafting")
        status = json.loads(status_path.read_text(encoding="utf-8"))
        self.assertEqual(status["next_phase"], "phase_4_slide_strategy_and_drafting")
        self.assertFalse(status["final_ready"])
        self.assertEqual(status["approved_phases"], list(PHASE_SEQUENCE[:3]))
        self.assertEqual(set(status["approved_artifact_hashes"]), set(PHASE_SEQUENCE[:3]))
        self.assertFalse((workspace / "outputs" / "slide-pack.md").exists())
        self.assertFalse((workspace / "outputs" / "visual-plan.md").exists())
        run_phase(workspace, "phase_4_slide_strategy_and_drafting")

    def test_phase_five_approval_removes_stale_diagram_files_when_no_visual_is_approved(self) -> None:
        temp_dir, workspace = self.prepare_phase_one_workspace()
        self.addCleanup(temp_dir.cleanup)

        approve_current_phase(workspace)
        run_phase(workspace, "phase_2_requirement_framing")
        approve_current_phase(workspace)
        run_phase(workspace, "phase_3_assumptions")
        self.complete_solution_review(workspace)
        approve_current_phase(workspace)
        run_phase(workspace, "phase_4_slide_strategy_and_drafting")
        self.complete_slide_draft(workspace)
        approve_current_phase(workspace)
        run_phase(workspace, "phase_5_visuals_and_diagrams")

        diagrams_dir = workspace / "outputs" / "diagrams"
        stale_path = diagrams_dir / "01-stale-view.md"
        stale_path.write_text("stale\n", encoding="utf-8")
        nested_stale_path = diagrams_dir / "stale" / "old.md"
        nested_stale_path.parent.mkdir()
        nested_stale_path.write_text("nested stale\n", encoding="utf-8")
        self.complete_visual_review(workspace)
        approve_current_phase(workspace)

        final_diagrams = sorted(path.name for path in diagrams_dir.glob("*.md"))
        self.assertEqual(final_diagrams, [])
        self.assertFalse(nested_stale_path.exists())

    def test_reanalyze_clears_stale_later_phase_artifacts(self) -> None:
        temp_dir, workspace = self.prepare_phase_one_workspace()
        self.addCleanup(temp_dir.cleanup)

        approve_current_phase(workspace)
        run_phase(workspace, "phase_2_requirement_framing")
        approve_current_phase(workspace)
        run_phase(workspace, "phase_3_assumptions")
        self.complete_solution_review(workspace)
        approve_current_phase(workspace)
        run_phase(workspace, "phase_4_slide_strategy_and_drafting")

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

    def test_phase_one_rejects_zero_source_fragments_even_if_status_is_tampered(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            workspace = Path(tmp) / "client-rfp"
            doctor_payload(workspace)
            (workspace / "inputs" / "raw" / "blank.txt").write_text("   \n\n", encoding="utf-8")
            analyze_workspace(workspace, title="Blank source")
            status_path = workspace / "outputs" / "review" / "workflow-status.json"
            status = json.loads(status_path.read_text(encoding="utf-8"))
            self.assertGreater(status["blocking_red_flag_count"], 0)
            status["blocking_red_flag_count"] = 0
            status_path.write_text(json.dumps(status, indent=2), encoding="utf-8")

            with self.assertRaisesRegex(RuntimeError, "no source fragments"):
                approve_current_phase(workspace)

    def test_prompt_files_and_tasks_enforce_phased_runtime_flow(self) -> None:
        repo_root = Path(__file__).resolve().parent.parent
        readme = (repo_root / "README.md").read_text(encoding="utf-8").lower()
        agents = (repo_root / "AGENTS.md").read_text(encoding="utf-8").lower()
        front_door = (repo_root / "agents" / "rfp-architect.md").read_text(encoding="utf-8").lower()
        requirements_analyst = (repo_root / "agents" / "requirements-analyst.md").read_text(encoding="utf-8").lower()
        slide_strategist = (repo_root / "agents" / "slide-strategist.md").read_text(encoding="utf-8").lower()
        copilot_instructions = (repo_root / ".github" / "copilot-instructions.md").read_text(encoding="utf-8").lower()
        phase_one_prompt = (repo_root / ".github" / "prompts" / "phase-01-extraction-review.prompt.md").read_text(encoding="utf-8").lower()
        phase_two_prompt = (repo_root / ".github" / "prompts" / "phase-02-requirement-framing.prompt.md").read_text(encoding="utf-8").lower()
        phase_four_prompt = (repo_root / ".github" / "prompts" / "phase-04-slide-strategy-and-drafting.prompt.md").read_text(encoding="utf-8").lower()
        phase_five_prompt = (repo_root / ".github" / "prompts" / "phase-05-visuals-and-diagrams.prompt.md").read_text(encoding="utf-8").lower()
        vscode_settings = (repo_root / ".vscode" / "settings.json").read_text(encoding="utf-8").lower()
        vscode_tasks = (repo_root / ".vscode" / "tasks.json").read_text(encoding="utf-8").lower()
        parser = build_parser()

        self.assertIn("local, evidence-first rfp response toolkit", readme)
        self.assertIn("prompt files", readme)
        self.assertIn("approve-phase", readme)
        self.assertIn("run-phase", readme)
        self.assertIn("clickable phase controls", readme)
        self.assertIn("complete one major phase, stop, approve it, then unlock the next phase", readme)
        self.assertIn("do not continue into the next major phase unless the user asks", agents)
        self.assertIn("do not run the full end-to-end specialist sequence from one vague prompt", front_door)
        self.assertNotIn("workflow-conductor", front_door)
        self.assertNotIn("storyboard-architect", front_door)
        self.assertIn("agent activation banner", copilot_instructions)
        self.assertNotIn("workflow conductor", copilot_instructions)
        self.assertNotIn("storyboard architect", copilot_instructions)
        self.assertIn("explicit user approval", copilot_instructions)
        self.assertIn("rewrite the whole target file", copilot_instructions)
        self.assertIn("atlas", phase_one_prompt)
        self.assertIn("announce the active agent", phase_one_prompt)
        self.assertIn("evidence-fragments.json", phase_two_prompt)
        self.assertIn("technical-requirements-review.json", phase_two_prompt)
        self.assertIn("before running", phase_two_prompt)
        self.assertIn("classify every source fragment", requirements_analyst)
        self.assertIn("do not use requirement keywords", requirements_analyst)
        self.assertIn("slide strategy and drafting", phase_four_prompt)
        self.assertIn("phase_4_slide_strategy_and_drafting", phase_four_prompt)
        self.assertIn("do not select or draft diagram content", phase_four_prompt)
        self.assertIn("avoid default first-person wording such as we", slide_strategist)
        self.assertIn("use bullets only where they improve scan value", slide_strategist)
        self.assertNotIn("prefer wording such as we will", slide_strategist)
        self.assertIn("no `<br>`", phase_five_prompt)
        self.assertIn("no diagram family or count is mandatory", phase_five_prompt)
        self.assertIn("chat.promptfiles", vscode_settings)
        self.assertIn("approve current phase", vscode_tasks)
        self.assertIn("run phase 5", vscode_tasks)
        self.assertNotIn("init workspace", vscode_tasks)
        self.assertNotIn("copilot-runbook", readme)
        self.assertNotIn("copilot-runbook", agents)
        self.assertFalse((repo_root / "prompts").exists())
        self.assertFalse((repo_root / "agents" / "workflow-conductor.md").exists())
        self.assertFalse((repo_root / "agents" / "storyboard-architect.md").exists())
        with redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
            parser.parse_args(["init-workspace", "workspace"])

    def test_slide_pack_scaffold_contains_style_rules_but_no_deterministic_slides(self) -> None:
        temp_dir, workspace = self.prepare_phase_one_workspace()
        self.addCleanup(temp_dir.cleanup)
        approve_current_phase(workspace)
        run_phase(workspace, "phase_2_requirement_framing")
        approve_current_phase(workspace)
        run_phase(workspace, "phase_3_assumptions")
        self.complete_solution_review(workspace)
        approve_current_phase(workspace)
        result = run_phase(workspace, "phase_4_slide_strategy_and_drafting")

        slide_pack_text = result.created_paths[0].read_text(encoding="utf-8").lower()
        self.assertIn("avoid default first-person phrasing such as we, our, or we'll", slide_pack_text)
        self.assertIn("prefer consulting-firm response wording", slide_pack_text)
        self.assertIn("use bullets only where they improve scan value", slide_pack_text)
        self.assertIn("keep short prose or speaker-ready text", slide_pack_text)
        self.assertNotIn("## slide", slide_pack_text)


if __name__ == "__main__":
    unittest.main()
