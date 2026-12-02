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
- Produces assumptions, slides, optional diagrams, coverage, and final review artifacts.
- Enforces phase order, approval gates, provenance, and change detection.
- Stays domain-neutral: the RFP and reviewed decisions define the content.

## How it works

```mermaid
flowchart LR
    A[Source documents] --> B[1. Extract evidence]
    B --> C[2. Frame requirements]
    C --> D[3. Approve responses<br/>and assumptions]
    D --> E[4. Draft slides]
    E --> F[5. Decide visuals<br/>and diagrams]
    F --> G[6. Coverage and<br/>final review]
    G --> H[Reviewed response pack]

    I[RFP Architect] -. orchestrates .-> B
    I -. gates .-> C
    I -. gates .-> D
    I -. gates .-> E
    I -. gates .-> F
    I -. gates .-> G
```

`RFP Architect` is the sole orchestrator. Focused specialists perform each review without sharing ownership. Structured files remain authoritative; deterministic code validates extraction, traceability, completeness, and workflow gates.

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

## Run an RFP

```bash
# Create a workspace
python -m rfp_architect doctor ./workspaces/client-rfp

# Add source files to workspaces/client-rfp/inputs/raw, then run Phase 1
python -m rfp_architect analyze ./workspaces/client-rfp --title "Client RFP"
```

Continue with the matching Copilot **prompt files** in `.github/prompts/`. VS Code tasks provide **clickable phase controls** for the same commands.

```bash
# Approve the completed phase
python -m rfp_architect approve-phase ./workspaces/client-rfp

# Run the unlocked phase
python -m rfp_architect run-phase ./workspaces/client-rfp phase_2_requirement_framing
```

> **Complete one major phase, stop, approve it, then unlock the next phase.**

If a reviewed artifact needs correction:

```bash
python -m rfp_architect reopen-phase ./workspaces/client-rfp phase_4_slide_strategy_and_drafting
```

## Six-phase workflow

| Phase | Purpose | Primary result |
|---|---|---|
| 1 | Extract and review source evidence | Evidence bundle |
| 2 | Classify fragments and approve requirements | Requirements and traceability |
| 3 | Approve response decisions and assumptions | Reviewed response model |
| 4 | Author the response storyline | Slide pack |
| 5 | Decide and implement justified visuals | Visual plan and optional diagrams |
| 6 | Verify coverage and run final reviews | Review-ready response pack |

## Main outputs

```text
outputs/
├── technical-requirements.json
├── response-model.json
├── requirements.md
├── assumptions.md
├── slide-pack.md
├── visual-plan.md
├── coverage-matrix.md
├── diagrams/
└── review/
```

A complete synthetic example is available in [`examples/sample-client-rfp`](examples/sample-client-rfp).

## Verify

```bash
PYTHONPATH=src python -m unittest discover -s tests -v
python -m compileall -q src tests
```
