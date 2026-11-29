<div align="center">

# RFP Architect

Turn mixed client documentation into evidence-backed RFP response slides.

<p>
  <img alt="Platform" src="https://img.shields.io/badge/platform-Windows%20%7C%20macOS%20%7C%20Linux-1f2937?style=flat-square">
  <img alt="Setup" src="https://img.shields.io/badge/setup-local%20runtime-0f766e?style=flat-square">
  <img alt="Docling" src="https://img.shields.io/badge/extraction-Docling-2563eb?style=flat-square">
  <img alt="License" src="https://img.shields.io/badge/license-MIT-7c3aed?style=flat-square">
</p>

</div>

RFP Architect is a local, open-source toolkit for solution architecture teams. It reads messy client document packs, extracts the evidence that matters, and turns that evidence into proposal-ready slide content, assumptions, visual guidance, and review artifacts.

## What it does

- extracts content from mixed document packs with Docling
- preserves extracted artifacts for traceability and reuse
- identifies requirement-like statements from source material
- drafts assumptions with reasoning
- prepares slide-by-slide response content
- recommends visuals only where they add value
- produces review artifacts before the deck is finalized

## How it works

| Step | What happens |
|---|---|
| 1. 📥 Ingest | Drop the client pack into the workspace. RFP Architect reads mixed formats and routes supported binary files through Docling. |
| 2. 🧠 Analyze | The toolkit extracts evidence, identifies requirements, drafts assumptions, and prepares slide-ready response content. |
| 3. 🛡 Review | The specialist review layer produces coverage, pass-sequence, red-flag, and diagram artifacts before the deck is finalized. |

## What team members need

For a clean corporate rollout, do not install the runtime on every laptop.
Use one approved runtime host or workstation where Python and Docling are installed once.
Team members then access that prepared repo through VS Code.

Each team member needs:

- VS Code
- the team's chosen VS Code chat or coding assistant extension
- access to the prepared repo or approved runtime host

Runtime dependency profile:

- one external Python runtime dependency: `docling`
- the rest of the toolkit uses local repo code and the Python standard library
- install is local to the prepared repo only
- no PATH changes, no global Python package installs, no registry changes, no system package manager usage on team laptops

If corporate restrictions make local Python package installs unreliable, prepare one approved runtime host and have the team work against that prepared environment instead of installing dependencies on each laptop.

## Simple team flow

1. get the repo from GitHub, or open the prepared repo on the approved runtime host
2. open the repo folder in VS Code
3. if the runtime is not already prepared, ask the repo owner or admin to prepare it once
4. create a client workspace
5. put the client RFP files into `workspaces/<client>/inputs/raw/`
6. interact with the `RFP Architect` agent

First instruction in VS Code:

`Initialize a workspace, tell me where to put the files, then analyze them.`

## Recommended corporate deployment

For locked-down corporate laptops, the recommended model is:

1. prepare one approved runtime host or shared workstation
2. install Python and the repo-local Docling runtime there once
3. keep the repo on that prepared machine
4. let team members access it through VS Code
5. have team members drop client files into `workspaces/<client>/inputs/raw/`

That removes batch installers and per-laptop runtime setup from the day-to-day workflow.

## What gets produced

| Area | Artifacts |
|---|---|
| Extraction | `working/extracted/documents.json`, `working/extracted/*.md`, `working/extracted/*.json` |
| Proposal | `outputs/requirements.md`, `outputs/assumptions.md`, `outputs/slide-pack.md`, `outputs/visual-plan.md`, `outputs/traceability.json` |
| Review | `outputs/coverage-matrix.md`, `outputs/review/specialist-pass-sequence.md`, `outputs/review/red-flags.md`, `outputs/diagrams/*.mmd` |

## Supported inputs

Native text formats:

- `txt`
- `md`
- `csv`
- `json`
- `yaml`
- `html`

Docling-routed formats:

- `pdf`
- `docx`, `doc`
- `pptx`, `ppt`
- `xlsx`, `xls`
- `odt`, `odp`, `ods`
- `png`, `jpg`, `jpeg`, `tiff`, `bmp`, `webp`
- `epub`
- `eml`, `msg`
- `vtt`

## Visual policy

Not every slide should contain a diagram.

RFP Architect recommends visuals only when they improve clarity. Typical outputs include:

- architecture diagrams
- integration diagrams
- dependency maps
- heat maps
- roadmaps
- landscape views

## Workspace layout

Client files should be placed here every time:

- primary client documents: `workspaces/<client>/inputs/raw/`
- optional analyst notes: `workspaces/<client>/inputs/notes/`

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

## Core commands

Windows PowerShell:

```powershell
$env:PYTHONNOUSERSITE="1"
$env:PYTHONPATH="$PWD\.runtime\site;$PWD\src"
py -3 -m pip install --isolated --disable-pip-version-check --no-cache-dir --upgrade --target .runtime\site -r requirements-runtime.txt
py -3 -m rfp_architect doctor
py -3 -m rfp_architect init-workspace .\workspaces\acme-rfp
py -3 -m rfp_architect analyze .\workspaces\acme-rfp --title "Acme RFP"
```

macOS/Linux:

```bash
export PYTHONNOUSERSITE=1
export PYTHONPATH="$PWD/.runtime/site:$PWD/src"
python3 -m pip install --isolated --disable-pip-version-check --no-cache-dir --upgrade --target .runtime/site -r requirements-runtime.txt
python3 -m rfp_architect doctor
python3 -m rfp_architect init-workspace ./workspaces/acme-rfp
python3 -m rfp_architect analyze ./workspaces/acme-rfp --title "Acme RFP"
```

## Recommended VS Code prompts

- `Run the doctor check and tell me if this workstation is ready.`
- `Initialize a new workspace in ./workspaces/acme-rfp.`
- `Analyze the workspace in ./workspaces/acme-rfp.`
- `Review the assumptions and tighten the wording.`
- `Review the slide pack and strengthen the solution positioning.`

## Setup behavior

The setup process:

- creates a local `.runtime/site` folder in the prepared repo
- installs a minimal runtime dependency profile
- installs Docling as the single external runtime dependency
- keeps the toolkit code local in the repo
- does not change PATH, registry, global Python packages, or system package managers on team laptops
- relies on direct Python commands instead of repo installer scripts

## Repository contents

- `AGENTS.md` — instructions for coding/chat agents
- `agents/` — front-door and specialist agent personas
- `.vscode/tasks.json` — ready-made VS Code tasks
- `prompts/` — reusable prompt starters
- `src/rfp_architect/` — toolkit code
- `tests/` — automated checks
- `examples/sample-client-rfp/` — sample workspace
- `requirements-runtime.txt` — minimal runtime dependency list

## Who this is for

RFP Architect is built for teams that want:

- local-first handling of client documents
- open-source tooling only
- stronger requirement coverage discipline
- evidence-backed slide preparation
- a cleaner VS Code workflow for bid response work
