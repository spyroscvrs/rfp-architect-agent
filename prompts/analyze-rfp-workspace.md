Prompt: Analyze an RFP workspace

Use the local toolkit in this repo.

Steps:
1. Run the doctor command first so you know whether Docling is available.
2. If the workspace does not exist, initialize it.
3. Confirm the user has placed the client files into <workspace>/inputs/raw.
4. Analyze the workspace.
5. Read these outputs and summarize the result for the user:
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
6. If any binary files were not extracted, tell the user plainly and treat the red-flag report as a blocker.

Suggested commands:
- export PYTHONNOUSERSITE=1
- export PYTHONPATH="$PWD/.runtime/site:$PWD/src"
- python3 -m pip install --isolated --disable-pip-version-check --no-cache-dir --upgrade --target .runtime/site -r requirements-runtime.txt
- python3 -m rfp_architect doctor
- python3 -m rfp_architect init-workspace <workspace>
- python3 -m rfp_architect analyze <workspace> --title "<title>"
- Windows equivalent: use `py -3` and set `$env:PYTHONPATH="$PWD\.runtime\site;$PWD\src"`
