# RFP Architect

RFP Architect is a local, evidence-first, agentic toolkit for turning client RFP packs into proposal-ready response artifacts.

It is not a deterministic deck generator.

## Why it exists

The toolkit keeps only the safe plumbing deterministic:
- document ingestion and extraction
- traceability artifacts
- workspace persistence
- output validation and safety checks

Everything that shapes the proposal response is agent-driven:
- requirement interpretation
- implied requirement detection
- assumptions generation
- response storyline
- slide drafting
- visual strategy
- diagram generation
- red-team critique
- revision loops

## At a glance

| Area | What it does |
|---|---|
| Extraction | Converts client files into Markdown evidence artifacts |
| Reasoning | Runs a specialist AI review chain |
| Outputs | Produces requirements, assumptions, slides, visuals, coverage, and review artifacts |
| Format | Markdown-first, including diagrams |
| Runtime model | Local toolkit + external AI command bridge |

## Quick start

1. Create and activate a virtual environment.
2. Install the repo.
3. Configure an AI command bridge.
4. Run `doctor`.
5. Initialize a workspace.
6. Put client files into `inputs/raw`.
7. Run `analyze`.

## Required runtime

Every workstation needs:
- Python 3.10+
- `python` or `py` on PATH
- this repo installed into a virtual environment; the repo pulls `markitdown[all]`
- an AI command bridge that reads JSON on stdin and returns JSON on stdout

RFP Architect will not run proposal analysis without the AI command bridge.

Configure the bridge with either:
- environment variable: `RFP_ARCHITECT_LLM_COMMAND`
- CLI override: `--ai-command "<command>"`

## 5-minute setup

macOS/Linux:

```bash
python3 -m venv .venv
source .venv/bin/activate
python3 -m pip install -e .
export PYTHONPATH="$PWD/src"
python3 -m rfp_architect doctor
```

Windows PowerShell:

```powershell
py -3 -m venv .venv
.\.venv\Scripts\Activate.ps1
py -3 -m pip install -e .
$env:PYTHONPATH="$PWD\src"
py -3 -m rfp_architect doctor
```

## Core workflow

macOS/Linux:

```bash
export PYTHONPATH="$PWD/src"
python3 -m rfp_architect doctor
python3 -m rfp_architect init-workspace ./workspaces/acme-rfp
python3 -m rfp_architect analyze ./workspaces/acme-rfp --title "Acme RFP" --ai-command "python3 ./scripts/my-llm-bridge.py"
```

Windows PowerShell:

```powershell
$env:PYTHONPATH="$PWD\src"
py -3 -m rfp_architect doctor
py -3 -m rfp_architect init-workspace .\workspaces\acme-rfp
py -3 -m rfp_architect analyze .\workspaces\acme-rfp --title "Acme RFP" --ai-command "py -3 .\scripts\my-llm-bridge.py"
```

## AI bridge contract

The bridge command must:
- read one JSON object from stdin
- return one JSON object to stdout
- preserve exact JSON structure
- implement the specialist tasks requested in the payload

Current specialist task names:
- `workflow_conductor`
- `requirements_analyst`
- `implied_requirements_analyst`
- `assumptions_guardian`
- `storyboard_architect`
- `slide_strategist`
- `visual_strategist`
- `diagram_architect`
- `coverage_mapper`
- `response_red_team`
- `red_flag_auditor`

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

Put client source files in:
- `workspaces/<client>/inputs/raw/`

Optional analyst notes go in:
- `workspaces/<client>/inputs/notes/`

## Doctor check

`doctor` reports whether the workstation is ready for agentic analysis.

The run is ready only when both are true:
- MarkItDown extraction is available
- the AI command bridge is configured

## How MarkItDown is used here

RFP Architect uses MarkItDown for local file conversion only.

This repo intentionally follows MarkItDown's safer usage guidance:
- use the narrow local-file conversion path
- do not use the broad permissive `convert()` entrypoint
- do not use URL-based conversion in the extractor path
- keep plugins disabled

Current extractor behavior:
- native text files bypass MarkItDown and are read directly
- local binary and office files are passed through MarkItDown's local-file API
- if a file still fails, use a sidecar text file such as `file.pdf.txt` or `file.pdf.md`

What this means in practice:
- the repo is local-file oriented
- it does not treat MarkItDown as a web fetcher
- it does not rely on plugin-based extraction behavior
- it stays predictable across teammate machines

## Supported inputs

| Mode | Formats |
|---|---|
| Native text | `txt`, `md`, `csv`, `json`, `yaml`, `html` |
| MarkItDown-routed | `pdf`, `docx`, `doc`, `pptx`, `ppt`, `xlsx`, `xls`, `odt`, `odp`, `ods`, `png`, `jpg`, `jpeg`, `tiff`, `bmp`, `webp`, `epub`, `eml`, `msg`, `vtt` |

Notes:
- this toolkit uses MarkItDown as a local Markdown extractor, not as a URL fetcher
- image captioning or other cloud-backed MarkItDown features are not part of the default repo workflow
- output quality for complex scans or image-heavy PDFs depends on what MarkItDown can recover locally; use sidecar text when needed

## Review chain

RFP Architect runs this specialist chain:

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

If red-team review finds weak response shaping, the slide, visual, diagram, and coverage steps are rerun as a revision loop.

## Outputs

### Extraction artifacts
- `working/extracted/documents.json`
- `working/extracted/*.md`
- `working/extracted/*.json`

For MarkItDown-extracted files:
- the `.md` artifact is the main evidence file used by the agent flow
- the `.json` artifact is lightweight metadata from this toolkit, not a full document-layout model
- expect fields such as backend, title, source path, and a text preview

### Proposal artifacts
- `outputs/requirements.md`
- `outputs/assumptions.md`
- `outputs/slide-pack.md`
- `outputs/visual-plan.md`
- `outputs/traceability.json`

### Review artifacts
- `outputs/coverage-matrix.md`
- `outputs/review/specialist-pass-sequence.md`
- `outputs/review/red-flags.md`
- `outputs/review/agentic-run.json`
- `outputs/diagrams/*.md`

## Diagram policy

Diagram generation is agentic, not template-bound.

The visual layer may choose from multiple diagram families depending on the client need, including:
- target architecture diagram
- integration diagram
- capability map
- domain context diagram
- system landscape view
- sequence diagram
- workflow diagram
- dependency map
- roadmap
- operating model view
- responsibility matrix
- heat map
- phased transition view
- data flow diagram

All generated diagram artifacts must be markdown files containing Mermaid fenced blocks.
No `.mmd` artifacts are produced.

## Suggested editor prompt

Use this as the first instruction in VS Code:

`Run doctor, initialize the workspace if needed, tell me where to place the files, then analyze the workspace with the full specialist chain.`

## Failure handling

### If `doctor` says MarkItDown is unavailable
- activate the correct virtual environment
- reinstall the repo with `python -m pip install -e .`
- rerun `doctor`

### If one binary file still fails
- add `file.ext.txt` or `file.ext.md` next to the source file
- rerun `analyze`

### If the AI bridge is missing
- set `RFP_ARCHITECT_LLM_COMMAND`
- or pass `--ai-command "<command>"`

## Repository contents

- `README.md` — setup and operating guide
- `AGENTS.md` — repo-level instructions for coding/chat agents
- `agents/` — front-door and specialist agent personas
- `prompts/` — prompt wrappers used by the AI bridge
- `src/rfp_architect/` — toolkit code
- `tests/` — automated checks
- `examples/sample-client-rfp/` — sample workspace
