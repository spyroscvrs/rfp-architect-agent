# Phase 03 - Agentic solution-design, response authoring, and assumptions review

Agent sequence:

1. `Helix / Solution Architect | Phase 3 solution-design pass`
2. `Quill / Response Author | Phase 3 response-authoring pass`
3. `Shield / Assumptions Guardian | Phase 3`

Tasks

- Start only after Phase 2 is approved.
- Run `python -m rfp_architect run-phase <workspace> phase_3_assumptions` or the matching VS Code task before editing the response model.
- Read `outputs/technical-requirements.json`, `outputs/requirements.md`, `outputs/review/implied-requirements-handoff.md`, `outputs/review/pack-merge-handoff.md`, `outputs/traceability.json`, `outputs/response-model.json`, `outputs/response-authoring.md`, and `outputs/technical-response-model.md`.
- Treat Phase 3 as an agentic specialist loop. Deterministic code may scaffold and validate these artifacts, but it must not silently author proposal language or architecture content for the pack.

Solution Architect

- Review the approved requirements and source fragments using the active LLM's judgment.
- Populate `response_decisions` with only the response decisions justified for this RFP.
- Follow `response_decision_contract` exactly. Every decision must trace to approved requirement and source-fragment IDs.
- Every active requirement must be addressed by at least one approved response decision.
- Treat implied requirements as first-class response drivers: read `outputs/review/implied-requirements-handoff.md` and make sure each implied requirement's `evaluator_concern` and `response_implication` visibly influences the reviewed response design where it matters.
- Read `outputs/review/pack-merge-handoff.md` and keep amendment precedence, clarification scope, and dense annex obligations visible in the reviewed response design instead of rediscovering them from raw pack memory.
- Populate `technical_response_model` as the reviewed pre-slide technical response model.
- Follow `technical_response_model_contract` exactly, including bidder_inputs_required when bidder-owned evidence or elections will be needed later.
- When the evidence supports technical specificity, explain the intended treatment for applications, servers or runtimes, databases or storage, integrations, protocols, hosting or network boundaries, and control considerations. Expose tradeoffs, dependencies, and excluded scope instead of hiding them.
- Do not infer products, components, relationships, controls, environments, activities, or topics from a fixed taxonomy or previous RFP.
- Keep `response_scope_confirmed_empty` false when decisions are present. A non-empty active requirement set cannot pass without approved response decisions.

Response Author

- Run only after Helix has completed the reviewed response decisions and technical response model.
- Populate `response_authoring` with bidder-answer language for every active requirement.
- Follow `response_authoring_contract` exactly. Each entry must transform approved decisions into answer_narrative, delivery_commitment, technical_position, and risks_or_dependencies_exposed.
- Explicitly reject meta drafting language such as `the response should`, `the bidder should`, or `a viable bidder would`.
- Keep wording inside the approved decision and technical-response scope; do not invent scope, commitments, or products.
- Set `response_review_status` to `completed` only after the decision set, response authoring, and technical response model are complete and internally consistent.

Assumptions Guardian

- Run only after Helix and Quill have completed the response decisions, response authoring, and technical response model.
- Update only `assumptions` in `outputs/response-model.json`.
- Follow `assumption_contract`, including `source_decision_ids`, `linked_requirement_ids`, and `source_fragment_ids`.
- Read `outputs/review/implied-requirements-handoff.md` and use each implied requirement's `response_implication` and `evaluator_concern` to decide whether a protective assumption is needed.
- Read `outputs/review/pack-merge-handoff.md` and add assumptions when amendment precedence, clarification scope, or dense annex obligations still leave a protective gap in the proposal.
- Derive each assumption from an approved response decision, response authoring, and its unresolved evidence; never create assumptions directly from a standard checklist.
- An empty list is valid when the reviewed response exposes no unresolved matter.

Approval behavior

- `approve-phase` validates decisions, response authoring, the technical response model, and assumptions, records their approved digest, then renders `outputs/response-authoring.md`, `outputs/technical-response-model.md`, and `outputs/assumptions.md`.
- Any missing requirement decision, missing response authoring, incomplete technical response model, unknown ID, unsupported assumption, low confidence, or incomplete review blocks Phase 4.
- Editing approved Phase 3 artifacts later invalidates downstream phases until Phase 3 is rerun and approved.

Response rules

- Announce each active agent in sequence.
- Keep roles separate: Helix owns response decisions and the technical response model; Quill owns response authoring; Shield owns assumptions grounded in those reviewed artifacts.
- Stop after this phase and request explicit approval before Phase 4.
