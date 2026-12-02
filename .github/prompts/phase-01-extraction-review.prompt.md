# Phase 01 - Extraction review

Use this prompt file from the Copilot prompt picker.

Agent activation banner: Atlas / RFP Architect | Phase 1

Tasks

- Confirm the workspace exists and that `doctor <workspace>` already created it.
- If Phase 1 has not been run yet, use `python -m rfp_architect analyze <workspace> --title "<title>"` or the `RFP Architect: Analyze / Phase 1` task.
- Read `working/extracted/documents.json` first.
- Read `working/extracted/evidence-fragments.json` and confirm every extracted document produced reviewable fragments.
- Read the extracted markdown files in order.
- Read extracted structured JSON files when tables or hierarchy matter.
- Read `outputs/review/extraction-review.md`.
- Read `outputs/review/red-flags.md`.
- Summarize extraction gaps, blockers, and what evidence is ready.
- Confirm that `working/technical-requirements-review.json` exists as an unreviewed Phase 2 scaffold; do not classify it in Phase 1.

Response rules

- Announce the active agent in the first line.
- Do not create later-phase drafting artifacts in this phase.
- Stop after this phase.
- Ask for explicit user approval before moving to Phase 2.
- When the user approves, use `python -m rfp_architect approve-phase <workspace>` or the `RFP Architect: Approve Current Phase` task.
