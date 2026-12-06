# RFP Architect

<p align="center">
  <img src="https://img.shields.io/badge/Python-3.10%2B-3776AB?style=flat-square&logo=python&logoColor=white" alt="Python 3.10+">
  <img src="https://img.shields.io/badge/Workflow-6%20Phases-6D28D9?style=flat-square" alt="Six-phase workflow">
  <img src="https://img.shields.io/badge/Editor-VS%20Code-007ACC?style=flat-square&logo=visualstudiocode&logoColor=white" alt="VS Code">
  <img src="https://img.shields.io/badge/Platforms-macOS%20%7C%20Linux%20%7C%20Windows-059669?style=flat-square" alt="Cross-platform">
</p>

<p align="center">
  <strong>A local, evidence-first RFP response toolkit.</strong><br>
  Turn source documents into a traceable, reviewed proposal using VS Code and GitHub Copilot.
</p>

## What it does

- Extracts and reviews evidence from RFP documents.
- Requires an approved response decision for every active requirement.
- Keeps implied requirements structured and agent-authored, with explicit signal fragments, evaluator concern, and downstream response implication.
- Requires Phase 2 reviewers to acknowledge the Phase 1 source-pack assessment and record merge notes before requirement framing can be approved.
- Requires a completed Phase 1 extraction recovery assessment that distinguishes clean native extraction from reviewed recovery paths such as MarkItDown conversion or sidecar text.
- Treats OCR sidecars such as `<file>.ocr.txt` or `<file>.ocr.md` as explicit low-confidence recovery paths that require reviewer acknowledgement.
- Supports an optional built-in OCR profile based on RapidOCR plus PyMuPDF for scanned PDFs and images when sidecars are not preferred.
- Produces reviewed response authoring, a pre-slide technical response model, assumptions, bidder-proof insertion mapping, slides, optional diagrams, coverage, and final review artifacts.
- Writes `outputs/final-submission-pack.md` as the canonical markdown deliverable once Phase 6 is approved.
- Requires a completed Phase 1 source-pack assessment that distinguishes primary packs, addenda, clarifications, and dense annex material before requirement framing can be approved.
- Enforces phase order, approval gates, provenance, and change detection.
- Stays domain-neutral: the RFP and reviewed decisions define the content.

## How it works

```mermaid
flowchart LR
    A[Source documents] --> B[1. Extract evidence]
    B --> C[2. Frame requirements]
    C --> D[3. Approve responses,<br/>response authoring,<br/>technical model, and assumptions]
    D --> E[4. Draft slides]
    E --> F[5. Decide visuals<br/>and diagrams]
    F --> G[6. Coverage and<br/>final review]
    G --> H[Reviewed response pack]

    I[Solution Architect] -. orchestrates .-> B
    I -. gates .-> C
    I -. gates .-> D
    I -. gates .-> E
    I -. gates .-> F
    I -. gates .-> G
```

`Solution Architect` is the sole orchestrator. Focused specialists perform each review without sharing ownership. The semantic authoring layer is agentic first: the Solution Architect owns reviewed solution decisions and the technical response model, Response Author owns bidder-answer language, and deterministic code stays limited to scaffolds, validation, provenance, and workflow gates. When the evidence supports it, that technical response model must address applications, servers/runtimes, databases/storage, integrations, protocols, hosting/network boundaries, and controls/tradeoffs explicitly rather than staying generic.

## Quick start

### macOS / Linux

```bash
git clone https://github.com/spyroscvrs/rfp-architect-agent.git
cd rfp-architect-agent
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -e .
code .
```

### Windows PowerShell

```powershell
git clone https://github.com/spyroscvrs/rfp-architect-agent.git
cd rfp-architect-agent
py -3 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -e .
code .
```

Optional OCR support for scanned PDFs and images:

```bash
python -m pip install -e .[ocr]
```

## Run an RFP

The runtime is strict by design:

- `doctor` creates or verifies the workspace
- `analyze` prepares Phase 1 artifacts only
- `approve-phase` unlocks the next phase
- `run-phase` regenerates the scaffold for the unlocked phase
- the real authoring work happens in VS Code Copilot between `run-phase` and `approve-phase`

### First run

```bash
# 1) Create or verify a workspace
python -m rfp_architect doctor ./workspaces/client-rfp

# 2) Add source files to workspaces/client-rfp/inputs/raw

# 3) Prepare Phase 1 review artifacts
python -m rfp_architect analyze ./workspaces/client-rfp --title "Client RFP"
```

Then continue inside VS Code with the matching Copilot prompt files in `.github/prompts/`. VS Code tasks provide clickable phase controls for the same commands.

### Operator flow

```bash
# 4) After finishing the current phase in Copilot, approve it
python -m rfp_architect approve-phase ./workspaces/client-rfp

# 5) Run the unlocked next phase
python -m rfp_architect run-phase ./workspaces/client-rfp phase_2_requirement_framing
```

> **Complete one major phase, stop, approve it, then unlock the next phase.**

If a reviewed artifact needs correction:

```bash
python -m rfp_architect reopen-phase ./workspaces/client-rfp phase_4_slide_strategy_and_drafting
```

### Which prompt to use in Copilot

| Phase | Prompt file |
|---|---|
| 1 | `.github/prompts/phase-01-extraction-review.prompt.md` |
| 2 | `.github/prompts/phase-02-requirement-framing.prompt.md` |
| 3 | `.github/prompts/phase-03-assumptions.prompt.md` |
| 4 | `.github/prompts/phase-04-slide-strategy-and-drafting.prompt.md` |
| 5 | `.github/prompts/phase-05-visuals-and-diagrams.prompt.md` |
| 6 | `.github/prompts/phase-06-red-team-and-revision.prompt.md` |

### What to review before approval

- Phase 1: `working/extracted/documents.json`, `working/extracted/evidence-fragments.json`, `outputs/review/extraction-review.md`, `outputs/review/extraction-recovery.json`, `outputs/review/source-pack-assessment.json`
- Phase 2: `working/technical-requirements-review.json`, `outputs/requirements.md`, `outputs/traceability.json`, `outputs/review/implied-requirements-handoff.md`, `outputs/review/pack-merge-handoff.md`
- Phase 3: `outputs/response-authoring.md`, `outputs/technical-response-model.md`, `outputs/review/approved-response-handoff.md`, `outputs/assumptions.md`
- Phase 4: `outputs/slide-pack.md`, `outputs/bidder-proof.md`
- Phase 5: `outputs/visual-plan.md`, `outputs/diagrams/`
- Phase 6: `outputs/coverage-matrix.md`, `outputs/review/red-team-findings.md`, `outputs/review/workflow-status.json`, `outputs/final-submission-pack.md`

## Six-phase workflow

| Phase | Purpose | Primary result |
|---|---|---|
| 1 | Extract and review source evidence | Evidence bundle |
| 2 | Classify fragments and approve requirements | Requirements and traceability |
| 3 | Approve response decisions, response authoring, technical response model, and assumptions | Reviewed response model |
| 4 | Author the response storyline and bidder-proof mapping | Slide pack and bidder-proof map |
| 5 | Decide and implement justified visuals | Visual plan and optional diagrams |
| 6 | Verify coverage and run final reviews | Review-ready response pack |

## Main outputs

```text
outputs/
├── technical-requirements.json
├── response-model.json
├── response-authoring.md
├── technical-response-model.md
├── requirements.md
├── assumptions.md
├── bidder-proof.md
├── slide-pack.md
├── visual-plan.md
├── coverage-matrix.md
├── final-submission-pack.md
├── diagrams/
└── review/
    ├── extraction-review.md
    ├── extraction-recovery.json
    ├── source-pack-assessment.json
    ├── red-flags.md
    ├── red-team-findings.md
    ├── specialist-pass-sequence.md
    └── workflow-status.json
```

A complete synthetic example is available in [`examples/sample-client-rfp`](examples/sample-client-rfp).

## Verify

```bash
PYTHONPATH=src python -m unittest discover -s tests -v
python -m compileall -q src tests
```
