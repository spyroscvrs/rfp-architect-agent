# RFP Architect

> Local, evidence-first RFP response toolkit for VS Code + GitHub Copilot teams.

RFP Architect is built for the setup you actually have:
- one shared repo
- local document extraction
- GitHub Copilot already available in VS Code
- model choice handled in the Copilot UI by your organization

This repo is not supposed to ask each user to wire up their own provider, API keys, or bridge command.
It is also not supposed to run the entire end-to-end workflow from one vague Copilot prompt.

## The plain-English setup

Each team member does only this:

1. Clone this repo
2. Create a Python virtual environment
3. Install this repo
4. Open the repo in VS Code
5. Use GitHub Copilot on the right-hand side

That is it.

They do not need to:
- clone the MarkItDown repo separately
- manually configure an LLM provider in this repo
- set a bridge command
- run a separate local model backend

## How MarkItDown fits in

MarkItDown is an internal dependency of this repo.

When a teammate runs:

```bash
python -m pip install -e .
```

this repo installs its own dependencies, including `markitdown[all]`.

So the real model is:
- teammates install your repo
- your repo pulls MarkItDown
- your repo decides when to use MarkItDown
- teammates do not operate MarkItDown directly

## Operating model

| Layer | What the repo does | What Copilot does |
|---|---|---|
| Setup | workspace creation, file routing, extraction, artifact persistence | none |
| Evidence prep | extracted markdown, metadata, traceability, review scaffolds | none |
| Proposal shaping | starter artifacts only | requirements refinement, implied requirements, assumptions, storyline, slides, visuals, diagrams |
| QA | red-flag scaffolding, workflow status, runbook | critique, revision, final proposal wording |

## What `analyze` does now

`analyze` no longer tries to run an internal LLM bridge.

It prepares only the Phase 1 review bundle by:
- extracting local files
- writing evidence artifacts under `working/extracted/`
- extracting candidate requirement signals for internal counting and runbook guidance
- writing an extraction review bundle for the first review pass
- writing red flags for extraction gaps
- writing a Copilot runbook for the specialist workflow
- writing workflow status for the orchestrator

It does not create the later-phase drafting artifacts during analysis.
That means no starter `requirements.md`, `assumptions.md`, `slide-pack.md`, `visual-plan.md`, or `coverage-matrix.md` is generated in Phase 1.
Those files must only appear when the corresponding phase reaches.

So the repo becomes the toolkit.
GitHub Copilot in VS Code becomes the agent runtime.

## Quick start

One-time terminal-only setup:
- clone the repo
- create the virtual environment
- install the repo

After the repo is installed, stay inside the Copilot UI for the actual workspace workflow.
There should be no duplicated terminal workflow and no duplicated agent-UI workflow.
The only repeated terminal commands should be the ones Copilot itself runs for you from the VS Code agent experience.

### macOS / Linux

```bash
git clone <your-repo-url>
cd rfp-architect-agent
python3 -m venv .venv
source .venv/bin/activate
python3 -m pip install -e .
export PYTHONPATH="$PWD/src"
code .
```

### Windows PowerShell

```powershell
git clone <your-repo-url>
cd rfp-architect-agent
py -3 -m venv .venv
.\.venv\Scripts\Activate.ps1
py -3 -m pip install -e .
$env:PYTHONPATH="$PWD\src"
code .
```

## What `doctor` means

`doctor` checks local toolkit readiness, not model-provider readiness.

It also creates the workspace folder when you pass a workspace path.
That is the only point in the workflow where the repo should create the workspace.

Today `doctor` does two things:
- checks whether MarkItDown is available in the repo environment
- creates or verifies the workspace when you run `doctor <workspace>`

If `doctor` is good, the next step is not provider setup.
The next step is to open VS Code and use GitHub Copilot with the repo.

## Team workflow

### Step 1: run doctor and create the workspace

```bash
python3 -m rfp_architect doctor ./workspaces/acme-rfp
```

Important:
- `doctor <workspace>` creates the workspace folder structure
- `analyze` does not create the workspace
- do not rely on `init-workspace`; it is deprecated

### Step 2: place client files here

```text
workspaces/acme-rfp/inputs/raw/
```

Optional notes go here:

```text
workspaces/acme-rfp/inputs/notes/
```

### Step 3: prepare the workspace

```bash
python3 -m rfp_architect analyze ./workspaces/acme-rfp --title "Acme RFP"
```

### Step 4: open VS Code + Copilot

Then use GitHub Copilot in the editor UI to continue the specialist workflow.
From this point onward, keep the user workflow in the Copilot UI instead of bouncing between README terminal steps and separate manual chat steps.

## Mandatory interaction contract

Do not start with one giant end-to-end prompt.
Do not ask Copilot to analyze, draft, diagram, and red-team in one go.
This repo is meant to be used phase by phase.

Bad opening prompts:

```text
Analyze this RFP and produce the full final response pack.
```

```text
Run the whole workflow and generate all slides, assumptions, diagrams, and the final answer.
```

Use the phased prompts below instead.

This repo also ships prompt files under `.github/prompts/` for each phase.
Use those prompt files from the Copilot prompt picker when available.
If prompt files are not visible yet in VS Code, see `.vscode/settings.json` in this repo.

Important limitation:
- this repo can enforce explicit approval checkpoints in the Copilot conversation
- GitHub Copilot repository files do not create custom confirmation buttons by themselves
- use the phase prompt files from the prompt picker, or give explicit approval in chat, to move to the next phase

## What to write first, second, third

If a teammate opens the repo for the first time, use this exact sequence in GitHub Copilot.

### First message

Use this to get oriented:

```text
Run doctor for the workspace path `./workspaces/<client>` and tell me if the local toolkit is ready. Create the workspace if it does not exist yet, then explain where I should put the client files.
```

Expected outcome:
- Copilot runs `doctor`
- confirms whether MarkItDown is available
- doctor creates the workspace
- points you to `workspaces/<client>/inputs/raw/`
- stop after this phase
- wait for explicit user approval before going further

Files that should exist or be checked after this phase:
- `workspaces/<client>/inputs/raw/`
- `workspaces/<client>/inputs/notes/`
- `workspaces/<client>/working/extracted/`
- `workspaces/<client>/outputs/review/`
- `workspaces/<client>/config/project.yaml`

### Second message

After `doctor <workspace>` has already created the workspace and you have added the client files:

```text
Run analyze for this workspace and show me the outputs that were created. Do not create the workspace in this step.
```

Expected outcome:
- Copilot runs `analyze`
- shows the generated files under `working/extracted/` and `outputs/`
- stop after this phase
- wait for explicit user approval before going further

Files that should now exist after this phase:
- `workspaces/<client>/inputs/raw/`
- `workspaces/<client>/working/extracted/documents.json`
- `workspaces/<client>/working/extracted/*.md`
- `workspaces/<client>/outputs/review/extraction-review.md`
- `workspaces/<client>/outputs/review/red-flags.md`
- `workspaces/<client>/outputs/review/specialist-pass-sequence.md`
- `workspaces/<client>/outputs/review/workflow-status.json`
- `workspaces/<client>/outputs/review/copilot-runbook.md`

Important:
- these are phase-1 review artifacts, not a finished proposal response
- do not expect later-phase drafting artifacts yet
- do not continue drafting in the same prompt
- analyze does not create the workspace; if the workspace is missing, go back and run `doctor <workspace>` first

### Third message

After extraction is complete:

```text
Review the extracted artifacts first, then summarize the explicit requirements, implied requirements, and any extraction gaps or blockers.
```

Expected outcome:
- Copilot reads `working/extracted/*.md`
- checks `outputs/review/extraction-review.md`
- checks `outputs/review/red-flags.md`
- tells you what was actually found versus what is still unclear
- stop after this phase
- wait for explicit user approval before going further

Files to focus on in this phase:
- `working/extracted/*.md`
- `working/extracted/*.json`
- `outputs/review/extraction-review.md`
- `outputs/review/red-flags.md`

### Fourth message

When you want proposal drafting to begin:

```text
Use the specialist workflow to draft the response pack. Favor technology, solution architecture, integration, development, security, environments, migration, testing, and delivery mechanics over commercial material. Produce assumptions, slide direction, visual recommendations, and only the markdown diagram artifacts that are justified. Stop after this phase.
```

Expected outcome:
- Copilot uses the specialist agent files in `agents/`
- drafts response-ready content
- keeps diagrams in markdown form
- calls out blockers instead of hiding them
- wait for explicit user approval before going further

Files to improve in this phase:
- `outputs/requirements.md`
- `outputs/traceability.json`
- `outputs/assumptions.md`
- `outputs/slide-pack.md`

Guardrail:
- do not ask for the final polished answer yet
- do not jump straight into red-team in the same prompt

### Fifth message

When you want visual planning and diagrams:

```text
Recommend and draft only the justified markdown diagrams for the current slide pack. Keep the focus on architecture, integration, data flow, environments, sequencing, and implementation mechanics. Use more than one diagram family when justified by the RFP, and use approved plain text labels only: no <br> and no inline HTML. Stop after this phase.
```

Expected outcome:
- Copilot improves the visual plan
- creates only the diagrams that are actually justified
- keeps the output technical and architecture-led
- wait for explicit user approval before going further

Files to improve in this phase:
- `outputs/visual-plan.md`
- `outputs/diagrams/*.md`

### Sixth message

When you want a quality pass:

```text
Red-team the current response pack, show me weak claims or weak slides, then revise the pack so it reads like a stronger technical vendor response.
```

Expected outcome:
- Copilot critiques the current draft
- strengthens wording
- improves coverage and response quality
- keeps assumptions and facts separate

Files to improve in this phase:
- `outputs/assumptions.md`
- `outputs/slide-pack.md`
- `outputs/visual-plan.md`
- `outputs/review/red-flags.md`

## Short interaction pattern

If you want the shortest possible version, the team can follow this pattern:

1. `Run doctor <workspace>, create the workspace, and tell me where the files go.`
2. `Run analyze for that workspace.`
3. `Review extracted artifacts and summarize requirements and blockers.`
4. `Draft the response pack using the specialist workflow.`
5. `Draft the justified markdown diagrams.`
6. `Red-team it and improve it.`

Segmentation rule:
- complete one major phase per prompt
- stop after this phase
- wait for explicit user approval before moving into the next major phase

## Phase-by-phase operating model

Phase 1: Setup and extraction
- run `doctor <workspace>` so it creates or confirms the workspace
- place files under `inputs/raw/`
- run `analyze`
- stop

Phase 2: Evidence review
- inspect extracted markdown and metadata
- create and confirm explicit requirements, implied requirements, and blockers
- stop

Phase 3: Assumptions
- enrich `outputs/assumptions.md`
- focus on technical and delivery protections
- stop

Phase 4: Slides
- enrich `outputs/slide-pack.md`
- focus on architecture, integration, engineering, environments, migration, testing, and sequencing
- scale the slide pack to the RFP size
- stop

Phase 5: Visuals and diagrams
- enrich `outputs/visual-plan.md`
- create only justified markdown diagrams under `outputs/diagrams/`
- keep the focus on technical explanation, not decorative visuals
- stop

Phase 6: Red-team and final strengthening
- critique the current pack
- remove weak claims and thin slides
- tighten assumptions, slide content, and visuals
- stop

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

## What files the repo produces

### Extraction artifacts

- `working/extracted/documents.json`
- `working/extracted/*.md`
- `working/extracted/*.json`

For MarkItDown-routed files:
- `.md` is the main evidence artifact
- `.json` is lightweight metadata from this repo
- current metadata includes backend, title, source path, preview, conversion API, and markdown character count

### Drafting artifacts

- Phase 2 creates `outputs/requirements.md`
- Phase 2 creates `outputs/traceability.json`
- Phase 3 creates `outputs/assumptions.md`
- Phase 4 creates `outputs/slide-pack.md`
- Phase 5 creates `outputs/visual-plan.md`
- Phase 6 creates `outputs/coverage-matrix.md`

### Review artifacts

- `outputs/review/extraction-review.md`
- `outputs/review/red-flags.md`
- `outputs/review/specialist-pass-sequence.md`
- `outputs/review/workflow-status.json`
- `outputs/review/copilot-runbook.md`

## How file handling works

RFP Architect follows MarkItDown's documented security posture:
- use the narrowest conversion API needed
- treat file access as privileged I/O
- avoid broad or permissive conversion paths

That is why this repo:
- uses `convert_local(...)`, not broad `convert(...)`
- keeps MarkItDown plugins disabled
- uses local files only in the extractor path
- blocks files that resolve outside `inputs/raw`
- prefers reviewed sidecar text when a file still fails

### File routing order

| Priority | Route | When it is used |
|---|---|---|
| 1 | Native text | for text-like files already handled by the repo |
| 2 | Sidecar text | when `file.ext.txt` or `file.ext.md` exists next to a routed file |
| 3 | MarkItDown local conversion | for supported binary / Office / document inputs |
| 4 | Placeholder + blocking red flag | when none of the above can safely produce evidence |

### Native text route

These bypass MarkItDown and are read directly:
- `txt`
- `md`
- `csv`
- `json`
- `yaml`
- `yml`
- `html`
- `htm`
- `vtt`

### MarkItDown-routed local files

These are routed through MarkItDown local conversion:
- `pdf`
- `docx`
- `doc`
- `pptx`
- `ppt`
- `xlsx`
- `xls`
- `png`
- `jpg`
- `jpeg`
- `epub`
- `msg`
- `xml`
- `zip`

### Sidecar fallback

If one file still fails, add either:
- `file.ext.txt`
- `file.ext.md`

next to the source file.

### Path safety rule

If a file inside `inputs/raw` is a symlink that resolves outside the workspace raw folder, the repo skips it and records a blocking extraction gap.

## Specialist workflow used in VS Code

1. Workflow Conductor
2. Requirements Analyst
3. Implied Requirements Analyst
4. Assumptions Guardian
5. Storyboard Architect
6. Slide Strategist
7. Visual Strategist
8. Diagram Architect
9. Coverage Mapper
10. Response Red Team
11. Red-Flag Auditor
12. Workflow Conductor final gate

## Diagram policy

Diagram generation remains markdown-first.

All diagram artifacts should stay under:
- `outputs/diagrams/*.md`

And diagrams should be written with Mermaid fenced blocks.
No `.mmd` deliverables should be used as the working artifact.
Use approved plain text labels only: no `<br>` and no inline HTML.

## Failure handling

### If `doctor` says MarkItDown is unavailable
- activate the correct virtual environment
- reinstall the repo with `python -m pip install -e .`
- rerun `doctor`

### If one routed file still fails
- add `file.ext.txt` or `file.ext.md`
- rerun `analyze`

### If a file is blocked by the path guard
- copy the real file into `inputs/raw`
- or add a reviewed sidecar text artifact inside `inputs/raw`
- rerun `analyze`

## Repository contents

- `README.md` — setup and operating guide
- `.github/copilot-instructions.md` — always-on Copilot workflow rules
- `.github/prompts/` — phase-by-phase prompt files for the VS Code prompt picker
- `.vscode/settings.json` — enables prompt-file support for the workspace
- `AGENTS.md` — repo-level instructions for coding/chat agents
- `agents/` — front-door and specialist personas for Copilot-driven review
- `prompts/` — reusable prompt text for editor-driven workflows
- `src/rfp_architect/` — toolkit code
- `tests/` — automated checks
- `examples/sample-client-rfp/` — sample workspace
