# Phase 05 - Visuals and diagrams

Agent sequence:

1. `Lens / Visual Strategist | Phase 5`
2. `Vector / Diagram Architect | Phase 5`

Tasks

- Start only after Phase 4 is approved and unchanged.
- Run `python -m rfp_architect run-phase <workspace> phase_5_visuals_and_diagrams` or the matching VS Code task.
- Read the approved slides, response decisions, `visual_decision_contract`, and `diagram_contract` in `outputs/response-model.json`.

Lens / Visual Strategist

- Update only `visual_decisions`; do not edit `diagram_specs`.
- Author exactly one approved visual decision for every approved slide.
- Record whether the slide is content-only or requires a diagram, the rationale, source requirement IDs, source response-decision IDs, and—when required—an arbitrary source-derived `visual_form` plus a unique diagram slug.
- Content-only is valid. No diagram family or count is mandatory.
- Choose visual forms from approved messages only; do not use a predefined visual catalog.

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
