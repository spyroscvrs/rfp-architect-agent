# Phase 04 - Slide strategy and drafting

Agent activation banner: `Forge / Slide Strategist | Phase 4`

Tasks

- Start only after Phase 3 and the RFP Architect response-design gate are approved.
- Run `python -m rfp_architect run-phase <workspace> phase_4_slide_strategy_and_drafting` or the matching VS Code task.
- Read `outputs/response-model.json`, `outputs/requirements.md`, `outputs/traceability.json`, and `outputs/assumptions.md`.
- Author `outputs/slide-pack.md` using the active LLM's reasoning. The runtime intentionally supplies no deterministic slide template or domain sections.
- Derive the sequence, titles, messages, and depth only from approved requirements and response decisions.
- Every slide must contain: slide number, title, subtitle, RFP response intent, linked requirement IDs, linked response decision IDs, recommended visual, and non-empty prose or bullets.
- Each linked requirement must be supported by the slide's linked approved response decisions.
- Link every active requirement to at least one substantive slide.
- Do not create a topic, product, component, pattern, commitment, or standard section merely because it is common elsewhere.
- Prefer response-ready wording over requirement restatement and default first-person promises.
- Do not select or draft diagram content in this phase.

Approval behavior

- `approve-phase` parses the actual edited slide pack, validates requirement and response-decision provenance, and writes the approved slides back to `outputs/response-model.json`.
- Approval records the exact slide-pack hash. Any edit after approval blocks Phase 5 until Phase 4 is rerun and approved.
- An empty scaffold, unknown ID, missing content, unsupported provenance, or uncovered requirement blocks Phase 5.

Response rules

- Announce the active agent in the first line.
- Stop after this phase and request explicit approval before Phase 5.
