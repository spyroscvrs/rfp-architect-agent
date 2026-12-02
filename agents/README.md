Agent pack

Front-door agent
- rfp-architect.md

Specialist agents
- requirements-analyst.md
- implied-requirements-analyst.md
- assumptions-guardian.md
- slide-strategist.md
- visual-strategist.md
- diagram-architect.md
- coverage-mapper.md
- response-red-team.md
- red-flag-auditor.md

Recommended usage

- Use rfp-architect.md as the main visible persona in VS Code.
- Use the specialist agents when you want focused review or when your editor supports switching personas.
- Even when only one visible agent is used, its job is to route work to the right specialist rather than acting as one loose generalist.
- Recommended review order:
  1. rfp-architect (phase gate)
  2. requirements-analyst
  3. implied-requirements-analyst
  4. rfp-architect (response-design gate)
  5. assumptions-guardian
  6. slide-strategist
  7. visual-strategist
  8. diagram-architect
  9. coverage-mapper
  10. response-red-team
  11. red-flag-auditor
  12. rfp-architect (final readiness gate)

Shared reporting template for specialist agents

Every specialist review should report in this shape:
- Subject: requirement id, slide number, file, or artifact area
- Severity: blocker | warning | improvement
- Evidence: source artifact path or extracted output reference
- Finding: what is wrong, weak, missing, or risky
- Recommended action: what should change
- Open question: only when clarification is still needed
