# Phase 05 - Visuals and diagrams

Agent sequence:

1. `Lens / Visual Strategist | Phase 5`
2. `Vector / Diagram Architect | Phase 5`

Tasks

- Start only after Phase 4 is approved and unchanged.
- Run `python -m rfp_architect run-phase <workspace> phase_5_visuals_and_diagrams` or the matching VS Code task.
- Read `outputs/review/approved-response-handoff.md` first as the compact approved-response bundle.
- Then read the approved slides, `outputs/review/implied-requirements-handoff.md`, `outputs/review/pack-merge-handoff.md`, response decisions, `visual_decision_contract`, and `diagram_contract` in `outputs/response-model.json` only when you need deeper implementation detail.

Lens / Visual Strategist

- update `visual_strategy_review` and `visual_decisions`; do not edit `diagram_specs`.
- complete the pack-level `visual_strategy_review` first with an overall strategy, supplemental notes, a `diagram_set_sufficiency_rationale`, an `alternative_visual_options_reviewed` summary, and—when every approved slide remains content-only—an explicit `why_all_content_only_is_acceptable` acknowledgement.
- author exactly one approved visual decision for every approved slide.
- use `outputs/review/implied-requirements-handoff.md` so implied requirements and their `response_implication` values can influence whether a slide remains content-only or needs a visual.
- use `outputs/review/pack-merge-handoff.md` so visuals do not hide amendment precedence, clarified scope, or dense annex obligations that the reviewed pack merge surfaced.
- record whether the slide is content-only or requires a diagram, the rationale, source requirement IDs, source response-decision IDs, and—when required—an arbitrary source-derived `visual_form` plus a unique diagram slug.
- content-only is valid. No diagram family or count is mandatory, but an all-content-only outcome must be explicitly justified in `visual_strategy_review`.
- choose visual forms from approved messages only; do not use a predefined visual catalog.

Vector / Diagram Architect

- Update only `diagram_specs`; do not alter Lens's visual decisions.
- Implement only visual decisions with `visual_required: true`, link each spec through `visual_decision_id`, and copy the approved `visual_form` exactly into the specification.
- Trace every diagram, node, and edge to approved requirement IDs and response-decision IDs.
- Use plain-text labels only: no `<br>`, inline HTML, Mermaid directives, or decorative markup.
- Omit unsupported subjects or relationships instead of inventing a fallback visual.

Approval behavior

- `approve-phase` validates Lens's exact one-per-slide decisions and Vector's separate implementations, then renders `outputs/visual-plan.md`, `outputs/diagrams/diagram-specs.json`, and Markdown/Mermaid artifacts.
- Approval records a digest of `visual_decisions` and `diagram_specs`; later mutation blocks Phase 6.
- Zero diagrams is valid when every slide has an approved content-only decision.

Response rules

- Announce each active agent in sequence.
- Keep roles separate: Lens decides and justifies; Vector implements only approved visual decisions.
- Stop after this phase and request explicit approval before Phase 6.
