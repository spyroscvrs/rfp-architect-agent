import json
import tempfile
import unittest
from pathlib import Path

from rfp_architect.cli import doctor_payload
from rfp_architect.extraction import build_source_fragments
from rfp_architect.models import DocumentRecord
from rfp_architect.pipeline import analyze_workspace, approve_current_phase, run_phase


class AgenticRequirementExtractionTests(unittest.TestCase):
    def _complete_phase_one_source_pack_assessment(self, workspace: Path) -> None:
        extraction_recovery_path = workspace / "outputs" / "review" / "extraction-recovery.json"
        extraction_recovery = json.loads(extraction_recovery_path.read_text(encoding="utf-8"))
        if extraction_recovery.get("review_status") != "completed":
            rows = extraction_recovery.get("document_recovery_rows", [])
            for row in extraction_recovery.get("document_recovery_rows", []):
                row["reviewer_disposition"] = "accepted"
                row["reviewer_notes"] = (
                    "Reviewed for this test workspace and accepted as sufficient evidence for agent-led requirement framing."
                )
            overall_status = (
                "recovered-with-review"
                if any(row.get("recovery_mode") != "native-text" for row in rows)
                else "clean"
            )
            extraction_recovery["review_status"] = "completed"
            extraction_recovery["overall_status"] = overall_status
            extraction_recovery["rationale"] = (
                "The reviewed extraction paths are acceptable for this test workspace and any non-native recovery path was explicitly checked."
            )
            extraction_recovery_path.write_text(json.dumps(extraction_recovery, indent=2), encoding="utf-8")

        assessment_path = workspace / "outputs" / "review" / "source-pack-assessment.json"
        assessment = json.loads(assessment_path.read_text(encoding="utf-8"))
        discovered = assessment.get("discovered_document_paths", [])
        assessment.update(
            {
                "review_status": "completed",
                "pack_family": "full_primary_pack",
                "sufficiency_status": "sufficient",
                "rationale": "The test workspace contains enough primary source material to proceed into requirement framing.",
                "merge_guidance": "Use the discovered primary document set as the controlling source unless the test adds new amendment material.",
                "dense_annex_handling_notes": "No separate dense annex treatment is required for this test workspace.",
                "primary_document_paths": discovered,
                "amendment_document_paths": [],
                "clarification_document_paths": [],
                "dense_annex_document_paths": [],
                "missing_expected_documents": [],
            }
        )
        assessment_path.write_text(json.dumps(assessment, indent=2), encoding="utf-8")
        review_path = workspace / "working" / "technical-requirements-review.json"
        if review_path.exists():
            review = json.loads(review_path.read_text(encoding="utf-8"))
            review["source_pack_assessment_acknowledged"] = True
            review["pack_merge_notes"] = "The Phase 1 source-pack assessment was reviewed and no additional amendment merge handling is required for this test."
            review_path.write_text(json.dumps(review, indent=2), encoding="utf-8")

    def _prepare_supersession_review(self, workspace: Path, original_status: str) -> None:
        doctor_payload(workspace)
        (workspace / "inputs" / "raw" / "client-qa.md").write_text(
            "# Requirements\nCapability A is required at launch.\n# Client Q&A\nQuestion 1: Is capability A required at launch?\nClient Answer: No. Alternative B is acceptable for phase 1.\n",
            encoding="utf-8",
        )
        analyze_workspace(workspace, title="Q&A Supersession")
        fragments = json.loads(
            (workspace / "working" / "extracted" / "evidence-fragments.json").read_text(encoding="utf-8")
        )
        original = next(item for item in fragments if str(item["text"]).startswith("Capability A is required"))
        question = next(item for item in fragments if str(item["text"]).startswith("Question 1:"))
        answer = next(item for item in fragments if str(item["text"]).startswith("Client Answer:"))
        classifications = {
            original["fragment_id"]: "technical_requirement",
            question["fragment_id"]: "technical_question",
            answer["fragment_id"]: "client_answer",
        }
        review_path = workspace / "working" / "technical-requirements-review.json"
        review = json.loads(review_path.read_text(encoding="utf-8"))
        for disposition in review["fragment_dispositions"]:
            disposition["classification"] = classifications.get(disposition["fragment_id"], "technical_context")
            disposition["confidence"] = "high"
            disposition["reasoning"] = "Reviewed in source context."
        review["review_status"] = "completed"
        review["requirements"] = [
            {
                "req_id": "TECH-001",
                "kind": "explicit",
                "category": "domain-a",
                "text": "Provide capability A at launch.",
                "source_fragment_ids": [original["fragment_id"]],
                "status": original_status,
            },
            {
                "req_id": "TECH-002",
                "kind": "explicit",
                "category": "domain-a",
                "text": "Support alternative B during phase 1.",
                "source_fragment_ids": [question["fragment_id"], answer["fragment_id"]],
                "status": "active",
            },
        ]
        review["qa_resolutions"] = [
            {
                "resolution_id": "QA-001",
                "question_fragment_ids": [question["fragment_id"]],
                "answer_fragment_ids": [answer["fragment_id"]],
                "effect": "supersedes",
                "affected_requirement_ids": ["TECH-001"],
                "resulting_requirement_ids": ["TECH-002"],
                "reasoning": "The answer replaces the original capability obligation.",
            }
        ]
        review_path.write_text(json.dumps(review, indent=2), encoding="utf-8")

    def test_source_fragments_preserve_qa_lines_and_complete_table_rows(self) -> None:
        document = DocumentRecord(
            path="client-qa.md",
            suffix=".md",
            status="extracted",
            extraction_method="native-text",
            content="""
# Client Q&A
Question 12: Is capability A required at launch?
Client Answer: No. Alternative B is acceptable for phase 1.

| ID | Requirement | Mandatory |
| --- | --- | --- |
| T-01 | Explain how outcome C is achieved | Yes |
""".strip(),
        )

        fragments = build_source_fragments([document])

        question = next(item for item in fragments if item["text"].startswith("Question 12:"))
        answer = next(item for item in fragments if item["text"].startswith("Client Answer:"))
        table_row = next(item for item in fragments if item["fragment_type"] == "table_row")

        self.assertEqual(question["section"], "Client Q&A")
        self.assertEqual(answer["section"], "Client Q&A")
        self.assertEqual(table_row["table_headers"], ["ID", "Requirement", "Mandatory"])
        self.assertEqual(table_row["table_cells"], ["T-01", "Explain how outcome C is achieved", "Yes"])
        self.assertEqual(len({item["fragment_id"] for item in fragments}), len(fragments))

    def test_source_fragments_split_adjacent_prose_sentences_without_requirement_vocabulary(self) -> None:
        document = DocumentRecord(
            path="mixed-scope.md",
            suffix=".md",
            status="extracted",
            extraction_method="native-text",
            content=(
                "The current context includes item A and item B.\n"
                "Pricing is submitted separately in euros.\n"
                "Explain how outcome C is evidenced."
            ),
        )

        fragments = build_source_fragments([document])

        self.assertEqual(
            [item["text"] for item in fragments],
            [
                "The current context includes item A and item B.",
                "Pricing is submitted separately in euros.",
                "Explain how outcome C is evidenced.",
            ],
        )
        self.assertEqual([item["line_start"] for item in fragments], [1, 2, 3])
        self.assertEqual([item["line_end"] for item in fragments], [1, 2, 3])

    def test_analyze_writes_agent_review_scaffold_for_every_source_fragment(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            workspace = Path(tmp) / "client-rfp"
            doctor_payload(workspace)
            source = workspace / "inputs" / "raw" / "requirements.md"
            source.write_text(
                "# Domain A\nExplain how outcome A will be achieved.\n",
                encoding="utf-8",
            )

            analyze_workspace(workspace, title="Agentic Review")

            fragments_path = workspace / "working" / "extracted" / "evidence-fragments.json"
            review_path = workspace / "working" / "technical-requirements-review.json"
            fragments = json.loads(fragments_path.read_text(encoding="utf-8"))
            review = json.loads(review_path.read_text(encoding="utf-8"))

            self.assertTrue(fragments)
            self.assertEqual(review["schema_version"], 1)
            self.assertIn("technical_assumption", review["classification_options"])
            self.assertEqual(
                [item["fragment_id"] for item in review["fragment_dispositions"]],
                [item["fragment_id"] for item in fragments],
            )
            self.assertTrue(all(item["classification"] == "unreviewed" for item in review["fragment_dispositions"]))
            self.assertEqual(review["requirements"], [])
            self.assertEqual(review["qa_resolutions"], [])
            self.assertFalse(review["source_pack_assessment_acknowledged"])
            self.assertEqual(review["pack_merge_notes"], "")
            self.assertEqual(review["qa_effect_options"], ["clarifies", "modifies", "supersedes", "adds", "no_change"])
            self.assertIn("source_fragment_ids", review["requirement_contract"]["required_fields"])
            self.assertIn("signal_source_fragment_ids", review["implied_requirement_contract"]["required_fields"])
            self.assertIn("response_implication", review["implied_requirement_contract"]["required_fields"])
            self.assertIn("resulting_requirement_ids", review["qa_resolution_contract"]["required_fields"])
            self.assertIn("review_batches", review)
            self.assertTrue(review["review_batches"])
            self.assertEqual(
                [batch["batch_id"] for batch in review["review_batches"]],
                [f"BATCH-{index:03d}" for index in range(1, len(review["review_batches"]) + 1)],
            )
            self.assertEqual(
                [fragment_id for batch in review["review_batches"] for fragment_id in batch["fragment_ids"]],
                [item["fragment_id"] for item in fragments],
            )
            self.assertTrue(all(batch["review_status"] == "unreviewed" for batch in review["review_batches"]))
            self.assertTrue(all("suggested_classification" not in batch for batch in review["review_batches"]))

    def test_phase_two_refuses_an_unreviewed_agent_classification(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            workspace = Path(tmp) / "client-rfp"
            doctor_payload(workspace)
            (workspace / "inputs" / "raw" / "requirements.md").write_text(
                "Describe the proposed deployment topology.",
                encoding="utf-8",
            )
            analyze_workspace(workspace, title="Agentic Review")
            self._complete_phase_one_source_pack_assessment(workspace)
            approve_current_phase(workspace)

            with self.assertRaisesRegex(RuntimeError, "technical-requirements-review.json.*unreviewed"):
                run_phase(workspace, "phase_2_requirement_framing")

    def test_phase_two_requires_source_pack_assessment_acknowledgement(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            workspace = Path(tmp) / "client-rfp"
            doctor_payload(workspace)
            (workspace / "inputs" / "raw" / "requirements.md").write_text(
                "Describe the proposed deployment topology.",
                encoding="utf-8",
            )
            analyze_workspace(workspace, title="Agentic Review")
            self._complete_phase_one_source_pack_assessment(workspace)

            review_path = workspace / "working" / "technical-requirements-review.json"
            review = json.loads(review_path.read_text(encoding="utf-8"))
            for disposition in review["fragment_dispositions"]:
                disposition["classification"] = "technical_requirement"
                disposition["confidence"] = "high"
                disposition["reasoning"] = "Reviewed in source context."
            fragment_id = review["fragment_dispositions"][0]["fragment_id"]
            review["review_status"] = "completed"
            review["requirements"] = [
                {
                    "req_id": "TECH-001",
                    "kind": "explicit",
                    "category": "domain-a",
                    "text": "Describe the proposed deployment topology.",
                    "source_fragment_ids": [fragment_id],
                    "confidence": "high",
                    "status": "active",
                }
            ]
            review["source_pack_assessment_acknowledged"] = False
            review["pack_merge_notes"] = ""
            review_path.write_text(json.dumps(review, indent=2), encoding="utf-8")

            approve_current_phase(workspace)
            with self.assertRaisesRegex(RuntimeError, "source-pack assessment"):
                run_phase(workspace, "phase_2_requirement_framing")

    def test_phase_two_rejects_review_batches_that_do_not_cover_every_fragment_once(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            workspace = Path(tmp) / "client-rfp"
            doctor_payload(workspace)
            (workspace / "inputs" / "raw" / "requirements.md").write_text(
                "Describe the proposed deployment topology.\nExplain resilience controls.\n",
                encoding="utf-8",
            )
            analyze_workspace(workspace, title="Agentic Review")
            self._complete_phase_one_source_pack_assessment(workspace)

            review_path = workspace / "working" / "technical-requirements-review.json"
            review = json.loads(review_path.read_text(encoding="utf-8"))
            fragment_id = review["fragment_dispositions"][0]["fragment_id"]
            for index, disposition in enumerate(review["fragment_dispositions"]):
                disposition["classification"] = "technical_requirement" if index == 0 else "technical_context"
                disposition["confidence"] = "high"
                disposition["reasoning"] = "Reviewed in source context."
            review["review_status"] = "completed"
            review["requirements"] = [
                {
                    "req_id": "TECH-001",
                    "kind": "explicit",
                    "category": "domain-a",
                    "text": "Describe the proposed deployment topology.",
                    "source_fragment_ids": [fragment_id],
                    "confidence": "high",
                    "status": "active",
                }
            ]
            review["review_batches"] = [
                {
                    "batch_id": "BATCH-001",
                    "document_path": "requirements.md",
                    "fragment_ids": [fragment_id],
                    "fragment_count": 1,
                    "line_start": 1,
                    "line_end": 1,
                    "review_status": "completed",
                }
            ]
            review_path.write_text(json.dumps(review, indent=2), encoding="utf-8")

            approve_current_phase(workspace)
            with self.assertRaisesRegex(RuntimeError, "review_batches must cover every source fragment exactly once"):
                run_phase(workspace, "phase_2_requirement_framing")

    def test_phase_two_rejects_semantic_hints_in_review_batches(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            workspace = Path(tmp) / "client-rfp"
            doctor_payload(workspace)
            (workspace / "inputs" / "raw" / "requirements.md").write_text(
                "Describe the proposed deployment topology.\n",
                encoding="utf-8",
            )
            analyze_workspace(workspace, title="Agentic Review")
            self._complete_phase_one_source_pack_assessment(workspace)

            review_path = workspace / "working" / "technical-requirements-review.json"
            review = json.loads(review_path.read_text(encoding="utf-8"))
            fragment_id = review["fragment_dispositions"][0]["fragment_id"]
            for disposition in review["fragment_dispositions"]:
                disposition["classification"] = "technical_requirement"
                disposition["confidence"] = "high"
                disposition["reasoning"] = "Reviewed in source context."
            review["review_status"] = "completed"
            review["requirements"] = [
                {
                    "req_id": "TECH-001",
                    "kind": "explicit",
                    "category": "domain-a",
                    "text": "Describe the proposed deployment topology.",
                    "source_fragment_ids": [fragment_id],
                    "confidence": "high",
                    "status": "active",
                }
            ]
            review["review_batches"][0]["review_status"] = "completed"
            review["review_batches"][0]["suggested_classification"] = "technical_requirement"
            review_path.write_text(json.dumps(review, indent=2), encoding="utf-8")

            approve_current_phase(workspace)
            with self.assertRaisesRegex(RuntimeError, "review_batches must stay organizational only"):
                run_phase(workspace, "phase_2_requirement_framing")

    def test_phase_two_uses_agent_classification_without_requirement_keywords(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            workspace = Path(tmp) / "client-rfp"
            doctor_payload(workspace)
            (workspace / "inputs" / "raw" / "requirements.md").write_text(
                "# Domain A\nExplain how outcome A will be achieved.\n",
                encoding="utf-8",
            )
            analyze_workspace(workspace, title="Agentic Review")

            fragments = json.loads(
                (workspace / "working" / "extracted" / "evidence-fragments.json").read_text(encoding="utf-8")
            )
            target = next(item for item in fragments if item["fragment_type"] == "paragraph")
            review_path = workspace / "working" / "technical-requirements-review.json"
            review = json.loads(review_path.read_text(encoding="utf-8"))
            for disposition in review["fragment_dispositions"]:
                disposition["classification"] = (
                    "technical_requirement" if disposition["fragment_id"] == target["fragment_id"] else "technical_context"
                )
                disposition["confidence"] = "high"
                disposition["reasoning"] = "Reviewed in source context."
            review["review_status"] = "completed"
            review["requirements"] = [
                {
                    "req_id": "TECH-001",
                    "kind": "explicit",
                    "category": "domain-a",
                    "text": "Explain how outcome A will be achieved.",
                    "source_fragment_ids": [target["fragment_id"]],
                    "confidence": "high",
                    "client_requirement_id": None,
                    "mandatory": None,
                    "response_expected": "solution_description",
                    "status": "active",
                }
            ]
            review_path.write_text(json.dumps(review, indent=2), encoding="utf-8")

            self._complete_phase_one_source_pack_assessment(workspace)
            approve_current_phase(workspace)
            run_phase(workspace, "phase_2_requirement_framing")

            requirements_text = (workspace / "outputs" / "requirements.md").read_text(encoding="utf-8")
            traceability = json.loads((workspace / "outputs" / "traceability.json").read_text(encoding="utf-8"))
            technical_requirements = json.loads(
                (workspace / "outputs" / "technical-requirements.json").read_text(encoding="utf-8")
            )
            self.assertIn("Explain how outcome A will be achieved", requirements_text)
            self.assertEqual(traceability[0]["source_fragment_ids"], [target["fragment_id"]])
            self.assertEqual(technical_requirements["requirements"][0]["req_id"], "TECH-001")

    def test_implied_requirement_requires_structured_signal_and_response_fields(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            workspace = Path(tmp) / "client-rfp"
            doctor_payload(workspace)
            (workspace / "inputs" / "raw" / "signals.md").write_text(
                "The client emphasizes operational continuity and executive confidence during migration.\n",
                encoding="utf-8",
            )
            analyze_workspace(workspace, title="Implied Requirement Review")
            fragments = json.loads(
                (workspace / "working" / "extracted" / "evidence-fragments.json").read_text(encoding="utf-8")
            )
            target = fragments[0]
            review_path = workspace / "working" / "technical-requirements-review.json"
            review = json.loads(review_path.read_text(encoding="utf-8"))
            review["fragment_dispositions"][0].update(
                classification="technical_context",
                confidence="high",
                reasoning="The sentence implies a migration-assurance expectation rather than a direct obligation.",
            )
            review["review_status"] = "completed"
            review["requirements"] = [
                {
                    "req_id": "IMP-001",
                    "kind": "implied",
                    "category": "migration-confidence",
                    "text": "Show a migration approach that protects continuity and executive confidence.",
                    "source_fragment_ids": [target["fragment_id"]],
                    "confidence": "high",
                    "status": "active",
                    "signal_source_fragment_ids": [target["fragment_id"]],
                    "why_it_is_implied": "The source emphasizes continuity and stakeholder confidence without framing it as a formal shall statement.",
                    "evaluator_concern": "The evaluator is likely testing whether transition risk is actively controlled.",
                }
            ]
            review_path.write_text(json.dumps(review, indent=2), encoding="utf-8")
            self._complete_phase_one_source_pack_assessment(workspace)
            approve_current_phase(workspace)

            with self.assertRaisesRegex(RuntimeError, "implied requirement IMP-001 response_implication must be non-empty text"):
                run_phase(workspace, "phase_2_requirement_framing")

    def test_implied_requirement_renders_its_evaluator_concern_and_response_implication(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            workspace = Path(tmp) / "client-rfp"
            doctor_payload(workspace)
            (workspace / "inputs" / "raw" / "signals.md").write_text(
                "The client emphasizes operational continuity and executive confidence during migration.\n",
                encoding="utf-8",
            )
            analyze_workspace(workspace, title="Implied Requirement Review")
            fragments = json.loads(
                (workspace / "working" / "extracted" / "evidence-fragments.json").read_text(encoding="utf-8")
            )
            target = fragments[0]
            review_path = workspace / "working" / "technical-requirements-review.json"
            review = json.loads(review_path.read_text(encoding="utf-8"))
            review["fragment_dispositions"][0].update(
                classification="technical_context",
                confidence="high",
                reasoning="The sentence implies a migration-assurance expectation rather than a direct obligation.",
            )
            review["review_status"] = "completed"
            review["requirements"] = [
                {
                    "req_id": "IMP-001",
                    "kind": "implied",
                    "category": "migration-confidence",
                    "text": "Show a migration approach that protects continuity and executive confidence.",
                    "source_fragment_ids": [target["fragment_id"]],
                    "confidence": "high",
                    "status": "active",
                    "signal_source_fragment_ids": [target["fragment_id"]],
                    "why_it_is_implied": "The source emphasizes continuity and stakeholder confidence without framing it as a formal shall statement.",
                    "evaluator_concern": "The evaluator is likely testing whether transition risk is actively controlled.",
                    "response_implication": "Add an explicit migration-assurance storyline and controls-oriented transition messaging.",
                }
            ]
            review_path.write_text(json.dumps(review, indent=2), encoding="utf-8")
            self._complete_phase_one_source_pack_assessment(workspace)
            approve_current_phase(workspace)
            run_phase(workspace, "phase_2_requirement_framing")

            requirements_text = (workspace / "outputs" / "requirements.md").read_text(encoding="utf-8")
            self.assertIn("Evaluator concern", requirements_text)
            self.assertIn("Response implication", requirements_text)

    def test_response_expected_must_be_text_when_present(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            workspace = Path(tmp) / "client-rfp"
            doctor_payload(workspace)
            (workspace / "inputs" / "raw" / "requirements.txt").write_text(
                "Explain how outcome A will be achieved.", encoding="utf-8"
            )
            analyze_workspace(workspace, title="Response Contract")
            fragments = json.loads(
                (workspace / "working" / "extracted" / "evidence-fragments.json").read_text(encoding="utf-8")
            )
            fragment_id = fragments[0]["fragment_id"]
            review_path = workspace / "working" / "technical-requirements-review.json"
            review = json.loads(review_path.read_text(encoding="utf-8"))
            review["review_status"] = "completed"
            review["fragment_dispositions"][0].update(
                classification="technical_requirement",
                confidence="high",
                reasoning="Reviewed in source context.",
            )
            review["requirements"] = [
                {
                    "req_id": "REQ-001",
                    "kind": "explicit",
                    "category": "outcome-a",
                    "text": "Explain how outcome A will be achieved.",
                    "source_fragment_ids": [fragment_id],
                    "confidence": "high",
                    "status": "active",
                    "response_expected": True,
                }
            ]
            review_path.write_text(json.dumps(review, indent=2), encoding="utf-8")
            self._complete_phase_one_source_pack_assessment(workspace)
            approve_current_phase(workspace)

            with self.assertRaisesRegex(RuntimeError, "response_expected must be text"):
                run_phase(workspace, "phase_2_requirement_framing")

    def test_non_technical_fragment_cannot_source_an_active_requirement(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            workspace = Path(tmp) / "client-rfp"
            doctor_payload(workspace)
            (workspace / "inputs" / "raw" / "commercial.md").write_text(
                "Pricing must be submitted in euros.", encoding="utf-8"
            )
            analyze_workspace(workspace, title="Technology Scope")
            fragments = json.loads(
                (workspace / "working" / "extracted" / "evidence-fragments.json").read_text(encoding="utf-8")
            )
            target = fragments[0]
            review_path = workspace / "working" / "technical-requirements-review.json"
            review = json.loads(review_path.read_text(encoding="utf-8"))
            review["fragment_dispositions"][0].update(
                classification="non_technical", confidence="high", reasoning="Commercial pricing instruction."
            )
            review["review_status"] = "completed"
            review["requirements"] = [
                {
                    "req_id": "TECH-001",
                    "kind": "explicit",
                    "category": "commercial",
                    "text": "Submit pricing in euros.",
                    "source_fragment_ids": [target["fragment_id"]],
                    "confidence": "high",
                    "status": "active",
                }
            ]
            review_path.write_text(json.dumps(review, indent=2), encoding="utf-8")
            self._complete_phase_one_source_pack_assessment(workspace)
            approve_current_phase(workspace)

            with self.assertRaisesRegex(RuntimeError, "active requirement TECH-001 needs technical source evidence"):
                run_phase(workspace, "phase_2_requirement_framing")

    def test_question_plus_context_cannot_source_an_active_requirement_without_authoritative_resolution(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            workspace = Path(tmp) / "client-rfp"
            doctor_payload(workspace)
            (workspace / "inputs" / "raw" / "question.md").write_text(
                "Current context for outcome A.\nQuestion 1: Is outcome A required?\n",
                encoding="utf-8",
            )
            analyze_workspace(workspace, title="Question Authority")
            fragments = json.loads(
                (workspace / "working" / "extracted" / "evidence-fragments.json").read_text(encoding="utf-8")
            )
            context_fragment = next(item for item in fragments if str(item["text"]).startswith("Current context"))
            question_fragment = next(item for item in fragments if str(item["text"]).startswith("Question 1:"))
            review_path = workspace / "working" / "technical-requirements-review.json"
            review = json.loads(review_path.read_text(encoding="utf-8"))
            for disposition in review["fragment_dispositions"]:
                disposition["classification"] = (
                    "technical_question"
                    if disposition["fragment_id"] == question_fragment["fragment_id"]
                    else "technical_context"
                )
                disposition["confidence"] = "high"
                disposition["reasoning"] = "Reviewed in source context."
            review["review_status"] = "completed"
            review["requirements"] = [
                {
                    "req_id": "REQ-001",
                    "kind": "explicit",
                    "category": "domain-a",
                    "text": "Provide outcome A.",
                    "source_fragment_ids": [context_fragment["fragment_id"], question_fragment["fragment_id"]],
                    "confidence": "high",
                    "status": "active",
                }
            ]
            review_path.write_text(json.dumps(review, indent=2), encoding="utf-8")
            self._complete_phase_one_source_pack_assessment(workspace)
            approve_current_phase(workspace)

            with self.assertRaisesRegex(RuntimeError, "question-derived requirement REQ-001 needs an authoritative Q&A resolution"):
                run_phase(workspace, "phase_2_requirement_framing")

    def test_qa_resolution_rejects_fragments_with_wrong_qa_roles(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            workspace = Path(tmp) / "client-rfp"
            doctor_payload(workspace)
            (workspace / "inputs" / "raw" / "client-qa.md").write_text(
                "# Client Q&A\nQuestion 1: Is capability A required at launch?\nClient Answer: No. Alternative B is acceptable initially.\n",
                encoding="utf-8",
            )
            analyze_workspace(workspace, title="Q&A Review")
            fragments = json.loads(
                (workspace / "working" / "extracted" / "evidence-fragments.json").read_text(encoding="utf-8")
            )
            question = next(item for item in fragments if str(item["text"]).startswith("Question 1:"))
            answer = next(item for item in fragments if str(item["text"]).startswith("Client Answer:"))
            review_path = workspace / "working" / "technical-requirements-review.json"
            review = json.loads(review_path.read_text(encoding="utf-8"))
            for disposition in review["fragment_dispositions"]:
                disposition["classification"] = "client_answer" if disposition["fragment_id"] == answer["fragment_id"] else "technical_context"
                disposition["confidence"] = "high"
                disposition["reasoning"] = "Reviewed in source context."
            review["review_status"] = "completed"
            review["technical_scope_confirmed_empty"] = True
            review["qa_resolutions"] = [
                {
                    "resolution_id": "QA-001",
                    "question_fragment_ids": [question["fragment_id"]],
                    "answer_fragment_ids": [answer["fragment_id"]],
                    "effect": "no_change",
                    "affected_requirement_ids": [],
                    "resulting_requirement_ids": [],
                    "reasoning": "The answer leaves no operative capability-A requirement.",
                }
            ]
            review_path.write_text(json.dumps(review, indent=2), encoding="utf-8")
            self._complete_phase_one_source_pack_assessment(workspace)
            approve_current_phase(workspace)

            with self.assertRaisesRegex(RuntimeError, "question fragment.*technical_question"):
                run_phase(workspace, "phase_2_requirement_framing")

    def test_qa_resolution_requires_a_unique_id_and_reasoning(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            workspace = Path(tmp) / "client-rfp"
            self._prepare_supersession_review(workspace, original_status="superseded")
            review_path = workspace / "working" / "technical-requirements-review.json"
            review = json.loads(review_path.read_text(encoding="utf-8"))
            for requirement in review["requirements"]:
                requirement["confidence"] = "high"
            review["qa_resolutions"][0]["resolution_id"] = ""
            review["qa_resolutions"][0]["reasoning"] = ""
            review_path.write_text(json.dumps(review, indent=2), encoding="utf-8")
            self._complete_phase_one_source_pack_assessment(workspace)
            approve_current_phase(workspace)

            with self.assertRaisesRegex(RuntimeError, "Q&A resolution IDs must be present and unique"):
                run_phase(workspace, "phase_2_requirement_framing")

    def test_modifying_answer_requires_superseded_and_resulting_requirements(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            workspace = Path(tmp) / "client-rfp"
            self._prepare_supersession_review(workspace, original_status="superseded")
            review_path = workspace / "working" / "technical-requirements-review.json"
            review = json.loads(review_path.read_text(encoding="utf-8"))
            for requirement in review["requirements"]:
                requirement["confidence"] = "high"
            review["qa_resolutions"][0]["effect"] = "modifies"
            review["qa_resolutions"][0]["affected_requirement_ids"] = []
            review["qa_resolutions"][0]["resulting_requirement_ids"] = []
            review_path.write_text(json.dumps(review, indent=2), encoding="utf-8")
            self._complete_phase_one_source_pack_assessment(workspace)
            approve_current_phase(workspace)

            with self.assertRaisesRegex(RuntimeError, "modifying Q&A resolutions need affected and resulting requirement IDs"):
                run_phase(workspace, "phase_2_requirement_framing")

    def test_superseding_answer_requires_original_requirement_to_be_inactive(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            workspace = Path(tmp) / "client-rfp"
            self._prepare_supersession_review(workspace, original_status="active")
            review_path = workspace / "working" / "technical-requirements-review.json"
            review = json.loads(review_path.read_text(encoding="utf-8"))
            for requirement in review["requirements"]:
                requirement["confidence"] = "high"
            review_path.write_text(json.dumps(review, indent=2), encoding="utf-8")
            self._complete_phase_one_source_pack_assessment(workspace)
            approve_current_phase(workspace)

            with self.assertRaisesRegex(RuntimeError, "superseded requirements must have status superseded"):
                run_phase(workspace, "phase_2_requirement_framing")

    def test_resulting_qa_requirement_must_cite_the_authoritative_question_and_answer(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            workspace = Path(tmp) / "client-rfp"
            self._prepare_supersession_review(workspace, original_status="superseded")
            review_path = workspace / "working" / "technical-requirements-review.json"
            review = json.loads(review_path.read_text(encoding="utf-8"))
            review["requirements"][0]["confidence"] = "high"
            review["requirements"][1]["confidence"] = "high"
            review["requirements"][1]["source_fragment_ids"] = review["requirements"][0]["source_fragment_ids"]
            review_path.write_text(json.dumps(review, indent=2), encoding="utf-8")
            self._complete_phase_one_source_pack_assessment(workspace)
            approve_current_phase(workspace)

            with self.assertRaisesRegex(RuntimeError, "resulting requirement TECH-002 must cite its authoritative question and answer"):
                run_phase(workspace, "phase_2_requirement_framing")

    def test_no_change_answer_cannot_source_a_new_active_requirement(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            workspace = Path(tmp) / "client-rfp"
            self._prepare_supersession_review(workspace, original_status="active")
            review_path = workspace / "working" / "technical-requirements-review.json"
            review = json.loads(review_path.read_text(encoding="utf-8"))
            for requirement in review["requirements"]:
                requirement["confidence"] = "high"
            resolution = review["qa_resolutions"][0]
            review["requirements"][1]["source_fragment_ids"] = list(resolution["answer_fragment_ids"])
            resolution["effect"] = "no_change"
            resolution["affected_requirement_ids"] = []
            resolution["resulting_requirement_ids"] = []
            resolution["reasoning"] = "The answer does not change an existing requirement."
            review_path.write_text(json.dumps(review, indent=2), encoding="utf-8")
            self._complete_phase_one_source_pack_assessment(workspace)
            approve_current_phase(workspace)

            with self.assertRaisesRegex(RuntimeError, "no-change answer cannot source active requirement TECH-002"):
                run_phase(workspace, "phase_2_requirement_framing")

    def test_superseded_requirement_must_be_affected_by_a_superseding_resolution(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            workspace = Path(tmp) / "client-rfp"
            self._prepare_supersession_review(workspace, original_status="superseded")
            review_path = workspace / "working" / "technical-requirements-review.json"
            review = json.loads(review_path.read_text(encoding="utf-8"))
            for requirement in review["requirements"]:
                requirement["confidence"] = "high"
            resolution = review["qa_resolutions"][0]
            resolution["effect"] = "adds"
            resolution["affected_requirement_ids"] = []
            resolution["reasoning"] = "The answer adds the resulting requirement."
            review_path.write_text(json.dumps(review, indent=2), encoding="utf-8")
            self._complete_phase_one_source_pack_assessment(workspace)
            approve_current_phase(workspace)

            with self.assertRaisesRegex(RuntimeError, "superseded requirement TECH-001 lacks a modifying or superseding resolution"):
                run_phase(workspace, "phase_2_requirement_framing")

    def test_valid_supersession_publishes_only_the_resulting_requirement(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            workspace = Path(tmp) / "client-rfp"
            self._prepare_supersession_review(workspace, original_status="superseded")
            review_path = workspace / "working" / "technical-requirements-review.json"
            review = json.loads(review_path.read_text(encoding="utf-8"))
            for requirement in review["requirements"]:
                requirement["confidence"] = "high"
            review_path.write_text(json.dumps(review, indent=2), encoding="utf-8")
            self._complete_phase_one_source_pack_assessment(workspace)
            approve_current_phase(workspace)

            run_phase(workspace, "phase_2_requirement_framing")

            requirements_text = (workspace / "outputs" / "requirements.md").read_text(encoding="utf-8")
            self.assertNotIn("Provide capability A at launch", requirements_text)
            self.assertIn("Support alternative B during phase 1", requirements_text)

    def test_requirement_without_confidence_is_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            workspace = Path(tmp) / "client-rfp"
            self._prepare_supersession_review(workspace, original_status="superseded")
            self._complete_phase_one_source_pack_assessment(workspace)
            approve_current_phase(workspace)

            with self.assertRaisesRegex(RuntimeError, "requirement TECH-001 needs a confidence value"):
                run_phase(workspace, "phase_2_requirement_framing")

    def test_requirement_without_status_is_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            workspace = Path(tmp) / "client-rfp"
            self._prepare_supersession_review(workspace, original_status="superseded")
            review_path = workspace / "working" / "technical-requirements-review.json"
            review = json.loads(review_path.read_text(encoding="utf-8"))
            review["requirements"][0]["confidence"] = "high"
            review["requirements"][1]["confidence"] = "high"
            review["requirements"][1].pop("status")
            review_path.write_text(json.dumps(review, indent=2), encoding="utf-8")
            self._complete_phase_one_source_pack_assessment(workspace)
            approve_current_phase(workspace)

            with self.assertRaisesRegex(RuntimeError, "requirement TECH-002 needs an explicit status"):
                run_phase(workspace, "phase_2_requirement_framing")

    def test_requirement_mandatory_must_be_boolean_or_null(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            workspace = Path(tmp) / "client-rfp"
            self._prepare_supersession_review(workspace, original_status="superseded")
            review_path = workspace / "working" / "technical-requirements-review.json"
            review = json.loads(review_path.read_text(encoding="utf-8"))
            review["requirements"][0]["confidence"] = "high"
            review["requirements"][1]["confidence"] = "high"
            review["requirements"][1]["mandatory"] = "yes"
            review_path.write_text(json.dumps(review, indent=2), encoding="utf-8")
            self._complete_phase_one_source_pack_assessment(workspace)
            approve_current_phase(workspace)

            with self.assertRaisesRegex(RuntimeError, "requirement TECH-002 mandatory must be boolean or null"):
                run_phase(workspace, "phase_2_requirement_framing")

    def test_reanalysis_replaces_stale_extracted_artifacts(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            workspace = Path(tmp) / "client-rfp"
            doctor_payload(workspace)
            raw = workspace / "inputs" / "raw"
            (raw / "first.txt").write_text("Initial technology context.", encoding="utf-8")
            (raw / "removed.txt").write_text("Removed technology context.", encoding="utf-8")
            analyze_workspace(workspace, title="Initial")

            (raw / "removed.txt").unlink()
            analyze_workspace(workspace, title="Reanalysis")

            extracted_names = {path.name for path in (workspace / "working" / "extracted").iterdir()}
            self.assertNotIn("002-removed-txt.md", extracted_names)
            self.assertIn("001-first-txt.md", extracted_names)

    def test_empty_workspace_is_blocked_before_agent_review(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            workspace = Path(tmp) / "client-rfp"
            doctor_payload(workspace)

            result = analyze_workspace(workspace, title="Empty")

            status = json.loads(result.workflow_status_path.read_text(encoding="utf-8"))
            red_flags = result.red_flags_path.read_text(encoding="utf-8")
            self.assertEqual(status["blocking_red_flag_count"], 1)
            self.assertIn("No source documents", red_flags)
            self._complete_phase_one_source_pack_assessment(workspace)
            with self.assertRaisesRegex(RuntimeError, "no source documents"):
                approve_current_phase(workspace)


if __name__ == "__main__":
    unittest.main()
