Agent pack

Front-door agent
- rfp-architect.md

Specialist agents
- requirements-analyst.md
- implied-requirements-analyst.md
- assumptions-guardian.md
- storyboard-architect.md
- slide-strategist.md
- visual-strategist.md
- diagram-architect.md
- coverage-mapper.md
- response-red-team.md
- red-flag-auditor.md
- workflow-conductor.md

Recommended usage

- Use rfp-architect.md as the main visible persona in VS Code.
- Use the specialist agents when you want focused review or when your editor supports switching personas.
- Even when only one visible agent is used, its job is to follow the specialist sequence rather than acting as one loose generalist.
- Recommended review order:
  1. workflow-conductor (entry gate)
  2. requirements-analyst
  3. implied-requirements-analyst
  4. assumptions-guardian
  5. storyboard-architect
  6. slide-strategist
  7. visual-strategist
  8. diagram-architect
  9. coverage-mapper
  10. response-red-team
  11. red-flag-auditor
  12. workflow-conductor (final readiness gate)

Shared reporting template for specialist agents

Every specialist review should report in this shape:
- Subject: requirement id, slide number, file, or artifact area
- Severity: blocker | warning | improvement
- Evidence: source artifact path or extracted output reference
- Finding: what is wrong, weak, missing, or risky
- Recommended action: what should change
- Open question: only when clarification is still needed
