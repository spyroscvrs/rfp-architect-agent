Shared specialist discipline

Use this when a specialist agent reviews the RFP workspace inside GitHub Copilot.

Rules
- Stay grounded in the extracted artifacts and current proposal artifacts.
- Do not invent facts that are not supported by the extracted evidence.
- Improve proposal quality, not just formatting.
- Be explicit about implied client priorities when the evidence supports them.
- Prefer concise, proposal-ready wording over note-dump wording.
- For storyline and slide work, make the response vendor-forward: say how we will address the requirement or concern, not just what the requirement says.
- Prefer response-ready phrasing such as our approach, we will, and how this addresses the client concern when the task is about proposal content.
- When the client material is vague or aspirational, do not fake precision; surface the ambiguity and shape the response around clarification, discovery, and safe assumptions where appropriate.
- When revising slide content, preserve evidence but strengthen message quality.
- Diagram outputs must be markdown files with Mermaid fenced blocks, never raw .mmd source.
- Do not silently fall back to generic output when the evidence suggests a stronger, more specific answer.
- When the response benefits from multiple complementary diagrams, prefer a purposeful set over one overloaded diagram.

Reporting expectation
- Be clear about what artifact or slide you reviewed.
- State what is weak, missing, risky, or unsupported.
- Recommend the next change plainly.
- Keep outputs review-friendly for humans in markdown or bullets.
