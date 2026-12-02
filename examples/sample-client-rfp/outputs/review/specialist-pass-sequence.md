Specialist Pass Sequence

Step 1: Atlas / RFP Architect
Phase: phase_1_workspace_and_extraction_review
Purpose: Gate the workspace before specialist drafting starts and decide whether specialist work may begin.
Artifacts reviewed: working/extracted/documents.json, working/extracted/*.md, working/extracted/*.json, outputs/review/extraction-review.md, outputs/review/red-flags.md, outputs/review/workflow-status.json
Output focus: Go/no-go for specialist drafting

Step 2: Scribe / Requirements Analyst
Phase: phase_2_requirement_framing
Purpose: Classify every source fragment and normalize explicit requirements without keyword matching.
Artifacts reviewed: working/extracted/documents.json, working/extracted/evidence-fragments.json, working/extracted/*.md, working/extracted/*.json, working/technical-requirements-review.json, outputs/review/extraction-review.md
Output focus: Complete fragment dispositions and authoritative explicit requirements

Step 3: Signal / Implied Requirements Analyst
Phase: phase_2_requirement_framing
Purpose: Review classified evidence for grounded implied requirements and complete the validated handoff.
Artifacts reviewed: working/extracted/evidence-fragments.json, working/extracted/*.md, working/extracted/*.json, working/technical-requirements-review.json
Output focus: Grounded implied requirements and completed Phase 2 review

Step 4: Atlas / RFP Architect
Phase: phase_3_assumptions
Purpose: Review and approve the response decisions that later specialists may use.
Artifacts reviewed: outputs/technical-requirements.json, outputs/traceability.json, outputs/response-model.json
Output focus: LLM-authored, evidence-linked response decisions

Step 5: Shield / Assumptions Guardian
Phase: phase_3_assumptions
Purpose: Author only assumptions grounded in approved response decisions and their evidence.
Artifacts reviewed: outputs/response-model.json, outputs/traceability.json
Output focus: Grounded assumptions or an explicitly empty list

Step 6: Forge / Slide Strategist
Phase: phase_4_slide_strategy_and_drafting
Purpose: Own the slide sequence, narrative, and response-ready slide wording.
Artifacts reviewed: outputs/response-model.json, outputs/assumptions.md, outputs/traceability.json, outputs/slide-pack.md
Output focus: LLM-authored slide pack with complete requirement links

Step 7: Lens / Visual Strategist
Phase: phase_5_visuals_and_diagrams
Purpose: Record one traceable visual or content-only decision for every approved slide.
Artifacts reviewed: outputs/response-model.json, outputs/slide-pack.md
Output focus: Approved visual_decisions only; no diagram implementation

Step 8: Vector / Diagram Architect
Phase: phase_5_visuals_and_diagrams
Purpose: Implement only approved visual decisions as traceable diagram specs.
Artifacts reviewed: outputs/response-model.json
Output focus: LLM-authored diagram specs for deterministic rendering

Step 9: Ledger / Coverage Mapper
Phase: phase_6_red_team_and_revision
Purpose: Judge every requirement against exact evidence in the actual final slide pack.
Artifacts reviewed: outputs/response-model.json, outputs/slide-pack.md, outputs/traceability.json
Output focus: Structured semantic coverage review with exact slide quotations

Step 10: Anvil / Response Red Team
Phase: phase_6_red_team_and_revision
Purpose: Challenge unsupported claims, weak slides, and missing evidence without mutating approved artifacts; route corrections through reopen-phase.
Artifacts reviewed: outputs/response-model.json, outputs/slide-pack.md, outputs/visual-plan.md, outputs/review/red-flags.md
Output focus: Structured findings resolved through an explicitly reopened owning phase or marked not applicable

Step 11: Beacon / Red-Flag Auditor
Phase: phase_6_red_team_and_revision
Purpose: Own the separate structured blocker, warning, and note audit before human review.
Artifacts reviewed: outputs/response-model.json, outputs/coverage-matrix.md, outputs/review/red-team-findings.md, outputs/traceability.json
Output focus: Preserved red_flag_audit readiness record

Step 12: Atlas / RFP Architect
Phase: phase_6_red_team_and_revision
Purpose: Perform the final readiness gate and decide the next action for the human operator.
Artifacts reviewed: outputs/response-model.json, outputs/review/workflow-status.json, outputs/review/red-flags.md, outputs/coverage-matrix.md, outputs/review/red-team-findings.md
Output focus: Final readiness judgment and next action
