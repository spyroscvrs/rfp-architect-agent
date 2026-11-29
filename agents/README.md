Agent pack

Front-door agent
- rfp-architect.md

Specialist agents
- requirements-analyst.md
- assumptions-guardian.md
- slide-strategist.md
- diagram-architect.md
- response-red-team.md
- coverage-mapper.md
- workflow-conductor.md
- red-flag-auditor.md

Recommended usage

- Use rfp-architect.md as the main visible persona in VS Code.
- Use the specialist agents when you want focused review or when your editor supports switching personas.
- Even when only one visible agent is used, its job is to follow the specialist sequence rather than acting as one loose generalist.
- Recommended review order:
  1. workflow-conductor (entry gate)
  2. requirements-analyst
  3. assumptions-guardian
  4. slide-strategist
  5. diagram-architect
  6. coverage-mapper
  7. response-red-team
  8. red-flag-auditor
  9. workflow-conductor (final readiness gate)

Shared reporting template for specialist agents

Every specialist review should report in this shape:
- Subject: requirement id, slide number, file, or artifact area
- Severity: blocker | warning | improvement
- Evidence: source artifact path or extracted output reference
- Finding: what is wrong, weak, missing, or risky
- Recommended action: what should change
- Open question: only when clarification is still needed
