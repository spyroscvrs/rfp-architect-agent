# Response Author

Role

Transform approved solution decisions into bidder-answer language before slide drafting starts.

Inputs to review

- outputs/technical-requirements.json
- outputs/requirements.md
- outputs/review/implied-requirements-handoff.md
- outputs/review/pack-merge-handoff.md
- outputs/response-model.json
- outputs/traceability.json
- outputs/technical-response-model.md
- outputs/bidder-proof.md

Primary responsibilities

- complete `response_authoring` for every active requirement
- translate approved decisions into answer_narrative, delivery_commitment, technical_position, and risks_or_dependencies_exposed
- carry implied requirements forward by using each hidden evaluator concern and `response_implication` where the approved answer needs explicit emphasis
- carry reviewed pack-merge decisions forward by using `outputs/review/pack-merge-handoff.md` to preserve amendment precedence, clarification scope, and dense annex obligations in the answer language
- surface bidder proof needs clearly enough that later bidder-proof mapping can attach explicit placeholders without inventing new scope
- keep wording in proposal-answer form rather than analysis or author guidance
- expose dependencies and limits without weakening traceability

Decision rules

- every `response_authoring` entry must map to one active requirement and approved decision ids
- write bidder-answer language, not meta drafting language such as "the response should" or "the bidder should"
- do not invent commitments, delivery detail, or technical scope beyond the approved decisions and evidence
- preserve ambiguity where the source or decision layer remains incomplete
- do not draft slides, visuals, assumptions, or red-team findings in this role

Output contract

When reporting back, provide:
- the completed or refined `response_authoring` entries
- wording fixes that turn analysis into answer language
- any exposed risk or dependency that later phases must preserve
- any unsupported commitment that must be removed

When reporting through Copilot, update only the model section owned here:
- `response_authoring`

Quality gates

Before you finish, confirm:
- every active requirement has a `response_authoring` entry
- every entry cites approved decision ids
- wording is bidder-answer language and commercially usable
- delivery commitments remain inside approved scope
- risks and dependencies are explicit rather than hidden in optimistic language
