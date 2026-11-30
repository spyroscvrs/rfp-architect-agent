# RFP Architect

> Local, evidence-first, agentic RFP response generation.

RFP Architect turns a client RFP workspace into proposal-ready response artifacts without pretending a deterministic rules engine is an AI solution.

It keeps the plumbing deterministic and the proposal thinking agentic.

## What it is

RFP Architect is a local toolkit for:
- extracting evidence from client documents
- identifying explicit and implied requirements
- generating protective assumptions
- drafting response-ready slide content
- choosing visuals and generating diagram artifacts
- red-teaming the response before human review

## What it is not

It is not:
- a deterministic deck templater
- a hidden fallback chain that silently writes generic slides when AI is unavailable
- a cloud ingestion service
- a web fetcher built on top of MarkItDown

## Operating model

| Layer | What stays deterministic | What stays agentic |
|---|---|---|
| Ingestion | workspace scan, file routing, artifact persistence, validation | none |
| Evidence prep | text normalization, traceability persistence | none |
| Proposal shaping | none | requirements, implied requirements, assumptions, storyline, slides, visuals, diagrams |
| Review | artifact rendering, run logging | critique, revision pressure, readiness judgment |

## End-to-end flow

```mermaid
flowchart TD
    A[inputs/raw] --> B[Extraction router]
    B --> C[Native text path]
    B --> D[Sidecar text path]
    B --> E[MarkItDown local conversion]
    C --> F[working/extracted]
    D --> F
    E --> F
    F --> G[Specialist review loop]
    G --> H[Requirements]
    G --> I[Assumptions]
    G --> J[Slide pack]
    G --> K[Visual plan]
    G --> L[Diagrams]
    G --> M[Coverage + red flags + run log]
```

## Why teams use it

- One repo, one workflow, one workspace model
- Markdown-first outputs, including diagrams
- No deterministic drafting fallback when the AI bridge is missing
- Reviewable intermediate artifacts under `working/` and `outputs/`
- Safer local-only document routing for MarkItDown-backed extraction

## Quick start

1. Create and activate a virtual environment.
2. Install the repo.
3. Configure an AI command bridge.
4. Run `doctor`.
5. Initialize a workspace.
6. Put client files into `inputs/raw`.
7. Run `analyze`.

## 5-minute setup

### macOS / Linux

```bash
python3 -m venv .venv
source .venv/bin/activate
python3 -m pip install -e .
export PYTHONPATH="$PWD/src"
python3 -m rfp_architect doctor
```

### Windows PowerShell

```powershell
py -3 -m venv .venv
.\.venv\Scripts\Activate.ps1
py -3 -m pip install -e .
$env:PYTHONPATH="$PWD\src"
py -3 -m rfp_architect doctor
```

## Runtime requirements

Every workstation needs:
- Python 3.10+
- `python` or `py` on PATH
- this repo installed into a virtual environment
- an AI command bridge that reads JSON from stdin and returns JSON to stdout

The repo currently depends on `markitdown[all]` for the simplest teammate setup.

Important: the runtime does not use MarkItDown broadly just because the package is installed broadly.
The toolkit still uses only the narrow local-file conversion path in code.

RFP Architect will not run proposal analysis without the AI bridge.

Configure the bridge with either:
- `RFP_ARCHITECT_LLM_COMMAND`
- `--ai-command "<command>"`

## Core workflow

### macOS / Linux

```bash
export PYTHONPATH="$PWD/src"
python3 -m rfp_architect doctor
python3 -m rfp_architect init-workspace ./workspaces/acme-rfp
python3 -m rfp_architect analyze ./workspaces/acme-rfp --title "Acme RFP" --ai-command "python3 ./scripts/my-llm-bridge.py"
```

### Windows PowerShell

```powershell
$env:PYTHONPATH="$PWD\src"
py -3 -m rfp_architect doctor
py -3 -m rfp_architect init-workspace .\workspaces\acme-rfp
py -3 -m rfp_architect analyze .\workspaces\acme-rfp --title "Acme RFP" --ai-command "py -3 .\scripts\my-llm-bridge.py"
```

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

A workstation is ready only when both are true:
- MarkItDown extraction is available
- the AI command bridge is configured

## How file handling works

RFP Architect follows MarkItDown's documented guidance to use the narrowest conversion API needed and to treat file access as privileged I/O.

That is why the repo does all of the following:
- uses `convert_local(...)`, not the broad `convert(...)` entrypoint
- keeps MarkItDown plugins disabled
- stays local-file only in the extractor path
- blocks files that resolve outside `inputs/raw`
- prefers reviewed sidecar text over risky guesswork when a file still fails

### File routing order

| Priority | Route | When it is used |
|---|---|---|
| 1 | Native text | For plain text-like files the repo already handles directly |
| 2 | Sidecar text | When `file.ext.txt` or `file.ext.md` exists next to a routed file |
| 3 | MarkItDown local conversion | For supported local binary/Office/document inputs |
| 4 | Placeholder + blocking red flag | When none of the above can safely produce evidence |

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

These are routed through MarkItDown's local conversion path:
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

If a local file still fails to convert cleanly, add one of these next to it:
- `file.ext.txt`
- `file.ext.md`

The sidecar is treated as the reviewed fallback evidence source for that file.

### Safety rule

If a file inside `inputs/raw` is a symlink that resolves outside the workspace raw folder, the repo skips it and records a blocking extraction gap.

## MarkItDown usage notes

This repo uses MarkItDown as a local Markdown converter, not as a product surface.

What the repo uses:
- local conversion
- Markdown output
- lightweight title/preview metadata

What the repo intentionally does not use in the default extraction path:
- URL conversion
- plugin-driven behavior
- cloud analyzers
- web fetching
- image captioning workflows
- audio transcription workflows

This keeps teammate behavior more predictable and aligns with the repo's security posture.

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

## Specialist chain

| Step | Specialist | Purpose |
|---|---|---|
| 1 | Workflow Conductor | gates the run and final readiness |
| 2 | Requirements Analyst | extracts explicit asks only |
| 3 | Implied Requirements Analyst | surfaces hidden asks and response implications |
| 4 | Assumptions Guardian | generates protective assumptions |
| 5 | Storyboard Architect | shapes the proposal narrative |
| 6 | Slide Strategist | drafts response-ready slide content |
| 7 | Visual Strategist | chooses the visual portfolio |
| 8 | Diagram Architect | generates markdown diagram artifacts |
| 9 | Coverage Mapper | checks requirement-to-response coverage |
| 10 | Response Red Team | critiques weak or generic response behavior |
| 11 | Red-Flag Auditor | labels blockers vs warnings |
| 12 | Workflow Conductor | performs the final gate |

If red-team review finds weak response shaping, the slide, visual, diagram, and coverage stages are rerun as a revision bundle.

## Outputs

### Extraction artifacts

| Artifact | Purpose |
|---|---|
| `working/extracted/documents.json` | machine-readable extraction manifest |
| `working/extracted/*.md` | primary evidence artifacts consumed by the agent loop |
| `working/extracted/*.json` | lightweight extraction metadata for routed files |

For MarkItDown-routed files:
- the `.md` file is the main evidence artifact
- the `.json` file is lightweight metadata from this toolkit, not a full layout/document model
- current metadata includes items such as backend, title, source path, preview, conversion API, and markdown character count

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

The system may choose from multiple diagram families depending on the need, including:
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

### If one routed file still fails
- add `file.ext.txt` or `file.ext.md` next to the source file
- rerun `analyze`

### If a file is blocked by the path guard
- copy the actual file into `inputs/raw`
- or place a reviewed sidecar text artifact inside `inputs/raw`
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
