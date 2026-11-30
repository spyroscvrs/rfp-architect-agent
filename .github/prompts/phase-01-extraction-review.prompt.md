# Phase 01 - Extraction review

Use this prompt file from the Copilot prompt picker.

Agent activation banner: Atlas / Workflow Conductor | Phase 1

Tasks

- Confirm the workspace exists and that `doctor <workspace>` already created it.
- Read `working/extracted/documents.json` first.
- Read the extracted markdown files in order.
- Read extracted structured JSON files when tables or hierarchy matter.
- Read `outputs/review/extraction-review.md`.
- Read `outputs/review/red-flags.md`.
- Summarize extraction gaps, blockers, and what evidence is ready.

Response rules

- Announce the active agent in the first line.
- Do not create later-phase drafting artifacts in this phase.
- Stop after this phase.
- Ask for explicit user approval before moving to Phase 2.
