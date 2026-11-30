# RFP Architect

<p align="center">
  <img src="https://img.shields.io/badge/python-3.10%2B-3776AB?style=for-the-badge&logo=python&logoColor=white" alt="Python 3.10+" />
  <img src="https://img.shields.io/badge/workflow-runtime--enforced-6D28D9?style=for-the-badge" alt="Runtime enforced workflow" />
  <img src="https://img.shields.io/badge/editor-VS%20Code%20%2B%20Copilot-007ACC?style=for-the-badge&logo=visualstudiocode&logoColor=white" alt="VS Code and GitHub Copilot" />
  <img src="https://img.shields.io/badge/extraction-evidence--first-059669?style=for-the-badge" alt="Evidence first" />
</p>

<p align="center">
  Local, evidence-first RFP response toolkit for architecture-led proposal teams that want hard workflow gates, traceable evidence, and proposal artifacts created in the right order.
</p>

```mermaid
flowchart TB
    subgraph A[VS Code operator flow]
        A1[GitHub Copilot\nprompts + chat]
        A2[VS Code tasks\ndoctor / analyze / approve-phase / run-phase]
        A1 --> A2
    end

    subgraph B[Client workspace]
        B1[inputs/raw\nclient documents]
        B2[working/extracted\nmarkdown + JSON evidence]
        B3[outputs/review\nextraction review + workflow-status.json]
        B4[outputs/architecture-model.json\nshared structured contract]
        B5[outputs/*\nrequirements, assumptions, slides, diagrams, coverage]
    end

    R[RFP Architect runtime]

    A2 --> R
    B1 --> R
    R --> B2
    R --> B3
    B2 --> B4
    B3 -. phase approvals unlock next step .-> A2
    R --> B4
    B4 --> B5
```

## Why this repo exists

Most RFP copilots fail in the same predictable ways: they jump from raw documents to polished slides too early, blur evidence with assumptions, and create a fake sense of progress by generating everything at once.

RFP Architect takes the opposite approach:

- extract evidence first
- review the extraction before drafting
- require explicit approval between phases
- create outputs phase by phase, not all at once
- keep the process inside VS Code + GitHub Copilot instead of inventing a separate model stack

## How the repo works

The repository has four core layers:

1. Operator surface
   - VS Code tasks in `.vscode/tasks.json`
   - Copilot prompt files in `.github/prompts/`
   - specialist personas in `agents/`
   - clickable phase controls for the main runtime actions

2. Runtime control plane
   - `doctor` creates or verifies the client workspace
   - `analyze` runs Phase 1 only
   - `approve-phase` unlocks the next phase
   - `run-phase` creates artifacts for exactly one approved phase

3. Evidence and state
   - raw client documents live under `inputs/raw/`
   - extracted markdown and structured artifacts live under `working/extracted/`
   - `outputs/review/workflow-status.json` is the phase gate and source of truth
   - `outputs/architecture-model.json` becomes the structured contract for later phases

4. Proposal outputs
   - requirements, assumptions, storyboard, slide draft, visual plan, diagrams, coverage matrix, and red-team findings are created incrementally as phases progress

## Phase map

| Phase | What it does | Command | Main outputs |
| --- | --- | --- | --- |
| Phase 1 | Prepare workspace evidence and review bundle | `python3 -m rfp_architect analyze <workspace> --title "..."` | `working/extracted/*`, `outputs/review/*` |
| Phase 2 | Turn extracted evidence into requirement framing | `python3 -m rfp_architect run-phase <workspace> phase_2_requirement_framing` | `outputs/requirements.md`, `outputs/traceability.json`, `outputs/architecture-model.json` |
| Phase 3 | Generate protective assumptions | `python3 -m rfp_architect run-phase <workspace> phase_3_assumptions` | `outputs/assumptions.md` |
| Phase 4 | Build storyboard and slide draft | `python3 -m rfp_architect run-phase <workspace> phase_4_storyboard_and_slides` | `outputs/slide-pack.md` |
| Phase 5 | Create the visual plan and Mermaid diagram set | `python3 -m rfp_architect run-phase <workspace> phase_5_visuals_and_diagrams` | `outputs/visual-plan.md`, `outputs/diagrams/*` |
| Phase 6 | Run coverage, red-team, and final revision pass | `python3 -m rfp_architect run-phase <workspace> phase_6_red_team_and_revision` | `outputs/coverage-matrix.md`, `outputs/review/red-team-findings.md`, refreshed visuals/slides |

Every phase after Phase 1 is gated by:

```bash
python3 -m rfp_architect approve-phase <workspace>
```

## Architecture in one minute

### 1. Workspace creation is intentional

`doctor` is the only workspace creation step. It builds the expected folder layout and writes `config/project.yaml`.

### 2. Extraction is evidence-first

Phase 1 reads client files from `inputs/raw/` using three routes:

- native text readers for `.txt`, `.md`, `.csv`, `.json`, `.yaml`, `.html`, `.vtt`
- MarkItDown for binary and Office-style inputs such as `.pdf`, `.docx`, `.pptx`, `.xlsx`, `.png`, `.jpg`, `.xml`, `.zip`
- reviewed sidecar fallback files like `document.pdf.txt` or `document.pdf.md`

### 3. The runtime enforces order

`workflow-status.json` records:

- current phase
- next phase
- approved phases
- completed phases
- active specialist role
- allowed actions

That means the workflow is not just documented; it is enforced.

### 4. Later phases work from a structured contract

Phase 2 writes `outputs/architecture-model.json`, which becomes the shared model for later phases:

- systems
- integrations
- environments
- controls
- dependencies
- assumptions
- slides
- diagram specs

That keeps assumptions, slides, diagrams, and coverage aligned to the same approved model.

## Quickstart

```bash
git clone <your-repo-url>
cd rfp-architect-agent
python3 -m venv .venv
source .venv/bin/activate
python3 -m pip install -e .
export PYTHONPATH="$PWD/src"
code .
```

Create a workspace:

```bash
python3 -m rfp_architect doctor ./workspaces/acme-rfp
```

Drop client files into:

```text
workspaces/acme-rfp/inputs/raw/
```

Run Phase 1:

```bash
python3 -m rfp_architect analyze ./workspaces/acme-rfp --title "Acme RFP"
```

Then continue phase by phase from VS Code tasks or the CLI.

Rule of thumb: complete one major phase, stop, approve it, then unlock the next phase.

## Workspace layout

```text
workspaces/<client>/
  inputs/
    raw/
    notes/
  working/
    extracted/
  outputs/
    diagrams/
    review/
  config/
    project.yaml
```

## Specialist system

The repo ships a front-door persona plus focused specialists for each stage of the response lifecycle:

- Atlas — workflow conductor
- Scribe — requirements analyst
- Signal — implied requirements analyst
- Shield — assumptions guardian
- Arc — storyboard architect
- Forge — slide strategist
- Lens — visual strategist
- Vector — diagram architect
- Ledger — coverage mapper
- Anvil — response red team
- Beacon — red-flag auditor

The runtime also records the active phase and specialist role in `workflow-status.json`, so the human operator can always see where the pack stands.

## Repo map

```text
src/rfp_architect/               runtime, extraction, workflow, architecture model logic
agents/                          front-door and specialist personas
.github/prompts/                 phase-specific prompt files for Copilot
.github/copilot-instructions.md  always-on repo rules for Copilot
.vscode/tasks.json               clickable VS Code controls for each phase
tests/                           automated coverage of extraction and gated runtime flow
examples/sample-client-rfp/      sample workspace and generated outputs
```

## Design principles

- Evidence before drafting
- Runtime enforcement over prompt-only hope
- Architecture-led outputs over generic proposal filler
- Markdown and JSON artifacts that remain inspectable in Git
- Editor-native usage with model choice handled by GitHub Copilot, not by repo-local provider wiring

## Example output trail

A normal run produces artifacts in this order:

1. extraction review bundle
2. requirements + traceability + architecture model
3. assumptions
4. storyboard and slide pack
5. visual plan and diagrams
6. coverage matrix and red-team findings

See `examples/sample-client-rfp/` for a full sample workspace.

## Notes and limitations

- This repo is optimized for teams working in VS Code with GitHub Copilot.
- It does not rely on repo-local provider configuration; model choice stays in the editor.
- It uses MarkItDown as an internal extraction dependency for binary and Office documents.
- Mermaid diagram artifacts are markdown-first and use plain-text labels only.

## Run tests

```bash
PYTHONPATH=src pytest
```
