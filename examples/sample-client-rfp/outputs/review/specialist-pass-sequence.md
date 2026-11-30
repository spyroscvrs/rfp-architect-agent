Specialist Pass Sequence

Step 1: Workflow Conductor
Purpose: Gate the workspace before specialist drafting starts.
Artifacts reviewed: working/extracted/documents.json, outputs/review/red-flags.md, outputs/review/workflow-status.json
Output focus: Go/no-go for editor-driven drafting

Step 2: Requirements Analyst
Purpose: Validate extracted asks, themes, and ambiguities.
Artifacts reviewed: working/extracted/documents.json, working/extracted/*.md, working/extracted/*.json, outputs/requirements.md
Output focus: Requirement coverage and extraction quality

Step 3: Implied Requirements Analyst
Purpose: Surface hidden asks, implied requirements, and response implications.
Artifacts reviewed: working/extracted/*.md, working/extracted/*.json, outputs/requirements.md, outputs/traceability.json
Output focus: Hidden requirements and proposal implications

Step 4: Assumptions Guardian
Purpose: Draft protective assumptions and remove non-protective items.
Artifacts reviewed: working/extracted/*.md, working/extracted/*.json, outputs/requirements.md, outputs/assumptions.md
Output focus: Protective assumptions with clear reasoning

Step 5: Storyboard Architect
Purpose: Shape the response narrative before slide wording is finalized.
Artifacts reviewed: outputs/requirements.md, outputs/assumptions.md, outputs/traceability.json, outputs/review/copilot-runbook.md
Output focus: Persuasive deck arc and must-have slides

Step 6: Slide Strategist
Purpose: Draft response-ready slide content.
Artifacts reviewed: outputs/requirements.md, outputs/assumptions.md, outputs/slide-pack.md, outputs/coverage-matrix.md
Output focus: Sharper titles, messages, and bullets

Step 7: Visual Strategist
Purpose: Select the right mix of visuals and supporting diagrams.
Artifacts reviewed: outputs/slide-pack.md, outputs/visual-plan.md, outputs/review/copilot-runbook.md
Output focus: Purposeful visual variety across the response

Step 8: Diagram Architect
Purpose: Generate and refine the diagram set in markdown form.
Artifacts reviewed: working/extracted/*.md, working/extracted/*.json, outputs/visual-plan.md, outputs/diagrams/*.md
Output focus: Only justified visuals with the right type

Step 9: Coverage Mapper
Purpose: Verify every requirement has an answer path.
Artifacts reviewed: outputs/requirements.md, outputs/slide-pack.md, outputs/coverage-matrix.md
Output focus: Requirement-to-slide coverage mapping

Step 10: Response Red Team
Purpose: Challenge unsupported claims, weak slides, and missing evidence.
Artifacts reviewed: working/extracted/documents.json, working/extracted/*.md, working/extracted/*.json, outputs/slide-pack.md, outputs/review/red-flags.md
Output focus: Prioritized issues and risks

Step 11: Red-Flag Auditor
Purpose: Summarize blockers and non-blocking risks before human review.
Artifacts reviewed: outputs/coverage-matrix.md, outputs/review/red-flags.md, outputs/traceability.json
Output focus: Clear blockers and warnings for the pursuit team

Step 12: Workflow Conductor
Purpose: Perform the final readiness gate before human sign-off.
Artifacts reviewed: outputs/review/workflow-status.json, outputs/review/copilot-runbook.md, outputs/review/red-flags.md
Output focus: Final editor-driven readiness judgment
