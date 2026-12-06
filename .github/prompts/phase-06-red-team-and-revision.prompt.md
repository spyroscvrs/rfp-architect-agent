# Phase 06 - Final review and readiness

Agent sequence:

1. `Ledger / Coverage Mapper | Phase 6`
2. `Anvil / Response Red Team | Phase 6`
3. `Beacon / Red-Flag Auditor | Phase 6`
4. `Helix / Solution Architect | Final readiness gate`

Tasks

- Start only after Phase 5 is approved and unchanged.
- Run `python -m rfp_architect run-phase <workspace> phase_6_red_team_and_revision` or the matching VS Code task to create the structural baseline.
- Review `outputs/review/approved-response-handoff.md` first as the compact approved-response bundle.
- Review the actual final `outputs/slide-pack.md`, not an earlier model snapshot.
- Reopen larger approved artifacts only when a finding needs deeper wording, traceability, or source drill-down.
- Phase 6 is review-only for artifacts approved in Phases 2-5. Do not mutate requirements, response decisions, assumptions, slides, visual decisions, or diagram specifications here.
- If a material correction is required, block final approval and run `python -m rfp_architect reopen-phase <workspace> <owning-phase>` before the owning specialist revises anything.

Ledger / Coverage Mapper

- Populate `coverage_review` in `outputs/response-model.json` with exactly one entry per active requirement.
- Judge substantive answer quality from the final slide content; linked IDs alone are not proof of coverage.
- For every `covered` entry, provide one or more `evidence_quotes` copied exactly from the referenced slide content and explain the reasoning.
- Use only `covered`, `partial`, `not covered`, or `assumption-based`; never promote a weak or thematic mention to covered.

Anvil / Response Red Team

- Challenge unsupported claims, weak answers, omissions, contradictions, assumptions presented as facts, and visuals exceeding approved content.
- Do not revise approved response artifacts in this phase; identify the owning earlier phase for every required correction.
- Populate `red_team_review` only after every recorded finding has been resolved in an approved earlier-phase cycle or judged not applicable.

Beacon / Red-Flag Auditor

- Populate only `red_flag_audit`; do not overwrite coverage or red-team findings.
- Classify each finding as blocker, warning, or note and record its resolution status.
- Open blockers prevent final readiness; warnings and notes remain visible in `outputs/review/red-flags.md`.

Final review binding

- After all review-only judgments are finished, compute the final review digest:

```bash
python -m rfp_architect review-digest <workspace>
```

- Copy that exact digest into `reviewed_artifact_sha256` in `coverage_review`, `red_team_review`, and `red_flag_audit`.
- Any later change to a final slide, response decision, assumption, visual decision, or diagram spec invalidates the approved phase baseline and must be rejected rather than silently resealed in Phase 6.

Approval behavior

- Final `approve-phase` reparses the actual slide pack, validates response-decision provenance, visuals, diagrams, semantic coverage evidence, red-team findings, Beacon findings, and all three matching review digests.
- Final readiness requires every requirement to be `covered`, no open Beacon blocker, no stale review, a completed workflow state, a submission-ready candidate state, and all bidder-owned input requirements resolved or explicitly marked not applicable.
- Final `approve-phase` also writes `outputs/final-submission-pack.md`; treat that file as the canonical final submission candidate for human polish rather than treating the workflow seal alone as the deliverable.

Response rules

- Announce each active agent in sequence.
- Keep facts, decisions, assumptions, coverage judgment, red-team critique, and readiness audit distinct.
- Stop after the final readiness result.
