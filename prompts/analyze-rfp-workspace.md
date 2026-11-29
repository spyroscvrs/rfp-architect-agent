Prompt: Analyze an RFP workspace

Use the local toolkit in this repo.

Steps:
1. Run the doctor command first so you know whether Docling is available.
2. If the workspace does not exist, initialize it.
3. Analyze the workspace.
4. Read these outputs and summarize the result for the user:
   - working/extracted/documents.json
   - working/extracted/*.md
   - working/extracted/*.json
   - outputs/requirements.md
   - outputs/assumptions.md
   - outputs/slide-pack.md
   - outputs/visual-plan.md
   - outputs/coverage-matrix.md
   - outputs/review/specialist-pass-sequence.md
   - outputs/review/red-flags.md
5. If any binary files were not extracted, tell the user plainly and treat the red-flag report as a blocker.

Suggested commands:
- .venv/bin/python -m rfp_architect doctor
- .venv/bin/python -m rfp_architect init-workspace <workspace>
- .venv/bin/python -m rfp_architect analyze <workspace> --title "<title>"
- Windows equivalent: .venv\\Scripts\\python.exe -m rfp_architect ...
