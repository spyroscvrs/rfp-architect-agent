Specialist Pass Sequence

Step 1: Requirements Analyst
Purpose: Validate extracted asks, themes, and ambiguities.
Artifacts reviewed: working/extracted/documents.json, working/extracted/*.md, working/extracted/*.json, outputs/requirements.md
Output focus: Requirement coverage and extraction quality

Step 2: Implied Requirements Analyst
Purpose: Surface hidden asks, implied requirements, and response implications.
Artifacts reviewed: working/extracted/*.md, working/extracted/*.json, outputs/requirements.md, outputs/traceability.json
Output focus: Hidden requirements and proposal implications

Step 3: Assumptions Guardian
Purpose: Tighten proposal assumptions and remove non-protective items.
Artifacts reviewed: working/extracted/*.md, working/extracted/*.json, outputs/requirements.md, outputs/assumptions.md
Output focus: Protective assumptions with clear reasoning

Step 4: Storyboard Architect
Purpose: Shape the response narrative before detailed slide drafting.
Artifacts reviewed: outputs/requirements.md, outputs/assumptions.md, outputs/traceability.json, outputs/review/agentic-run.json
Output focus: Persuasive deck arc and must-have slides

Step 5: Slide Strategist
Purpose: Shape the deck into presentation-quality slide content.
Artifacts reviewed: outputs/requirements.md, outputs/assumptions.md, outputs/slide-pack.md, outputs/coverage-matrix.md
Output focus: Sharper titles, messages, and bullets

Step 6: Visual Strategist
Purpose: Select the right mix of visuals and supporting diagrams.
Artifacts reviewed: outputs/slide-pack.md, outputs/traceability.json, outputs/review/agentic-run.json
Output focus: Purposeful visual variety across the response

Step 7: Diagram Architect
Purpose: Generate and refine the diagram set in markdown form.
Artifacts reviewed: working/extracted/*.md, working/extracted/*.json, outputs/visual-plan.md, outputs/diagrams/*.md
Output focus: Only justified visuals with the right type

Step 8: Coverage Mapper
Purpose: Verify every requirement has an answer path.
Artifacts reviewed: outputs/requirements.md, outputs/slide-pack.md, outputs/coverage-matrix.md
Output focus: Requirement-to-slide coverage mapping

Step 9: Response Red Team
Purpose: Challenge unsupported claims, weak slides, and missing evidence.
Artifacts reviewed: working/extracted/documents.json, working/extracted/*.md, working/extracted/*.json, outputs/slide-pack.md, outputs/review/red-flags.md
Output focus: Prioritized issues and risks

Step 10: Red-Flag Auditor
Purpose: Summarize blockers and non-blocking risks before human review.
Artifacts reviewed: outputs/coverage-matrix.md, outputs/review/red-flags.md, outputs/traceability.json
Output focus: Clear blockers and warnings for the pursuit team
