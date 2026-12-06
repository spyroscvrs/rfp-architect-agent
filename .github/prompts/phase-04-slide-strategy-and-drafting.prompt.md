# Phase 04 - Slide strategy and drafting

Agent activation banner: `Forge / Slide Strategist | Phase 4`

Tasks

- Start only after Phase 3 and the agentic Solution Architect / Response Author / Assumptions Guardian gate are approved.
- Run `python -m rfp_architect run-phase <workspace> phase_4_slide_strategy_and_drafting` or the matching VS Code task.
- Read `outputs/review/approved-response-handoff.md` first as the compact approved-response bundle.
- Then open `outputs/response-model.json` as the structured edit surface, plus `outputs/response-authoring.md`, `outputs/technical-response-model.md`, `outputs/review/implied-requirements-handoff.md`, `outputs/review/pack-merge-handoff.md`, `outputs/requirements.md`, `outputs/traceability.json`, and `outputs/assumptions.md` only when you need deeper wording or traceability detail.
- Author `outputs/slide-pack.md` using the active LLM's reasoning. The runtime intentionally supplies no deterministic slide template or domain sections.
- Derive the sequence, titles, messages, and depth only from approved requirements and response decisions.
- Use `outputs/review/implied-requirements-handoff.md` so implied requirements and their `response_implication` values materially influence slide emphasis, slide selection, and message depth where the hidden ask deserves visible treatment.
- Use `outputs/review/pack-merge-handoff.md` so amendment precedence, clarification scope, and dense annex obligations remain visible in the slide story instead of disappearing into raw-pack detail.
- Every slide must contain: slide number, title, subtitle, RFP response intent, linked requirement IDs, linked response decision IDs, recommended visual, and non-empty prose or bullets.
- Each linked requirement must be supported by the slide's linked approved response decisions.
- Link every active requirement to at least one substantive slide.
- Write bidder-answer content, not author guidance. Reject wording such as "the response should", "the bidder should", or similar meta drafting language.
- Do not create a topic, product, component, pattern, commitment, or standard section merely because it is common elsewhere.
- Prefer response-ready wording over requirement restatement and default first-person promises.
- Do not select or draft diagram content in this phase.
- After the slide draft is substantive, switch to `Proof / Bidder Proof Mapper | Phase 4` and map bidder-owned proof needs in `outputs/response-model.json`.
- Populate `bidder_input_requirements` only when the approved evidence shows that the answer still depends on bidder-owned proof such as named personnel, certifications, references, commercials, or signed commitments.
- Write the human-readable insertion summary to `outputs/bidder-proof.md` through the runtime by keeping `bidder_input_requirements` complete, traceable, and aligned to exact slide numbers.
- Every bidder-proof entry must preserve the technical-response `input_id`, `linked_requirement_ids`, and `linked_decision_ids`, and must define `placeholder_token`, `insertion_instructions`, and `evidence_type`.

Approval behavior

- `approve-phase` parses the actual edited slide pack, validates requirement and response-decision provenance, validates bidder-proof mappings, rewrites `outputs/bidder-proof.md`, and writes the approved slides back to `outputs/response-model.json`.
- Approval records the exact slide-pack hash and bidder-proof hash. Any edit after approval blocks Phase 5 until Phase 4 is rerun and approved.
- An empty scaffold, unknown ID, missing content, unsupported provenance, uncovered requirement, or missing bidder-proof mapping blocks Phase 5.

Response rules

- Announce the active agent in the first line.
- Stop after this phase and request explicit approval before Phase 5.
