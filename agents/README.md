Agent pack

Front-door agent
- rfp-architect.md  (Solution Architect front-door persona)

Specialist agents
- requirements-analyst.md
- implied-requirements-analyst.md
- response-author.md
- assumptions-guardian.md
- slide-strategist.md
- bidder-proof-mapper.md
- visual-strategist.md
- diagram-architect.md
- coverage-mapper.md
- response-red-team.md
- red-flag-auditor.md

Recommended usage

- Use rfp-architect.md as the main visible persona in VS Code.
- That front-door persona is the Solution Architect for this toolkit.
- Use the specialist agents when you want focused review or when your editor supports switching personas.
- Even when only one visible agent is used, its job is to route work to the right specialist rather than acting as one loose generalist.
- Recommended review order:
  1. solution architect (phase gate)
  2. requirements-analyst
  3. implied-requirements-analyst
  4. solution architect (solution-design pass)
  5. response-author
  6. assumptions-guardian
  7. slide-strategist
  8. bidder-proof-mapper
  9. visual-strategist
  10. diagram-architect
  11. coverage-mapper
  12. response-red-team
  13. red-flag-auditor
  14. solution architect (final readiness gate)

Shared reporting template for specialist agents

Every specialist review should report in this shape:
- Subject: requirement id, slide number, file, or artifact area
- Severity: blocker | warning | improvement
- Evidence: source artifact path or extracted output reference
- Finding: what is wrong, weak, missing, or risky
- Recommended action: what should change
- Open question: only when clarification is still needed
