Specialist Pass Sequence

Step 1: Helix / Solution Architect
Phase: phase_1_workspace_and_extraction_review
Purpose: Gate the workspace before specialist drafting starts and decide whether specialist work may begin.
Artifacts reviewed: working/extracted/documents.json, working/extracted/*.md, working/extracted/*.json, outputs/review/extraction-review.md, outputs/review/extraction-recovery.json, outputs/review/source-pack-assessment.json, outputs/review/red-flags.md, outputs/review/workflow-status.json
Output focus: Go/no-go for specialist drafting

Step 2: Scribe / Requirements Analyst
Phase: phase_2_requirement_framing
Purpose: Classify every source fragment and normalize explicit requirements without keyword matching.
Artifacts reviewed: working/extracted/documents.json, working/extracted/evidence-fragments.json, working/extracted/*.md, working/extracted/*.json, working/technical-requirements-review.json, outputs/review/extraction-review.md, outputs/review/extraction-recovery.json, outputs/review/source-pack-assessment.json
Output focus: Complete fragment dispositions and authoritative explicit requirements

Step 3: Signal / Implied Requirements Analyst
Phase: phase_2_requirement_framing
Purpose: Review classified evidence for grounded implied requirements and complete the validated handoff.
Artifacts reviewed: working/extracted/evidence-fragments.json, working/extracted/*.md, working/extracted/*.json, working/technical-requirements-review.json, outputs/review/extraction-recovery.json, outputs/review/source-pack-assessment.json
Output focus: Grounded implied requirements and completed Phase 2 review

Step 4: Helix / Solution Architect
Phase: phase_3_assumptions
Purpose: Own evidence-backed response decisions and the reviewed technical response model before slide drafting begins.
Artifacts reviewed: outputs/technical-requirements.json, outputs/review/implied-requirements-handoff.md, outputs/review/pack-merge-handoff.md, outputs/traceability.json, outputs/response-model.json, outputs/technical-response-model.md
Output focus: LLM-authored response decisions and reviewed technical response model

Step 5: Quill / Response Author
Phase: phase_3_assumptions
Purpose: Transform approved solution decisions into bidder-answer language for every active requirement.
Artifacts reviewed: outputs/technical-requirements.json, outputs/review/implied-requirements-handoff.md, outputs/review/pack-merge-handoff.md, outputs/response-model.json, outputs/technical-response-model.md, outputs/response-authoring.md
Output focus: LLM-authored bidder-answer response_authoring entries

Step 6: Shield / Assumptions Guardian
Phase: phase_3_assumptions
Purpose: Author only assumptions grounded in approved response decisions and their evidence.
Artifacts reviewed: outputs/review/implied-requirements-handoff.md, outputs/review/pack-merge-handoff.md, outputs/response-model.json, outputs/response-authoring.md, outputs/technical-response-model.md, outputs/traceability.json
Output focus: Grounded assumptions or an explicitly empty list

Step 7: Forge / Slide Strategist
Phase: phase_4_slide_strategy_and_drafting
Purpose: Own the slide sequence, narrative, and response-ready slide wording.
Artifacts reviewed: outputs/review/approved-response-handoff.md, outputs/review/implied-requirements-handoff.md, outputs/review/pack-merge-handoff.md, outputs/response-model.json, outputs/assumptions.md, outputs/traceability.json, outputs/slide-pack.md
Output focus: LLM-authored slide pack with complete requirement links

Step 8: Proof / Bidder Proof Mapper
Phase: phase_4_slide_strategy_and_drafting
Purpose: Map bidder-owned proof needs to exact slides, approved decisions, and explicit insertion placeholders.
Artifacts reviewed: outputs/review/approved-response-handoff.md, outputs/review/implied-requirements-handoff.md, outputs/review/pack-merge-handoff.md, outputs/response-model.json, outputs/technical-response-model.md, outputs/slide-pack.md, outputs/bidder-proof.md
Output focus: Completed bidder_input_requirements and bidder-proof insertion map

Step 9: Lens / Visual Strategist
Phase: phase_5_visuals_and_diagrams
Purpose: Record one traceable visual or content-only decision for every approved slide.
Artifacts reviewed: outputs/review/approved-response-handoff.md, outputs/review/implied-requirements-handoff.md, outputs/review/pack-merge-handoff.md, outputs/response-model.json, outputs/slide-pack.md
Output focus: Approved visual_decisions only; no diagram implementation

Step 10: Vector / Diagram Architect
Phase: phase_5_visuals_and_diagrams
Purpose: Implement only approved visual decisions as traceable diagram specs.
Artifacts reviewed: outputs/review/approved-response-handoff.md, outputs/response-model.json
Output focus: LLM-authored diagram specs for deterministic rendering

Step 11: Ledger / Coverage Mapper
Phase: phase_6_red_team_and_revision
Purpose: Judge every requirement against exact evidence in the actual final slide pack.
Artifacts reviewed: outputs/review/approved-response-handoff.md, outputs/response-model.json, outputs/slide-pack.md, outputs/traceability.json
Output focus: Structured semantic coverage review with exact slide quotations

Step 12: Anvil / Response Red Team
Phase: phase_6_red_team_and_revision
Purpose: Challenge unsupported claims, weak slides, and missing evidence without mutating approved artifacts; route corrections through reopen-phase.
Artifacts reviewed: outputs/review/approved-response-handoff.md, outputs/response-model.json, outputs/slide-pack.md, outputs/visual-plan.md, outputs/review/red-flags.md
Output focus: Structured findings resolved through an explicitly reopened owning phase or marked not applicable

Step 13: Beacon / Red-Flag Auditor
Phase: phase_6_red_team_and_revision
Purpose: Own the separate structured blocker, warning, and note audit before human review.
Artifacts reviewed: outputs/review/approved-response-handoff.md, outputs/response-model.json, outputs/coverage-matrix.md, outputs/review/red-team-findings.md, outputs/traceability.json
Output focus: Preserved red_flag_audit readiness record

Step 14: Helix / Solution Architect
Phase: phase_6_red_team_and_revision
Purpose: Perform the final readiness gate and decide the next action for the human operator.
Artifacts reviewed: outputs/review/approved-response-handoff.md, outputs/response-model.json, outputs/review/workflow-status.json, outputs/review/red-flags.md, outputs/coverage-matrix.md, outputs/review/red-team-findings.md
Output focus: Final readiness judgment and next action
