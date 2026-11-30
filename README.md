# RFP Architect

RFP Architect is a local, evidence-first, agentic toolkit for turning client RFP packs into proposal-ready response artifacts.

It is not a deterministic deck generator.

The runtime uses deterministic code only where it is justified:
- document ingestion and extraction
- traceability artifacts
- workspace persistence
- output validation and safety checks

Everything that shapes the proposal response is agent-driven:
- requirement interpretation
- implied priority detection
- assumptions generation
- response storyline
- slide drafting
- visual strategy
- diagram generation
- red-team critique
- revision loops

## Required runtime

Every workstation needs:
- Python 3.10+
- `python` or `py` on PATH
- this repo installed into a virtual environment; the repo pulls `markitdown[all]`
- an AI command bridge that reads JSON on stdin and returns JSON on stdout

Recommended setup per teammate:

macOS/Linux:

```bash
python3 -m venv .venv
source .venv/bin/activate
python3 -m pip install -e .
```

Windows PowerShell:

```powershell
py -3 -m venv .venv
.\.venv\Scripts\Activate.ps1
py -3 -m pip install -e .
```

RFP Architect will not run proposal analysis without the AI command bridge.

Configure the bridge with either:
- environment variable: `RFP_ARCHITECT_LLM_COMMAND`
- CLI override: `--ai-command "<command>"`

## What the AI bridge must do

The bridge command must:
- read one JSON object from stdin
- return one JSON object to stdout
- preserve exact JSON structure
- implement the specialist tasks requested in the payload

The specialist task names currently used are:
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

## Core commands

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

## Doctor check

`doctor` reports whether the workstation is ready for agentic analysis.

The run is ready only when both are true:
- MarkItDown extraction is available
- the AI command bridge is configured

## MarkItDown handling model

RFP Architect uses MarkItDown for local file conversion only.

- local binary and office files are passed through MarkItDown's local-file API
- remote URLs are not used by this toolkit's extractor path
- plugins stay disabled
- native text files still bypass MarkItDown and are read directly
- if one binary file still fails, add a sidecar text file such as `file.pdf.txt` or `file.pdf.md`

This follows the MarkItDown guidance to use the narrowest conversion method for the job. The toolkit uses local-file conversion rather than the broad `convert()` entrypoint.

## End-to-end review chain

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

If red-team review finds weak response shaping, the slide/visual/diagram/coverage steps are run again as a revision loop.

## Outputs

Extraction:
- `working/extracted/documents.json`
- `working/extracted/*.md`
- `working/extracted/*.json`

For MarkItDown-extracted files:
- the `.md` artifact is the main evidence file used by the agent flow
- the `.json` artifact is lightweight metadata from this toolkit, not a full document-layout model
- expect fields such as backend, title, source path, and a text preview

Proposal:
- `outputs/requirements.md`
- `outputs/assumptions.md`
- `outputs/slide-pack.md`
- `outputs/visual-plan.md`
- `outputs/traceability.json`

Review:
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

## Supported inputs

Native text formats:
- `txt`
- `md`
- `csv`
- `json`
- `yaml`
- `html`

MarkItDown-routed formats:
- `pdf`
- `docx`, `doc`
- `pptx`, `ppt`
- `xlsx`, `xls`
- `odt`, `odp`, `ods`
- `png`, `jpg`, `jpeg`, `tiff`, `bmp`, `webp`
- `epub`
- `eml`, `msg`
- `vtt`

Notes:
- this toolkit uses MarkItDown as a local Markdown extractor, not as a URL fetcher
- image captioning or other cloud-backed MarkItDown features are not part of the default repo workflow
- output quality for complex scans or image-heavy PDFs depends on what MarkItDown can recover locally; use sidecar text when needed

## Suggested editor prompt

Use this as the first instruction in VS Code:

`Run doctor, initialize the workspace if needed, tell me where to place the files, then analyze the workspace with the full specialist chain.`

## Repository contents

- `AGENTS.md` — repo-level instructions for coding/chat agents
- `agents/` — front-door and specialist agent personas
- `prompts/` — prompt wrappers used by the AI bridge
- `src/rfp_architect/` — toolkit code
- `tests/` — automated checks
- `examples/sample-client-rfp/` — sample workspace
