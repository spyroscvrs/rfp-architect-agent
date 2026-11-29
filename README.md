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

Each workstation needs:

- Python 3.10 or newer
- `python` or `py` available on PATH
- Docling already installed in that Python environment
- VS Code
- the team's chosen VS Code chat or coding assistant extension

Runtime dependency profile:

- one preinstalled Python prerequisite: `docling-slim` (Docling runtime)
- the rest of the toolkit uses local repo code and the Python standard library
- no PATH changes, no global Python package installs, no registry changes, no system package manager usage are performed by this repo

If corporate restrictions block Python or Docling installation, IT needs to pre-install and approve them on each team laptop first.

## Simple team flow

1. make sure Python 3.10+ is installed
2. install Docling in that Python environment
3. get the repo from GitHub
4. open the repo folder in VS Code
5. create a client workspace
6. put the client RFP files into `workspaces/<client>/inputs/raw/`
7. interact with the `RFP Architect` agent

First instruction in VS Code:

`Initialize a workspace, tell me where to put the files, then analyze them.`

## Recommended corporate rollout

For locked-down corporate laptops, the recommended model is:

1. make IT standardize Python 3.10+ on every team laptop
2. make IT pre-install Docling Slim in that Python environment on every team laptop
3. make IT or the repo owner verify that `py` or `python` works on every team laptop
4. let each team member clone the repo locally
5. have team members drop client files into `workspaces/<client>/inputs/raw/`

That keeps setup explicit and local, without batch installers or hidden machine changes from this repo.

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
$env:PYTHONPATH="$PWD\src"
py -3 -m rfp_architect doctor
py -3 -m rfp_architect init-workspace .\workspaces\acme-rfp
py -3 -m rfp_architect analyze .\workspaces\acme-rfp --title "Acme RFP"
```

macOS/Linux:

```bash
export PYTHONPATH="$PWD/src"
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

This repo:

- expects Python and Docling Slim to already exist on the laptop
- keeps the toolkit code local in the repo
- does not change PATH, registry, global Python packages, or system package managers
- relies on direct Python commands instead of repo installer scripts

## Repository contents

- `AGENTS.md` — instructions for coding/chat agents
- `agents/` — front-door and specialist agent personas
- `.vscode/tasks.json` — ready-made VS Code tasks
- `prompts/` — reusable prompt starters
- `src/rfp_architect/` — toolkit code
- `tests/` — automated checks
- `examples/sample-client-rfp/` — sample workspace

## Who this is for

RFP Architect is built for teams that want:

- local-first handling of client documents
- open-source tooling only
- stronger requirement coverage discipline
- evidence-backed slide preparation
- a cleaner VS Code workflow for bid response work
