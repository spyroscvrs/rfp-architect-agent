Copilot Runbook

Workspace: examples/sample-client-rfp
Title: Sample Client RFP

This repo is operated with GitHub Copilot inside VS Code.
Do not configure provider credentials or a repo-local AI bridge.
Choose the organization-approved model in the Copilot UI and use this runbook.

Segmentation rule:
- Do not run the full end-to-end flow from one vague prompt.
- Complete one phase, report the result, then stop after this phase.
- Wait for explicit user approval before starting the next phase.
- Agent activation banner: every specialist response must start by announcing the active agent and phase.

Artifacts to review first:
- working/extracted/documents.json
- working/extracted/*.md
- working/extracted/*.json
- outputs/review/extraction-review.md
- outputs/review/red-flags.md

Extracted documents in this run: 1
Candidate requirements detected: 4

Phase 1 - Workspace and extraction review
Lead agent: Atlas / Workflow Conductor
Prompt:
Announce the active agent, review the extracted artifacts, confirm the workspace structure, and summarize any extraction gaps or blockers. Stop after this phase.
Files expected in this phase:
- working/extracted/documents.json
- working/extracted/*.md
- working/extracted/*.json
- outputs/review/extraction-review.md
- outputs/review/red-flags.md
- outputs/review/workflow-status.json
Exit rule: ask the user for explicit approval before moving to Phase 2.

Phase 2 - Requirement framing
Lead agents: Scribe / Requirements Analyst, then Signal / Implied Requirements Analyst
Prompt:
Announce the active agent, create outputs/requirements.md and outputs/traceability.json from the extracted evidence, then summarize the explicit requirements, implied requirements, and technical drivers. Stop after this phase.
Files to review or refine in this phase:
- outputs/requirements.md
- outputs/traceability.json
Exit rule: ask the user for explicit approval before moving to Phase 3.

Phase 3 - Assumptions only
Lead agent: Shield / Assumptions Guardian
Prompt:
Announce the active agent, create outputs/assumptions.md, and draft a rich technical assumptions set focused on architecture, integration, security, environments, testing, migration, and delivery prerequisites. Stop after this phase.
Primary file to improve in this phase:
- outputs/assumptions.md
Exit rule: ask the user for explicit approval before moving to Phase 4.

Phase 4 - Storyboard and slide drafting
Lead agents: Arc / Storyboard Architect, then Forge / Slide Strategist
Prompt:
Announce the active agent, create outputs/slide-pack.md, and draft a richer technology-focused slide pack that scales with the RFP size. Favor solution architecture, integration, security, engineering, deployment, migration, and development approach. Stop after this phase.
Primary file to improve in this phase:
- outputs/slide-pack.md
Exit rule: ask the user for explicit approval before moving to Phase 5.

Phase 5 - Visuals and diagrams
Lead agents: Lens / Visual Strategist, then Vector / Diagram Architect
Prompt:
Announce the active agent, create outputs/visual-plan.md, and draft a diagram set that grows with the RFP size. Use more than one diagram family when justified and keep labels plain text only: no <br>, no inline HTML, no decorative markup. Stop after this phase.
Primary files to improve in this phase:
- outputs/visual-plan.md
- outputs/diagrams/*.md
Exit rule: ask the user for explicit approval before moving to Phase 6.

Phase 6 - Red-team and revision
Lead agents: Ledger / Coverage Mapper, Anvil / Response Red Team, then Beacon / Red-Flag Auditor
Prompt:
Announce the active agent, create outputs/coverage-matrix.md if missing, red-team the current response pack, identify weak or generic technical content, revise the draft, and then stop after this phase.
Files to review and revise in this phase:
- outputs/assumptions.md
- outputs/slide-pack.md
- outputs/visual-plan.md
- outputs/coverage-matrix.md
- outputs/review/red-flags.md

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
