# GitHub Copilot instructions for RFP Architect

This repository uses a strict phased workflow.

Always-on rules

- Treat `doctor <workspace>` as the only workspace-creation step.
- Treat `analyze <workspace>` as a Phase 1 preparation step only.
- Treat `approve-phase <workspace>` and `run-phase <workspace> <phase>` as the runtime control plane.
- Do not create later-phase artifacts during `analyze`.
- After the repo is installed, stay inside the Copilot UI for the working flow.
- Do not split the same repeated instructions across manual terminal steps and separate chat-only steps.
- If you need to run a command, run it from the Copilot-controlled terminal flow and report the result in chat.
- Prefer the clickable tasks in `.vscode/tasks.json` when the user wants a VS Code UI control instead of typing commands.

Phase discipline

- Complete one major phase per interaction.
- Stop after the current phase.
- Wait for explicit user approval before moving into the next phase.
- Do not run the full end-to-end sequence from one vague prompt.
- Do not run a locked phase; use the runtime state in `outputs/review/workflow-status.json`.

Agent activation banner

- Whenever a specialist is active, the first line of the response must announce it.
- Use this exact format:
  `Agent activation banner: <Persona> / <Role> | <Phase>`
- Keep the announcement short and visible.

Core personas

- Atlas / RFP Architect
- Scribe / Requirements Analyst
- Signal / Implied Requirements Analyst
- Shield / Assumptions Guardian
- Forge / Slide Strategist
- Lens / Visual Strategist
- Vector / Diagram Architect
- Ledger / Coverage Mapper
- Anvil / Response Red Team
- Beacon / Red-Flag Auditor

Editing rule

- Prefer reliable edits over clever partial edits.
- If a patch-style edit fails twice, read the full target file and rewrite the whole target file cleanly.
- Do not leave half-applied edits in place.

Extraction review rule

- Read `working/extracted/documents.json` first.
- Read `working/extracted/evidence-fragments.json` before requirement classification.
- Then read the extracted markdown artifacts in order.
- Then read extracted JSON artifacts when tables, lists, or hierarchy matter.
- Do not summarize requirements before reading the extracted evidence.
- Classify source fragments by meaning and context in `working/technical-requirements-review.json`; never use a hardcoded requirement-word list as the decision rule.
- Every source fragment needs a disposition before Phase 2 can complete.
- Keep questions and client answers distinct, and record each client answer in `qa_resolutions`.

Diagram rule

- Scale the diagram set to the RFP size and technical density.
- Use more than one diagram family when justified.
- Keep all diagram artifacts in markdown with Mermaid fenced blocks.
- Use approved plain text only inside diagram labels: no `<br>`, no inline HTML, no decorative markup.
