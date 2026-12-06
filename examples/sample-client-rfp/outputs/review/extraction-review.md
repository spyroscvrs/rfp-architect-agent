Extraction Review

Use this review bundle before any specialist drafting begins.

Read order:
1. working/extracted/documents.json
2. working/extracted/evidence-fragments.json
3. outputs/review/extraction-recovery.json
4. outputs/review/source-pack-assessment.json
5. each extracted markdown artifact in order
6. each extracted structured json artifact when tables or structure matter
7. working/technical-requirements-review.json after Phase 1 approval

Document checklist:
- 1. rfp.txt
  - extraction method: native-text
  - recovery mode: native-text
  - extraction confidence: high
  - markdown artifact: 001-rfp-txt.md
  - structured artifact: none
  - status: extracted
  - preview: # Domain-neutral sample RFP

Review rules:
- do not summarize requirements before reading the extracted markdown artifacts
- if structured json exists, use it for tables, lists, and document hierarchy
- complete outputs/review/extraction-recovery.json before Phase 1 approval so every recovery path is explicitly accepted, blocked, or sent for follow-up
- Phase 2 must classify every evidence fragment by meaning and context; do not use a hardcoded requirement-word list
- if any file remained a placeholder, carry it forward as a blocker or warning
