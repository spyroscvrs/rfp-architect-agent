# RFP Architect

[![Python](https://img.shields.io/badge/python-3.10%2B-blue)](#getting-started)
[![VS Code](https://img.shields.io/badge/runtime-VS%20Code%20%2B%20GitHub%20Copilot-007acc)](#vscode-experience)
[![Workflow](https://img.shields.io/badge/workflow-phase--locked-6f42c1)](#phase-runtime)
[![Extraction](https://img.shields.io/badge/extraction-MarkItDown%20first-2ea44f)](#document-extraction)

Local, evidence-first RFP response toolkit for teams that work in VS Code with GitHub Copilot.

RFP Architect is built for the setup most teams actually have:
- one shared repo
- client files on disk
- GitHub Copilot already available in VS Code
- model choice handled by the editor and the organization
- no per-user provider setup inside the repo

Instead of pretending one vague prompt can safely produce a full proposal pack, this repo enforces a locked multi-phase workflow:
- extract evidence first
- review the evidence
- approve the current phase
- unlock the next phase
- create only the artifacts that belong to that phase

## Why this repo exists

Most RFP assistants fail in the same ways:
- they jump from raw files to polished output too quickly
- they create garbage placeholder artifacts too early
- they blur requirements, assumptions, slides, visuals, and QA into one pass
- they depend too much on the model "doing the right thing"
- they make users bounce between terminal steps and vague chat-only instructions

RFP Architect fixes that with a local toolkit plus a runtime-enforced phase model.

## What it does

RFP Architect gives the team a repeatable workflow for technical RFP responses:
- creates and verifies a client workspace
- extracts local source documents into markdown and metadata artifacts
- builds a review bundle for evidence-first analysis
- enforces phase approvals before later artifacts can be created
- creates later artifacts through runtime commands, not just hopeful prompting
- keeps diagrams markdown-first with Mermaid fenced blocks
- pushes technical, architecture-led proposal output instead of generic commercial filler
- steers slide drafting toward consulting-firm response wording that explains how the requirement is addressed
- prefers short prose where explanation is stronger, using bullets only where they improve scan value

## What makes it different

### 1. VS Code-native operating model

This repo is designed for GitHub Copilot in VS Code, not for a repo-local model bridge.

That means:
- no provider selection inside the repo
- no bridge command setup
- no per-user API wiring
- Copilot stays the conversational layer
- the repo stays the extraction, persistence, and phase-control layer

### 2. Runtime-enforced phase locking

The workflow is not just described in markdown. It is enforced by the local runtime.

Later phases are locked until the current phase is approved.

State is persisted in:
- `outputs/review/workflow-status.json`

This file tracks:
- current phase
- phase state
- approved phases
- completed phases
- next phase
- allowed actions
- next steps

### 3. Artifact timing is controlled

`analyze` prepares only Phase 1 review artifacts.
It does not create later drafting outputs.

Later files are created only when their runtime phase is executed.
That prevents fake progress and keeps the workspace honest.

### 4. Evidence first, then drafting

The system reads and persists extracted evidence before it allows proposal shaping.

The review order is explicit:
- `working/extracted/documents.json`
- extracted markdown artifacts
- extracted structured JSON when needed
- review bundle under `outputs/review/`

### 5. Diagrams stay technical and portable

Visuals are markdown-first and Mermaid-based.
The runtime and instructions enforce:
- architecture-led diagrams
- multiple diagram families when justified
- plain text labels only
- no `<br>`
- no inline HTML

### 6. Slide wording is response-ready

Phase 4 guidance is opinionated about proposal language.
The slide-pack scaffold, specialist instructions, and prompt files now push for:
- consulting-firm response wording instead of default first-person phrasing such as `we`, `our`, or `we'll`
- wording that explains how the requirement or concern is addressed
- short prose or speaker-ready text when explanation is stronger than bullets
- bullets only where they improve scan value

## High-level architecture

```text
             +-----------------------------+
             |  VS Code + GitHub Copilot   |
             |  prompt files + agent chat  |
             +--------------+--------------+
                            |
                            v
             +-----------------------------+
             |   RFP Architect runtime     |
             | doctor / analyze / approve  |
             | run-phase / workflow lock   |
             +--------------+--------------+
                            |
          +-----------------+-----------------+
          |                                   |
          v                                   v
+----------------------+        +-----------------------------+
|  working/extracted/  |        |        outputs/             |
|  markdown + metadata |        | review, slides, diagrams,   |
|  source of truth     |        | assumptions, coverage       |
+----------------------+        +-----------------------------+
```

## Phase runtime

| Phase | Purpose | Runtime command | Main outputs |
|---|---|---|---|
| Phase 1 | workspace prep and extraction review | `analyze <workspace>` | `outputs/review/*` |
| Phase 2 | requirements and implied requirements | `run-phase <workspace> phase_2_requirement_framing` | `outputs/requirements.md`, `outputs/traceability.json` |
| Phase 3 | protective assumptions | `run-phase <workspace> phase_3_assumptions` | `outputs/assumptions.md` |
| Phase 4 | storyboard and slide pack with consulting-firm response wording guidance | `run-phase <workspace> phase_4_storyboard_and_slides` | `outputs/slide-pack.md` |
| Phase 5 | visuals and diagrams | `run-phase <workspace> phase_5_visuals_and_diagrams` | `outputs/visual-plan.md`, `outputs/diagrams/*.md` |
| Phase 6 | coverage, red-team, and final audit | `run-phase <workspace> phase_6_red_team_and_revision` | `outputs/coverage-matrix.md` |

Before any later phase can run, the current phase must be approved:
- `approve-phase <workspace>`

## Specialist personas

The repo uses named specialist roles so the operator can see who is active:
- Atlas — Workflow Conductor
- Scribe — Requirements Analyst
- Signal — Implied Requirements Analyst
- Shield — Assumptions Guardian
- Arc — Storyboard Architect
- Forge — Slide Strategist
- Lens — Visual Strategist
- Vector — Diagram Architect
- Ledger — Coverage Mapper
- Anvil — Response Red Team
- Beacon — Red-Flag Auditor

Prompt files and instructions require an agent activation banner at the top of each major response.

## VS Code experience

The repo ships two VS Code control layers.

### Prompt picker

Phase prompt files live under:
- `.github/prompts/`

These help Copilot adopt the right specialist and the right phase behavior.

### Clickable phase controls

VS Code tasks live under:
- `.vscode/tasks.json`

Use `Tasks: Run Task` and choose:
- `RFP Architect: Doctor / Create Workspace`
- `RFP Architect: Analyze / Phase 1`
- `RFP Architect: Approve Current Phase`
- `RFP Architect: Run Phase 2`
- `RFP Architect: Run Phase 3`
- `RFP Architect: Run Phase 4`
- `RFP Architect: Run Phase 5`
- `RFP Architect: Run Phase 6`

This is the repo-side answer to the “buttons in UI” requirement.
It is a permanent VS Code control surface, even though repository files alone still cannot create custom Copilot chat-bubble buttons.

## Getting started

### 1. Install once

macOS / Linux:

```bash
git clone <your-repo-url>
cd rfp-architect-agent
python3 -m venv .venv
source .venv/bin/activate
python3 -m pip install -e .
export PYTHONPATH="$PWD/src"
code .
```

Windows PowerShell:

```powershell
git clone <your-repo-url>
cd rfp-architect-agent
py -3 -m venv .venv
.\.venv\Scripts\Activate.ps1
py -3 -m pip install -e .
$env:PYTHONPATH="$PWD\src"
code .
```

### 2. Create the workspace

```bash
python3 -m rfp_architect doctor ./workspaces/acme-rfp
```

`doctor <workspace>` is the only workspace-creation step.
`analyze` does not create the workspace.
`init-workspace` is deprecated.

### 3. Drop client files here

```text
workspaces/acme-rfp/inputs/raw/
```

Optional operator notes go here:

```text
workspaces/acme-rfp/inputs/notes/
```

### 4. Run Phase 1

```bash
python3 -m rfp_architect analyze ./workspaces/acme-rfp --title "Acme RFP"
```

### 5. Continue from VS Code

After installation, stay inside the Copilot UI and VS Code task flow.
Do not run the whole end-to-end specialist sequence from one vague prompt.
Complete one major phase, stop, approve it, then unlock the next phase.

## Core commands

| Command | Purpose |
|---|---|
| `python3 -m rfp_architect doctor <workspace>` | checks readiness and creates/verifies the workspace |
| `python3 -m rfp_architect analyze <workspace> --title "..."` | runs Phase 1 only |
| `python3 -m rfp_architect approve-phase <workspace>` | records approval and unlocks the next phase |
| `python3 -m rfp_architect run-phase <workspace> <phase>` | runs one unlocked later phase |

## Document extraction

MarkItDown is an internal dependency of this repo.
Teammates install this repo; they do not operate MarkItDown directly.

This repo uses:
- `convert_local(...)`
- plugins disabled
- local files only
- path safety checks for `inputs/raw`
- sidecar fallback when needed

### Native text route

These bypass MarkItDown and are read directly:
- `.txt`
- `.md`
- `.csv`
- `.json`
- `.yaml`
- `.yml`
- `.html`
- `.htm`
- `.vtt`

### MarkItDown route

These are routed through local MarkItDown conversion:
- `.pdf`
- `.docx`
- `.doc`
- `.pptx`
- `.ppt`
- `.xlsx`
- `.xls`
- `.png`
- `.jpg`
- `.jpeg`
- `.epub`
- `.msg`
- `.xml`
- `.zip`

### Sidecar fallback

If one file still fails, place one of these next to the source file:
- `file.ext.txt`
- `file.ext.md`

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

## Outputs

### Review outputs

Created by Phase 1:
- `outputs/review/extraction-review.md`
- `outputs/review/red-flags.md`
- `outputs/review/specialist-pass-sequence.md`
- `outputs/review/workflow-status.json`
- `outputs/review/copilot-runbook.md`

### Drafting outputs

Created only when their phase runs:
- `outputs/requirements.md`
- `outputs/traceability.json`
- `outputs/assumptions.md`
- `outputs/slide-pack.md` — includes explicit wording guidance for consulting-firm response language, restrained bullet use, and prose-first drafting when needed
- `outputs/visual-plan.md`
- `outputs/coverage-matrix.md`
- `outputs/diagrams/*.md`

## Diagram policy

Diagram generation is technical and proposal-oriented, not decorative.

The runtime pushes for diagram families such as:
- target-state architecture
- deployment topology
- integration landscape
- interface sequence
- data flow
- security zones
- migration waves
- dependency maps
- responsibility matrices

Rules:
- use more than one diagram family when justified
- keep all diagrams in markdown with Mermaid fenced blocks
- use approved plain text labels only
- no `<br>`
- no inline HTML

## Limitations

- Repository files still cannot create custom Copilot chat-bubble buttons.
  The permanent repo-side fix is VS Code tasks plus runtime phase locking.
- Quality still depends on good extracted evidence.
- If MarkItDown is unavailable in the active environment, binary extraction will be limited until the environment is fixed.

## Troubleshooting

### `doctor` says MarkItDown is unavailable

Reinstall the repo in the active environment:

```bash
python3 -m pip install -e .
```

Then rerun:

```bash
python3 -m rfp_architect doctor ./workspaces/acme-rfp --json
```

### A routed file still fails

Add a reviewed sidecar file:
- `file.ext.txt`
- `file.ext.md`

Then rerun Phase 1.

### A file is blocked by the path guard

Copy the real file into `inputs/raw` or create a reviewed sidecar artifact inside `inputs/raw`.

## Repository structure

- `src/rfp_architect/` — runtime, extraction, and phase-control code
- `agents/` — front-door and specialist personas
- `.github/copilot-instructions.md` — always-on Copilot workflow rules
- `.github/prompts/` — phase prompt files for the prompt picker
- `.vscode/tasks.json` — clickable VS Code phase controls
- `tests/` — automated checks
- `examples/sample-client-rfp/` — sample workspace

## Current status

This repo now supports:
- runtime-enforced phase progression
- approval-gated artifact creation
- VS Code task-based phase controls
- evidence-first extraction review
- technical, markdown-first diagram scaffolding
- later-phase runtime artifact creation instead of prompt-only hope
