Prompt: Refine proposal outputs

Read the generated proposal artifacts and improve them without inventing unsupported facts.

Focus:
- tighten slide wording
- keep assumptions concise and protective
- keep visuals only where they help
- separate client facts from proposal assumptions
- respect the coverage matrix and red-flag report
- favor technology, solution architecture, integration, engineering, testing, migration, and deployment depth over commercial positioning
- keep the response segmented: improve only the requested phase and stop

Read:
- working/extracted/*.md
- working/extracted/*.json
- outputs/requirements.md
- outputs/assumptions.md
- outputs/slide-pack.md
- outputs/visual-plan.md
- outputs/coverage-matrix.md
- outputs/review/red-flags.md
- outputs/review/workflow-status.json

Then:
- propose wording improvements
- identify any unsupported claims
- identify any slides that should stay content-only
- identify any requirements that still need stronger explicit coverage
- identify where the critique loop should trigger a rewrite instead of a small wording tweak
