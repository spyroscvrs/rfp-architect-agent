Copilot Runbook

Workspace: examples/sample-client-rfp
Title: Sample Client RFP

This repo is operated with GitHub Copilot inside VS Code.
Do not configure provider credentials or a repo-local AI bridge.
Choose the organization-approved model in the Copilot UI and use this runbook.

Recommended Copilot prompt:
Run the specialist workflow for this workspace. Start with Workflow Conductor, then review extracted artifacts, validate explicit and implied requirements, draft protective assumptions, shape the deck, choose visuals selectively, draft diagrams in markdown, check coverage, red-team the result, and finish with a red-flag audit.

Artifacts to review first:
- working/extracted/documents.json
- working/extracted/*.md
- working/extracted/*.json
- outputs/requirements.md
- outputs/traceability.json
- outputs/review/red-flags.md

Extracted documents in this run: 1
Candidate requirements detected: 4

Specialist order:
- Step 1: Workflow Conductor — Gate the workspace before specialist drafting starts.
- Step 2: Requirements Analyst — Validate extracted asks, themes, and ambiguities.
- Step 3: Implied Requirements Analyst — Surface hidden asks, implied requirements, and response implications.
- Step 4: Assumptions Guardian — Draft protective assumptions and remove non-protective items.
- Step 5: Storyboard Architect — Shape the response narrative before slide wording is finalized.
- Step 6: Slide Strategist — Draft response-ready slide content.
- Step 7: Visual Strategist — Select the right mix of visuals and supporting diagrams.
- Step 8: Diagram Architect — Generate and refine the diagram set in markdown form.
- Step 9: Coverage Mapper — Verify every requirement has an answer path.
- Step 10: Response Red Team — Challenge unsupported claims, weak slides, and missing evidence.
- Step 11: Red-Flag Auditor — Summarize blockers and non-blocking risks before human review.
- Step 12: Workflow Conductor — Perform the final readiness gate before human sign-off.

Output expectation:
- final slide content should read like a vendor response
- implied concerns must be surfaced, not buried
- unsupported claims must be challenged before sign-off
