Assumptions

Status: Copilot drafting required.

Use GitHub Copilot in VS Code to draft a protective assumptions list after reviewing:
- working/extracted/documents.json
- working/extracted/*.md
- outputs/requirements.md

Keep each item in this format:
- Assumption: ...
  Reasoning: ...

What good looks like:
- protective assumptions only
- no invented client facts
- explicit reasoning tied to missing information, dependencies, security, migration, or delivery uncertainty

Priority assumption areas to cover:
- hosting constraints, NFR targets, resilience expectations, and scale assumptions
- integration dependencies, interface ownership, and API readiness
- access model, identity assumptions, audit expectations, and control scope
- roadmap assumptions, stakeholder availability, and decision turnaround
