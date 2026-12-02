# Phase 03 - Response-design and assumptions review

Agent sequence:

1. `Atlas / RFP Architect | Phase 3 response-design gate`
2. `Shield / Assumptions Guardian | Phase 3`

Tasks

- Start only after Phase 2 is approved.
- Run `python -m rfp_architect run-phase <workspace> phase_3_assumptions` or the matching VS Code task before editing the response model.
- Read `outputs/technical-requirements.json`, `outputs/requirements.md`, `outputs/traceability.json`, and `outputs/response-model.json`.

RFP Architect response-design gate

- Review the approved requirements and source fragments using the active LLM's judgment.
- Populate `response_decisions` with only the response decisions justified for this RFP.
- Follow `response_decision_contract` exactly. Every decision must trace to approved requirement and source-fragment IDs.
- Every active requirement must be addressed by at least one approved response decision.
- Do not infer products, components, relationships, controls, environments, activities, or topics from a fixed taxonomy or previous RFP.
- Keep `response_scope_confirmed_empty` false when decisions are present. A non-empty active requirement set cannot pass without approved response decisions.
- Set `response_review_status` to `completed` only after the decision set is complete and internally consistent.

Assumptions Guardian

- Run only after Atlas has completed the response decisions.
- Update only `assumptions` in `outputs/response-model.json`.
- Follow `assumption_contract`, including `source_decision_ids`, `linked_requirement_ids`, and `source_fragment_ids`.
- Derive each assumption from an approved response decision and its unresolved evidence; never create assumptions directly from a standard checklist.
- An empty list is valid when the reviewed response exposes no unresolved matter.

Approval behavior

- `approve-phase` validates decisions and assumptions, records their approved digest, then renders `outputs/assumptions.md`.
- Any missing requirement decision, unknown ID, unsupported assumption, low confidence, or incomplete review blocks Phase 4.
- Editing approved decisions or assumptions later invalidates downstream phases until Phase 3 is rerun and approved.

Response rules

- Announce each active agent in sequence.
- Keep roles separate: Atlas owns response decisions and readiness; Shield owns assumptions grounded in those decisions.
- Stop after this phase and request explicit approval before Phase 4.
