# Phase 02 - Agentic technical requirement framing

Agent activation banner: Scribe / Requirements Analyst | Phase 2

Tasks

- Start this phase only after Phase 1 has been approved.
- Read `working/extracted/documents.json`.
- Read `working/extracted/evidence-fragments.json` and the extracted markdown artifacts in source order.
- Read extracted structured JSON when table or document hierarchy matters.
- Read `working/technical-requirements-review.json`.
- Read `outputs/review/extraction-recovery.json` so any accepted recovery path is understood before requirement framing.
- Read `outputs/review/source-pack-assessment.json` before classifying fragments.
- Read `outputs/review/requirement-framing-review.md` for the neutral batch queue and source-order completion workflow.
- Set `source_pack_assessment_acknowledged` to `true` in `working/technical-requirements-review.json` once the Phase 1 pack-family, sufficiency, and merge guidance have been incorporated into the review.
- Record pack-level amendment or clarification handling in `pack_merge_notes` so later reviewers know how the requirement set was merged.
- Use `review_batches` in `working/technical-requirements-review.json` as a neutral source-order review queue for large packs. Update each batch only with progress state such as `unreviewed`, `in_progress`, or `completed`; do not add suggested classifications or bootstrap requirement candidates.
- Before running the Phase 2 command, classify every source fragment in `fragment_dispositions` using its full source context.
- Do not use requirement keywords or modal-word matching as the decision rule. Determine each fragment's function from its meaning, document role, section, table headers, adjacent context, and Q&A relationship.
- Keep client questions, client answers, technical requirements, technical constraints, technical assumptions, evaluation criteria, technical context, and non-technical material distinct.
- Add normalized atomic technical requirements to `requirements`, with source fragment IDs, explicit/implied kind, technical category, confidence, mandatory status when known, expected response type, and active/superseded status.
- For every implied requirement, also capture `signal_source_fragment_ids`, `why_it_is_implied`, `evaluator_concern`, and `response_implication` so later phases can use the hidden expectation directly.
- Record every client answer in `qa_resolutions`; a question must never become an operative requirement by itself.
- Then switch to Signal / Implied Requirements Analyst before running the phase command. Signal reviews the same evidence and structured review for grounded implied requirements and response implications.
- Signal sets `review_status` to `completed` only after both passes are complete, every fragment has a disposition, and no `unclear` item remains.
- Then use `python -m rfp_architect run-phase <workspace> phase_2_requirement_framing` or the `RFP Architect: Run Phase 2` task. The runtime validates the combined agent review and writes `outputs/technical-requirements.json`, `outputs/requirements.md`, and `outputs/traceability.json`.

Response rules

- Announce the active agent in the first line.
- Every source fragment must receive a disposition; do not silently drop content.
- Keep explicit and implied requirements distinct.
- Preserve the source's own scope; do not exclude or promote material by applying a predefined domain boundary.
- Stop after this phase.
- Ask for explicit user approval before moving to Phase 3.
- When the user approves, use `python -m rfp_architect approve-phase <workspace>` or the `RFP Architect: Approve Current Phase` task.
