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
- technical and delivery assumptions first; avoid commercial filler unless the user explicitly asks for it

Target assumption count: 11

Minimum technical assumption buckets to cover:
- Environment and infrastructure readiness
- Integration and interface readiness
- Security and identity prerequisites
- Migration and cutover readiness
- Data quality and information readiness
- Testing and quality engineering
- Non-functional and operational targets
- Delivery governance, SMEs, and decision turnaround

Priority assumption areas to cover:
- hosting constraints, NFR targets, resilience expectations, and scale assumptions
- integration dependencies, interface ownership, and API readiness
- access model, identity assumptions, audit expectations, and control scope
- roadmap assumptions, stakeholder availability, and decision turnaround
