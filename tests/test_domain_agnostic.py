import copy
import unittest
from pathlib import Path
from typing import cast

import rfp_architect.architecture as architecture_module
from rfp_architect.architecture import (
    response_model_to_json,
    build_assumptions,
    build_coverage_rows,
    build_structural_coverage_rows,
    build_diagram_specs,
    build_slide_specs,
    validate_response_model,
    validate_red_team_review,
    validate_diagram_specs,
    validate_assumptions,
    validate_slide_specs,
    validate_visual_decisions,
)
from rfp_architect.models import Requirement


class DomainAgnosticRfpTests(unittest.TestCase):
    def _reviewed_model(self) -> dict[str, object]:
        requirement = Requirement(
            req_id="REQ-001",
            kind="explicit",
            category="domain-a",
            text="Explain outcome A.",
            source_path="rfp.md",
            source_excerpt="Explain outcome A.",
            source_fragment_ids=["FRAG-00001"],
            confidence="high",
        )
        model = response_model_to_json("Domain-neutral RFP", [requirement])
        model["response_review_status"] = "completed"
        model["response_decisions"] = [{
            "decision_id": "DEC-001",
            "statement": "Address outcome A.",
            "source_requirement_ids": ["REQ-001"],
            "source_fragment_ids": ["FRAG-00001"],
            "confidence": "high",
            "review_status": "approved",
        }]
        model["slides"] = [{
            "slide_number": 1,
            "title": "Outcome A",
            "subtitle": "Reviewed response",
            "response_intent": "Address REQ-001.",
            "linked_requirement_ids": ["REQ-001"],
            "source_decision_ids": ["DEC-001"],
            "visual": "None",
            "content_type": "prose",
            "content": "The response addresses outcome A.",
        }]
        model["visual_strategy_review"] = {
            "review_status": "completed",
            "overall_strategy": "Use diagrams only where they explain approved response content more clearly than prose.",
            "supplemental_visual_notes": "Keep visuals selective and message-led.",
            "diagram_set_sufficiency_rationale": "The selected visual set is sufficient because the approved pack has only one message that benefits from a diagram.",
            "alternative_visual_options_reviewed": "A comparison-table visual and a process flow were considered, but neither would improve the single approved message.",
            "why_all_content_only_is_acceptable": "The approved pack contains a single straightforward response message that is clearer in prose.",
        }
        model["visual_decisions"] = [{
            "visual_decision_id": "VIS-001",
            "slide_number": 1,
            "visual_required": False,
            "rationale": "A content-only response is clearest.",
            "source_requirement_ids": ["REQ-001"],
            "source_decision_ids": ["DEC-001"],
            "diagram_slug": None,
            "review_status": "approved",
        }]
        return model

    def _reviewed_model_with_diagram(self) -> dict[str, object]:
        model = self._reviewed_model()
        decisions = model["visual_decisions"]
        self.assertIsInstance(decisions, list)
        decisions[0]["visual_required"] = True  # type: ignore[index]
        decisions[0]["diagram_slug"] = "approved-view"  # type: ignore[index]
        decisions[0]["visual_form"] = "Source-derived relationship view"  # type: ignore[index]
        provenance = {
            "source_requirement_ids": ["REQ-001"],
            "source_decision_ids": ["DEC-001"],
        }
        model["diagram_specs"] = [{
            "slug": "approved-view",
            "title": "Approved View",
            "visual_form": "Source-derived relationship view",
            "direction": "LR",
            "visual_decision_id": "VIS-001",
            **provenance,
            "nodes": [
                {"id": "a", "label": "Element A", **provenance},
                {"id": "b", "label": "Element B", **provenance},
            ],
            "edges": [
                {"source": "a", "target": "b", "label": "Supports", **provenance},
            ],
        }]
        return model

    def test_slide_builder_uses_only_llm_authored_slides(self) -> None:
        requirements = [
            Requirement(
                req_id="REQ-001",
                kind="explicit",
                category="domain-a",
                text="Explain how outcome A will be satisfied.",
                source_path="rfp.md",
                source_excerpt="Explain how outcome A will be satisfied.",
                source_fragment_ids=["FRAG-00001"],
                confidence="high",
            )
        ]
        model = response_model_to_json("Unfamiliar RFP", requirements)

        self.assertEqual(build_slide_specs(model), [])

        approved_slide = {
            "slide_number": 1,
            "title": "LLM-authored response",
            "subtitle": "Grounded in the reviewed decision",
            "response_intent": "Address REQ-001 without a predefined template.",
            "linked_requirement_ids": ["REQ-001"],
            "visual": "None",
            "content_type": "prose",
            "content": "The approved response decision addresses outcome A.",
        }
        model["slides"] = [approved_slide]
        self.assertEqual(build_slide_specs(model), [approved_slide])

    def test_slide_validation_rejects_boolean_slide_numbers(self) -> None:
        requirement = Requirement(
            req_id="REQ-001",
            kind="explicit",
            category="domain-a",
            text="Explain outcome A.",
            source_path="rfp.md",
            source_excerpt="Explain outcome A.",
            source_fragment_ids=["FRAG-00001"],
            confidence="high",
        )
        model = response_model_to_json("Domain-neutral RFP", [requirement])
        model["response_review_status"] = "completed"
        model["response_decisions"] = [{
            "decision_id": "DEC-001",
            "statement": "Address outcome A.",
            "source_requirement_ids": ["REQ-001"],
            "source_fragment_ids": ["FRAG-00001"],
            "confidence": "high",
            "review_status": "approved",
        }]
        model["slides"] = [{
            "slide_number": True,
            "title": "Outcome A",
            "subtitle": "Reviewed response",
            "response_intent": "Address REQ-001.",
            "linked_requirement_ids": ["REQ-001"],
            "source_decision_ids": ["DEC-001"],
            "visual": "None",
            "content_type": "prose",
            "content": "The response addresses outcome A.",
        }]

        with self.assertRaisesRegex(RuntimeError, "slide numbers must be positive integers"):
            validate_slide_specs(model, Path("slide-pack.md"))

    def test_assumption_scaffold_does_not_inject_predefined_technology_domains(self) -> None:
        requirement = Requirement(
            req_id="REQ-001",
            kind="explicit",
            category="domain-a",
            text="Explain how outcome A will be satisfied.",
            source_path="rfp.md",
            source_excerpt="Explain how outcome A will be satisfied.",
            source_fragment_ids=["FRAG-00001"],
            confidence="high",
        )
        model = response_model_to_json("Unfamiliar Technology RFP", [requirement])

        assumptions = build_assumptions(model)

        self.assertEqual(assumptions, [])

    def test_diagram_builder_does_not_infer_a_visual_family_from_requirement_content(self) -> None:
        requirement = Requirement(
            req_id="REQ-001",
            kind="explicit",
            category="domain-a",
            text="Explain how outcome A will be achieved.",
            source_path="rfp.md",
            source_excerpt="Explain how outcome A will be achieved.",
            source_fragment_ids=["FRAG-00001"],
            confidence="high",
        )
        model = response_model_to_json("Domain-neutral RFP", [requirement])

        self.assertEqual(build_diagram_specs(model), [])

        approved_spec = {
            "slug": "approved-view",
            "title": "Approved View",
            "direction": "LR",
            "nodes": [{"id": "a", "label": "A"}, {"id": "b", "label": "B"}],
            "edges": [{"source": "a", "target": "b", "label": "Related"}],
        }
        model["diagram_specs"] = [approved_spec]
        self.assertEqual(build_diagram_specs(model), [approved_spec])

    def test_runtime_contains_no_named_system_or_platform_inference_catalog(self) -> None:
        source = Path(architecture_module.__file__).read_text(encoding="utf-8")

        for forbidden in (
            "KNOWN_SYSTEM_PATTERNS",
            "def infer_systems(",
            "def infer_integrations(",
            "def run_red_team_rewrite(",
        ):
            self.assertNotIn(forbidden, source)

    def test_response_review_accepts_arbitrary_llm_decisions_and_rejects_untraceable_ones(self) -> None:
        requirement = Requirement(
            req_id="REQ-001",
            kind="explicit",
            category="domain-a",
            text="Explain how outcome A will be achieved.",
            source_path="rfp.md",
            source_excerpt="Explain how outcome A will be achieved.",
            source_fragment_ids=["FRAG-00001"],
            confidence="high",
        )
        model = response_model_to_json("Domain-neutral RFP", [requirement])
        model["response_review_status"] = "completed"
        model["response_decisions"] = [
            {
                "decision_id": "DEC-001",
                "statement": "Address outcome A using the evidence-backed approach selected by the reviewing LLM.",
                "source_requirement_ids": ["REQ-001"],
                "source_fragment_ids": ["FRAG-00001"],
                "confidence": "high",
                "review_status": "approved",
            }
        ]

        validate_response_model(model, Path("response-model.json"))

        model["response_decisions"][0]["source_requirement_ids"] = ["REQ-999"]
        with self.assertRaisesRegex(RuntimeError, "unknown requirement"):
            validate_response_model(model, Path("response-model.json"))

    def test_response_review_rejects_numeric_identifier_and_statement_fields(self) -> None:
        requirement = Requirement(
            req_id="REQ-001",
            kind="explicit",
            category="domain-a",
            text="Explain outcome A.",
            source_path="rfp.md",
            source_excerpt="Explain outcome A.",
            source_fragment_ids=["FRAG-00001"],
            confidence="high",
        )
        model = response_model_to_json("Domain-neutral RFP", [requirement])
        model["response_review_status"] = "completed"
        model["response_decisions"] = [
            {
                "decision_id": 123,
                "statement": 456,
                "source_requirement_ids": ["REQ-001"],
                "source_fragment_ids": ["FRAG-00001"],
                "confidence": "high",
                "review_status": "approved",
            }
        ]

        with self.assertRaisesRegex(RuntimeError, "decision_id must be non-empty text"):
            validate_response_model(model, Path("response-model.json"))

    def test_response_review_requires_an_approved_decision_for_every_requirement(self) -> None:
        requirements = [
            Requirement(
                req_id=f"REQ-00{index}",
                kind="explicit",
                category=f"domain-{index}",
                text=f"Explain outcome {index}.",
                source_path="rfp.md",
                source_excerpt=f"Explain outcome {index}.",
                source_fragment_ids=[f"FRAG-0000{index}"],
                confidence="high",
            )
            for index in (1, 2)
        ]
        model = response_model_to_json("Domain-neutral RFP", requirements)
        model["response_review_status"] = "completed"
        model["response_decisions"] = [
            {
                "decision_id": "DEC-001",
                "statement": "Address outcome 1.",
                "source_requirement_ids": ["REQ-001"],
                "source_fragment_ids": ["FRAG-00001"],
                "confidence": "high",
                "review_status": "approved",
            }
        ]

        with self.assertRaisesRegex(RuntimeError, "requirements without an approved response decision: REQ-002"):
            validate_response_model(model, Path("response-model.json"))

    def test_slide_review_requires_llm_content_traced_to_known_requirements(self) -> None:
        requirement = Requirement(
            req_id="REQ-001",
            kind="explicit",
            category="domain-a",
            text="Explain outcome A.",
            source_path="rfp.md",
            source_excerpt="Explain outcome A.",
            source_fragment_ids=["FRAG-00001"],
            confidence="high",
        )
        model = response_model_to_json("Domain-neutral RFP", [requirement])
        model["response_decisions"] = [
            {
                "decision_id": "DEC-001",
                "statement": "Address outcome A.",
                "source_requirement_ids": ["REQ-001"],
                "source_fragment_ids": ["FRAG-00001"],
                "confidence": "high",
                "review_status": "approved",
            }
        ]
        model["slides"] = [
            {
                "slide_number": 1,
                "title": "Response to outcome A",
                "subtitle": "Reviewed response",
                "response_intent": "Address the approved requirement.",
                "linked_requirement_ids": ["REQ-001"],
                "source_decision_ids": ["DEC-001"],
                "visual": "None",
                "content_type": "prose",
                "content": "The response addresses outcome A through the approved decision.",
            }
        ]

        validate_slide_specs(model, Path("slide-pack.md"))

        model["slides"][0]["source_decision_ids"] = ["DEC-999"]
        with self.assertRaisesRegex(RuntimeError, "unknown response decision"):
            validate_slide_specs(model, Path("slide-pack.md"))

    def test_slide_review_rejects_non_text_title(self) -> None:
        requirement = Requirement(
            req_id="REQ-001",
            kind="explicit",
            category="domain-a",
            text="Explain outcome A.",
            source_path="rfp.md",
            source_excerpt="Explain outcome A.",
            source_fragment_ids=["FRAG-00001"],
            confidence="high",
        )
        model = response_model_to_json("Domain-neutral RFP", [requirement])
        model["response_decisions"] = [
            {
                "decision_id": "DEC-001",
                "statement": "Address outcome A.",
                "source_requirement_ids": ["REQ-001"],
                "source_fragment_ids": ["FRAG-00001"],
                "confidence": "high",
                "review_status": "approved",
            }
        ]
        model["slides"] = [
            {
                "slide_number": 1,
                "title": 123,
                "subtitle": "Reviewed response",
                "response_intent": "Address the approved requirement.",
                "linked_requirement_ids": ["REQ-001"],
                "source_decision_ids": ["DEC-001"],
                "visual": "None",
                "content_type": "prose",
                "content": "The response addresses outcome A through the approved decision.",
            }
        ]

        with self.assertRaisesRegex(RuntimeError, "slide 1 needs a text title"):
            validate_slide_specs(model, Path("slide-pack.md"))

    def test_slide_review_rejects_other_non_text_authored_fields(self) -> None:
        requirement = Requirement(
            req_id="REQ-001",
            kind="explicit",
            category="domain-a",
            text="Explain outcome A.",
            source_path="rfp.md",
            source_excerpt="Explain outcome A.",
            source_fragment_ids=["FRAG-00001"],
            confidence="high",
        )
        model = response_model_to_json("Domain-neutral RFP", [requirement])
        model["response_decisions"] = [
            {
                "decision_id": "DEC-001",
                "statement": "Address outcome A.",
                "source_requirement_ids": ["REQ-001"],
                "source_fragment_ids": ["FRAG-00001"],
                "confidence": "high",
                "review_status": "approved",
            }
        ]
        model["slides"] = [
            {
                "slide_number": 1,
                "title": "Response to outcome A",
                "subtitle": "Reviewed response",
                "response_intent": "Address the approved requirement.",
                "linked_requirement_ids": ["REQ-001"],
                "source_decision_ids": ["DEC-001"],
                "visual": "None",
                "content_type": "prose",
                "content": "The response addresses outcome A through the approved decision.",
            }
        ]

        for field in ("subtitle", "response_intent", "content"):
            with self.subTest(field=field):
                candidate = copy.deepcopy(model)
                candidate_slides = candidate["slides"]
                self.assertIsInstance(candidate_slides, list)
                candidate_slide = candidate_slides[0]  # type: ignore[index]
                self.assertIsInstance(candidate_slide, dict)
                candidate_slide[field] = 123  # type: ignore[index]
                with self.assertRaisesRegex(RuntimeError, "must be text"):
                    validate_slide_specs(candidate, Path("slide-pack.md"))

    def test_visual_review_rejects_non_text_rationale(self) -> None:
        requirement = Requirement(
            req_id="REQ-001",
            kind="explicit",
            category="domain-a",
            text="Explain outcome A.",
            source_path="rfp.md",
            source_excerpt="Explain outcome A.",
            source_fragment_ids=["FRAG-00001"],
            confidence="high",
        )
        model = response_model_to_json("Domain-neutral RFP", [requirement])
        model["response_review_status"] = "completed"
        model["response_decisions"] = [{
            "decision_id": "DEC-001",
            "statement": "Address outcome A.",
            "source_requirement_ids": ["REQ-001"],
            "source_fragment_ids": ["FRAG-00001"],
            "confidence": "high",
            "review_status": "approved",
        }]
        model["slides"] = [
            {
                "slide_number": 1,
                "title": "Outcome A",
                "subtitle": "Reviewed response",
                "response_intent": "Address REQ-001.",
                "linked_requirement_ids": ["REQ-001"],
                "source_decision_ids": ["DEC-001"],
                "content_type": "prose",
                "content": "The response addresses outcome A through the approved decision.",
            }
        ]
        model["visual_strategy_review"] = {
            "review_status": "completed",
            "overall_strategy": "Keep visuals selective.",
            "supplemental_visual_notes": "No extra notes.",
            "diagram_set_sufficiency_rationale": "No diagram set is needed because prose already carries the approved message clearly.",
            "alternative_visual_options_reviewed": "A relationship view was considered, but it would duplicate the single approved prose message.",
            "why_all_content_only_is_acceptable": "The single approved message is clearer in prose.",
        }
        model["visual_decisions"] = [
            {
                "visual_decision_id": "VIS-001",
                "slide_number": 1,
                "visual_required": False,
                "rationale": 123,
                "source_requirement_ids": ["REQ-001"],
                "source_decision_ids": ["DEC-001"],
                "diagram_slug": None,
                "review_status": "approved",
            }
        ]

        with self.assertRaisesRegex(RuntimeError, "rationale must be text"):
            validate_visual_decisions(model, Path("response-model.json"))

    def test_visual_review_rejects_silent_all_content_only_plan_without_pack_level_acknowledgement(self) -> None:
        model = self._reviewed_model()
        strategy = cast(dict[str, object], model["visual_strategy_review"])
        strategy["why_all_content_only_is_acceptable"] = ""

        with self.assertRaisesRegex(RuntimeError, "why_all_content_only_is_acceptable must be non-empty text"):
            validate_visual_decisions(model, Path("response-model.json"))

    def test_visual_review_requires_strategy_summary(self) -> None:
        model = self._reviewed_model_with_diagram()
        model.pop("visual_strategy_review")

        with self.assertRaisesRegex(RuntimeError, "visual_strategy_review must be an object"):
            validate_visual_decisions(model, Path("response-model.json"))

    def test_visual_review_requires_diagram_set_sufficiency_rationale_when_diagrams_are_used(self) -> None:
        model = self._reviewed_model_with_diagram()
        strategy = cast(dict[str, object], model["visual_strategy_review"])
        strategy["diagram_set_sufficiency_rationale"] = ""

        with self.assertRaisesRegex(RuntimeError, "diagram_set_sufficiency_rationale must be non-empty text"):
            validate_visual_decisions(model, Path("response-model.json"))

    def test_visual_review_requires_alternative_visual_options_review(self) -> None:
        model = self._reviewed_model_with_diagram()
        strategy = cast(dict[str, object], model["visual_strategy_review"])
        strategy["alternative_visual_options_reviewed"] = ""

        with self.assertRaisesRegex(RuntimeError, "alternative_visual_options_reviewed must be non-empty text"):
            validate_visual_decisions(model, Path("response-model.json"))

    def test_visual_review_rejects_numeric_decision_ids(self) -> None:
        model = self._reviewed_model()
        decisions = model["visual_decisions"]
        self.assertIsInstance(decisions, list)
        decisions[0]["visual_decision_id"] = 123  # type: ignore[index]

        with self.assertRaisesRegex(RuntimeError, "visual decision IDs must be non-empty text"):
            validate_visual_decisions(model, Path("response-model.json"))

    def test_visual_review_rejects_boolean_slide_numbers(self) -> None:
        model = self._reviewed_model()
        decisions = model["visual_decisions"]
        self.assertIsInstance(decisions, list)
        decisions[0]["slide_number"] = True  # type: ignore[index]

        with self.assertRaisesRegex(RuntimeError, "positive integer slide number"):
            validate_visual_decisions(model, Path("response-model.json"))

    def test_visual_review_rejects_duplicate_diagram_slugs(self) -> None:
        model = self._reviewed_model_with_diagram()
        slides = model["slides"]
        decisions = model["visual_decisions"]
        self.assertIsInstance(slides, list)
        self.assertIsInstance(decisions, list)
        slides = cast(list[dict[str, object]], slides)
        decisions = cast(list[dict[str, object]], decisions)
        second_slide = copy.deepcopy(slides[0])
        second_slide["slide_number"] = 2
        slides.append(second_slide)
        second_decision = copy.deepcopy(decisions[0])
        second_decision["visual_decision_id"] = "VIS-002"
        second_decision["slide_number"] = 2
        decisions.append(second_decision)

        with self.assertRaisesRegex(RuntimeError, "diagram_slug must be unique"):
            validate_visual_decisions(model, Path("response-model.json"))

    def test_visual_review_requires_an_llm_authored_visual_form_for_diagrams(self) -> None:
        model = self._reviewed_model_with_diagram()
        decisions = cast(list[dict[str, object]], model["visual_decisions"])
        decisions[0].pop("visual_form")

        with self.assertRaisesRegex(RuntimeError, "visual_form must be non-empty text"):
            validate_visual_decisions(model, Path("response-model.json"))

    def test_diagram_review_requires_every_element_to_trace_to_approved_requirements(self) -> None:
        requirement = Requirement(
            req_id="REQ-001",
            kind="explicit",
            category="domain-a",
            text="Explain outcome A.",
            source_path="rfp.md",
            source_excerpt="Explain outcome A.",
            source_fragment_ids=["FRAG-00001"],
            confidence="high",
        )
        model = response_model_to_json("Domain-neutral RFP", [requirement])
        model["response_decisions"] = [
            {
                "decision_id": "DEC-001",
                "statement": "Address outcome A.",
                "source_requirement_ids": ["REQ-001"],
                "source_fragment_ids": ["FRAG-00001"],
                "confidence": "high",
                "review_status": "approved",
            }
        ]
        model["visual_decisions"] = [
            {
                "visual_decision_id": "VIS-001",
                "slide_number": 1,
                "visual_required": True,
                "rationale": "The approved message requires a relationship view.",
                "visual_form": "Source-derived relationship view",
                "source_requirement_ids": ["REQ-001"],
                "source_decision_ids": ["DEC-001"],
                "diagram_slug": "llm-authored-view",
                "review_status": "approved",
            }
        ]
        model["diagram_specs"] = [
            {
                "slug": "llm-authored-view",
                "title": "LLM-authored view",
                "visual_form": "Source-derived relationship view",
                "direction": "LR",
                "visual_decision_id": "VIS-001",
                "source_requirement_ids": ["REQ-001"],
                "source_decision_ids": ["DEC-001"],
                "nodes": [
                    {
                        "id": "a",
                        "label": "Element A",
                        "source_requirement_ids": ["REQ-001"],
                        "source_decision_ids": ["DEC-001"],
                    },
                    {
                        "id": "b",
                        "label": "Element B",
                        "source_requirement_ids": ["REQ-001"],
                        "source_decision_ids": ["DEC-001"],
                    },
                ],
                "edges": [
                    {
                        "source": "a",
                        "target": "b",
                        "label": "Approved relationship",
                        "source_requirement_ids": ["REQ-001"],
                        "source_decision_ids": ["DEC-001"],
                    }
                ],
            }
        ]

        validate_diagram_specs(model, Path("diagram-specs.json"))

        model["diagram_specs"][0]["nodes"][0]["source_requirement_ids"] = ["REQ-999"]
        with self.assertRaisesRegex(RuntimeError, "node a references an unknown requirement"):
            validate_diagram_specs(model, Path("diagram-specs.json"))

    def test_diagram_review_rejects_numeric_titles(self) -> None:
        model = self._reviewed_model_with_diagram()
        specs = model["diagram_specs"]
        self.assertIsInstance(specs, list)
        specs[0]["title"] = 123  # type: ignore[index]

        with self.assertRaisesRegex(RuntimeError, "diagram approved-view title must be non-empty text"):
            validate_diagram_specs(model, Path("diagram-specs.json"))

    def test_diagram_review_must_implement_the_approved_visual_form(self) -> None:
        model = self._reviewed_model_with_diagram()
        specs = cast(list[dict[str, object]], model["diagram_specs"])
        specs[0]["visual_form"] = "Different view"

        with self.assertRaisesRegex(RuntimeError, "must match its approved visual_form"):
            validate_diagram_specs(model, Path("diagram-specs.json"))

    def test_diagram_review_rejects_numeric_node_labels(self) -> None:
        model = self._reviewed_model_with_diagram()
        specs = model["diagram_specs"]
        self.assertIsInstance(specs, list)
        specs[0]["nodes"][0]["label"] = 123  # type: ignore[index]

        with self.assertRaisesRegex(RuntimeError, "node a label must be non-empty text"):
            validate_diagram_specs(model, Path("diagram-specs.json"))

    def test_diagram_review_rejects_numeric_edge_labels(self) -> None:
        model = self._reviewed_model_with_diagram()
        specs = model["diagram_specs"]
        self.assertIsInstance(specs, list)
        specs[0]["edges"][0]["label"] = 123  # type: ignore[index]

        with self.assertRaisesRegex(RuntimeError, "edge a to b label must be text"):
            validate_diagram_specs(model, Path("diagram-specs.json"))

    def test_diagram_review_requires_response_decision_provenance(self) -> None:
        requirement = Requirement(
            req_id="REQ-001",
            kind="explicit",
            category="domain-a",
            text="Explain outcome A.",
            source_path="rfp.md",
            source_excerpt="Explain outcome A.",
            source_fragment_ids=["FRAG-00001"],
            confidence="high",
        )
        model = response_model_to_json("Domain-neutral RFP", [requirement])
        model["response_decisions"] = [
            {
                "decision_id": "DEC-001",
                "statement": "Address outcome A.",
                "source_requirement_ids": ["REQ-001"],
                "source_fragment_ids": ["FRAG-00001"],
                "confidence": "high",
                "review_status": "approved",
            }
        ]
        model["visual_decisions"] = [
            {
                "visual_decision_id": "VIS-001",
                "slide_number": 1,
                "visual_required": True,
                "rationale": "The approved message requires a relationship view.",
                "visual_form": "Source-derived relationship view",
                "source_requirement_ids": ["REQ-001"],
                "source_decision_ids": ["DEC-001"],
                "diagram_slug": "llm-authored-view",
                "review_status": "approved",
            }
        ]
        model["diagram_specs"] = [
            {
                "slug": "llm-authored-view",
                "title": "LLM-authored view",
                "visual_form": "Source-derived relationship view",
                "direction": "LR",
                "visual_decision_id": "VIS-001",
                "source_requirement_ids": ["REQ-001"],
                "source_decision_ids": ["DEC-001"],
                "nodes": [
                    {
                        "id": "a",
                        "label": "Element A",
                        "source_requirement_ids": ["REQ-001"],
                        "source_decision_ids": ["DEC-999"],
                    }
                ],
                "edges": [],
            }
        ]

        with self.assertRaisesRegex(RuntimeError, "unknown response decision"):
            validate_diagram_specs(model, Path("diagram-specs.json"))

    def test_diagram_review_requires_an_approved_visual_decision(self) -> None:
        requirement = Requirement(
            req_id="REQ-001",
            kind="explicit",
            category="domain-a",
            text="Explain outcome A.",
            source_path="rfp.md",
            source_excerpt="Explain outcome A.",
            source_fragment_ids=["FRAG-00001"],
            confidence="high",
        )
        model = response_model_to_json("Domain-neutral RFP", [requirement])
        model["response_decisions"] = [
            {
                "decision_id": "DEC-001",
                "statement": "Address outcome A.",
                "source_requirement_ids": ["REQ-001"],
                "source_fragment_ids": ["FRAG-00001"],
                "confidence": "high",
                "review_status": "approved",
            }
        ]
        model["visual_decisions"] = [
            {
                "visual_decision_id": "VIS-001",
                "slide_number": 1,
                "visual_required": True,
                "rationale": "The approved message requires a relationship view.",
                "visual_form": "Source-derived relationship view",
                "source_requirement_ids": ["REQ-001"],
                "source_decision_ids": ["DEC-001"],
                "diagram_slug": "approved-view",
                "review_status": "approved",
            }
        ]
        model["diagram_specs"] = [
            {
                "slug": "approved-view",
                "title": "Approved view",
                "visual_form": "Source-derived relationship view",
                "direction": "LR",
                "source_requirement_ids": ["REQ-001"],
                "source_decision_ids": ["DEC-001"],
                "nodes": [
                    {
                        "id": "a",
                        "label": "Element A",
                        "source_requirement_ids": ["REQ-001"],
                        "source_decision_ids": ["DEC-001"],
                    }
                ],
                "edges": [],
            }
        ]

        with self.assertRaisesRegex(RuntimeError, "approved visual decision"):
            validate_diagram_specs(model, Path("diagram-specs.json"))

    def test_diagram_review_rejects_mermaid_control_syntax(self) -> None:
        requirement = Requirement(
            req_id="REQ-001",
            kind="explicit",
            category="domain-a",
            text="Explain outcome A.",
            source_path="rfp.md",
            source_excerpt="Explain outcome A.",
            source_fragment_ids=["FRAG-00001"],
            confidence="high",
        )
        model = response_model_to_json("Domain-neutral RFP", [requirement])
        model["response_decisions"] = [
            {
                "decision_id": "DEC-001",
                "statement": "Address outcome A.",
                "source_requirement_ids": ["REQ-001"],
                "source_fragment_ids": ["FRAG-00001"],
                "confidence": "high",
                "review_status": "approved",
            }
        ]
        model["visual_decisions"] = [
            {
                "visual_decision_id": "VIS-001",
                "slide_number": 1,
                "visual_required": True,
                "rationale": "The approved message requires a relationship view.",
                "visual_form": "Source-derived relationship view",
                "source_requirement_ids": ["REQ-001"],
                "source_decision_ids": ["DEC-001"],
                "diagram_slug": "approved-view",
                "review_status": "approved",
            }
        ]
        base_spec = {
            "slug": "approved-view",
            "title": "Approved View",
            "visual_form": "Source-derived relationship view",
            "direction": "LR",
            "visual_decision_id": "VIS-001",
            "source_requirement_ids": ["REQ-001"],
            "source_decision_ids": ["DEC-001"],
            "nodes": [
                {
                    "id": "a",
                    "label": "Element A",
                    "source_requirement_ids": ["REQ-001"],
                    "source_decision_ids": ["DEC-001"],
                },
                {
                    "id": "b",
                    "label": "Element B",
                    "source_requirement_ids": ["REQ-001"],
                    "source_decision_ids": ["DEC-001"],
                },
            ],
            "edges": [
                {
                    "source": "a",
                    "target": "b",
                    "label": "Approved relationship",
                    "source_requirement_ids": ["REQ-001"],
                    "source_decision_ids": ["DEC-001"],
                }
            ],
        }

        unsafe_values = [
            ("nodes", 0, "id", "a\nclick a https://example.invalid"),
            ("nodes", 0, "label", "Element A] --> injected[Injected"),
            ("edges", 0, "label", "Approved| --> injected[Injected"),
        ]
        for collection, index, field, unsafe_value in unsafe_values:
            spec = {
                **base_spec,
                "nodes": [dict(item) for item in base_spec["nodes"]],
                "edges": [dict(item) for item in base_spec["edges"]],
            }
            spec[collection][index][field] = unsafe_value
            model["diagram_specs"] = [spec]
            with self.subTest(collection=collection, field=field):
                with self.assertRaisesRegex(RuntimeError, "Mermaid-safe"):
                    validate_diagram_specs(model, Path("diagram-specs.json"))

    def test_assumption_review_allows_empty_and_requires_traceability_for_llm_items(self) -> None:
        requirement = Requirement(
            req_id="REQ-001",
            kind="explicit",
            category="domain-a",
            text="Explain outcome A.",
            source_path="rfp.md",
            source_excerpt="Explain outcome A.",
            source_fragment_ids=["FRAG-00001"],
            confidence="high",
        )
        model = response_model_to_json("Domain-neutral RFP", [requirement])
        model["response_decisions"] = [
            {
                "decision_id": "DEC-001",
                "statement": "Address outcome A.",
                "source_requirement_ids": ["REQ-001"],
                "source_fragment_ids": ["FRAG-00001"],
                "confidence": "high",
                "review_status": "approved",
            }
        ]
        validate_assumptions(model, Path("response-model.json"))

        model["assumptions"] = [
            {
                "assumption_id": "ASM-001",
                "assumption": "The unresolved condition for outcome A will be confirmed before commitment.",
                "reasoning": "The source leaves that condition open.",
                "linked_requirement_ids": ["REQ-001"],
                "source_fragment_ids": ["FRAG-00001"],
                "source_decision_ids": ["DEC-001"],
            }
        ]
        validate_assumptions(model, Path("response-model.json"))

        model["assumptions"][0]["source_decision_ids"] = ["DEC-999"]
        with self.assertRaisesRegex(RuntimeError, "unknown response decision"):
            validate_assumptions(model, Path("response-model.json"))

    def test_red_team_review_must_be_completed_by_the_llm(self) -> None:
        model = response_model_to_json("Domain-neutral RFP", [])
        with self.assertRaisesRegex(RuntimeError, "red-team review"):
            validate_red_team_review(model, Path("response-model.json"))

        model["red_team_review"] = {"status": "completed", "findings": []}
        validate_red_team_review(model, Path("response-model.json"))

    def test_coverage_review_requires_exact_slide_evidence_for_covered_requirements(self) -> None:
        requirement = Requirement(
            req_id="REQ-001",
            kind="explicit",
            category="domain-a",
            text="Explain outcome A.",
            source_path="rfp.md",
            source_excerpt="Explain outcome A.",
            source_fragment_ids=["FRAG-00001"],
            confidence="high",
        )
        model = response_model_to_json("Domain-neutral RFP", [requirement])
        model["slides"] = [
            {
                "slide_number": 1,
                "title": "Outcome A",
                "linked_requirement_ids": ["REQ-001"],
                "content_type": "prose",
                "content": "Arbitrary non-empty content.",
            }
        ]
        model["coverage_review"] = {
            "status": "completed",
            "entries": [
                {
                    "requirement_id": "REQ-001",
                    "slide_numbers": [1],
                    "status": "covered",
                    "reasoning": "The slide contains a complete answer.",
                    "evidence_quotes": [],
                }
            ],
        }

        with self.assertRaisesRegex(RuntimeError, "exact slide evidence"):
            build_coverage_rows(model)

    def test_coverage_review_rejects_non_text_reasoning(self) -> None:
        requirement = Requirement(
            req_id="REQ-001",
            kind="explicit",
            category="domain-a",
            text="Explain outcome A.",
            source_path="rfp.md",
            source_excerpt="Explain outcome A.",
            source_fragment_ids=["FRAG-00001"],
            confidence="high",
        )
        model = response_model_to_json("Domain-neutral RFP", [requirement])
        model["slides"] = [
            {
                "slide_number": 1,
                "title": "Outcome A",
                "linked_requirement_ids": ["REQ-001"],
                "content_type": "prose",
                "content": "Arbitrary non-empty content.",
            }
        ]
        model["coverage_review"] = {
            "status": "completed",
            "entries": [
                {
                    "requirement_id": "REQ-001",
                    "slide_numbers": [1],
                    "status": "covered",
                    "reasoning": 123,
                    "evidence_quotes": ["Arbitrary non-empty content."],
                }
            ],
        }

        with self.assertRaisesRegex(RuntimeError, "reasoning must be text"):
            build_coverage_rows(model)

    def test_coverage_review_rejects_non_text_evidence_quotes(self) -> None:
        requirement = Requirement(
            req_id="REQ-001",
            kind="explicit",
            category="domain-a",
            text="Explain outcome A.",
            source_path="rfp.md",
            source_excerpt="Explain outcome A.",
            source_fragment_ids=["FRAG-00001"],
            confidence="high",
        )
        model = response_model_to_json("Domain-neutral RFP", [requirement])
        model["slides"] = [
            {
                "slide_number": 1,
                "title": "Outcome A",
                "linked_requirement_ids": ["REQ-001"],
                "content_type": "prose",
                "content": "Evidence 123 is present.",
            }
        ]
        model["coverage_review"] = {
            "status": "completed",
            "entries": [
                {
                    "requirement_id": "REQ-001",
                    "slide_numbers": [1],
                    "status": "covered",
                    "reasoning": "The slide contains the answer.",
                    "evidence_quotes": [123],
                }
            ],
        }

        with self.assertRaisesRegex(RuntimeError, "evidence quotes must be non-empty text"):
            build_coverage_rows(model)

    def test_structural_links_never_claim_semantic_coverage(self) -> None:
        requirement = Requirement(
            req_id="REQ-001",
            kind="explicit",
            category="domain-a",
            text="Explain outcome A.",
            source_path="rfp.md",
            source_excerpt="Explain outcome A.",
            source_fragment_ids=["FRAG-00001"],
            confidence="high",
        )
        model = response_model_to_json("Domain-neutral RFP", [requirement])
        model["slides"] = [
            {
                "slide_number": 1,
                "title": "Arbitrary title",
                "linked_requirement_ids": ["REQ-001"],
                "content_type": "prose",
                "content": "Arbitrary non-empty content.",
            }
        ]

        rows = build_structural_coverage_rows(model)

        self.assertEqual(rows[0].status, "partial")


if __name__ == "__main__":
    unittest.main()
