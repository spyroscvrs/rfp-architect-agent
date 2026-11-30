Prompt: Analyze an RFP workspace

Use the local toolkit in this repo together with GitHub Copilot in VS Code.

Steps:
1. Run the doctor command first so you know whether MarkItDown is available.
2. If the workspace does not exist, initialize it.
3. Confirm the user has placed the client files into <workspace>/inputs/raw.
4. Run analyze to prepare the drafting workspace.
5. Read these outputs and summarize the preparation status for the user:
   - working/extracted/documents.json
   - working/extracted/*.md
   - working/extracted/*.json
   - outputs/requirements.md
   - outputs/assumptions.md
   - outputs/slide-pack.md
   - outputs/visual-plan.md
   - outputs/coverage-matrix.md
   - outputs/review/red-flags.md
   - outputs/review/specialist-pass-sequence.md
   - outputs/review/workflow-status.json
   - outputs/review/copilot-runbook.md
6. If any binary files were not extracted, tell the user plainly and treat the red-flag report as a blocker.
7. Stop after the preparation summary and wait for user confirmation before moving into the next major phase.
8. Use the runbook phase-by-phase in Copilot rather than running the full specialist workflow from one prompt.

Suggested commands:
- export PYTHONPATH="$PWD/src"
- python3 -m rfp_architect doctor
- python3 -m rfp_architect init-workspace <workspace>
- python3 -m rfp_architect analyze <workspace> --title "<title>"
- Windows equivalent: use `py -3` and set `$env:PYTHONPATH="$PWD\src"`
