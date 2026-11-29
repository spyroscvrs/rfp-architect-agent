RFP Architect Toolkit

Local, open-source toolkit for preparing RFP response presentation content from mixed client documentation.

What this does

- Reads client RFP packs from a local workspace
- Uses Docling as the primary binary-document extraction layer
- Persists extracted markdown artifacts under working/extracted/ so they can be reviewed and reused
- Extracts evidence and requirement-like statements
- Produces a plain assumptions list with reasoning
- Produces slide-by-slide response content
- Produces a visual plan only where a visual helps
- Generates simple Mermaid specs for architecture, integration, and roadmap visuals
- Keeps traceability back to source files

What this does not require

- No Hermes install
- No cloud-only parsing service
- No vendor-locked workflow

How team members use it in VS Code

This should be the standard team process:

1. unzip or clone the toolkit folder
2. double-click install.bat
3. wait for installation to complete
4. open the same folder in VS Code
5. use the RFP Architect agent

Equivalent manual wording for non-Windows users:
- macOS/Linux: run ./install.sh, then open the folder in VS Code

After installation, the first in-editor action should be:
- ask the agent to run the doctor check

Recommended interaction pattern in VS Code chat

- "Run the doctor command and tell me what extraction capability is available"
- "Initialize a new client RFP workspace in ./workspaces/acme-rfp"
- "Analyze the client RFP workspace in ./workspaces/acme-rfp"
- "Read the generated assumptions and refine the wording"
- "Review the slide pack and strengthen the solution positioning"

Main local commands

Check local extraction capability:

  .venv/bin/python -m rfp_architect doctor

Create a workspace:

  .venv/bin/python -m rfp_architect init-workspace ./workspaces/acme-rfp

Analyze a workspace:

  .venv/bin/python -m rfp_architect analyze ./workspaces/acme-rfp --title "Acme RFP"

On Windows PowerShell:

  .\.venv\Scripts\python.exe -m rfp_architect doctor
  .\.venv\Scripts\python.exe -m rfp_architect init-workspace .\workspaces\acme-rfp
  .\.venv\Scripts\python.exe -m rfp_architect analyze .\workspaces\acme-rfp --title "Acme RFP"

Workspace structure

  workspaces/<client>/
    inputs/
      raw/
      notes/
    working/
      extracted/
      normalized/
      evidence/
      requirements/
    outputs/
      diagrams/
      review/
    config/
      project.yaml

Outputs

- working/extracted/documents.json
- working/extracted/*.md
- working/extracted/*.json
- outputs/requirements.md
- outputs/assumptions.md
- outputs/slide-pack.md
- outputs/visual-plan.md
- outputs/coverage-matrix.md
- outputs/review/specialist-pass-sequence.md
- outputs/review/red-flags.md
- outputs/traceability.json
- outputs/diagrams/*.mmd

Assumptions format

Assumptions are intentionally simple:

1. Assumption: <statement>
   Reasoning: <why we are making this assumption>

Visual policy

Not every slide gets a diagram.
The toolkit decides per slide whether it should be:
- content only
- content + visual

Possible visuals include:
- architecture diagram
- integration diagram
- dependency map
- heat map
- roadmap
- landscape view

Current parsing behavior

- Docling is part of the standard installation and is required for the intended workstation setup.
- Native text extraction works for: txt, md, csv, json, yaml, html
- According to the current Docling documentation, Docling can read common office, document, spreadsheet, image, messaging, caption, and several publishing formats; this toolkit currently routes these workstation-relevant binary formats through Docling: pdf, docx, doc, pptx, ppt, odt, odp, xlsx, xls, ods, png, jpg, jpeg, tiff, bmp, webp, epub, eml, msg, vtt.
- For Docling conversions, the toolkit now stores both:
  - Markdown under working/extracted/*.md for human/agent reading
  - structured Docling JSON under working/extracted/*.json for downstream retrieval and richer review
- Sidecar text extraction remains available as a fallback for awkward files when a workstation-specific parsing issue appears, for example:
  - proposal.pdf.txt
  - pricing.xlsx.md
- If Docling is unavailable or fails on a file, the toolkit still logs that situation transparently instead of pretending the file was parsed
- The doctor command tells the user whether the local workstation is actually ready for binary document extraction

Install behavior

The installer creates a local .venv inside this folder and installs the toolkit there.
It installs only open-source Python dependencies.
Docling and Pillow are standard dependencies and are installed every time.

Repository guide

- AGENTS.md: operating instructions for VS Code coding/chat agents
- agents/: front-door and specialist agent personas
- .vscode/tasks.json: ready-made VS Code tasks for doctor, init, and analyze
- prompts/: reusable prompt starters for the front-door agent
- src/rfp_architect/: toolkit code
- tests/: automated checks
- examples/sample-client-rfp/: example input pack
- install.sh / install.ps1 / install.bat: local setup

Review sequence artifacts

- outputs/coverage-matrix.md: requirement-to-slide coverage status
- outputs/review/specialist-pass-sequence.md: enforced specialist review order
- outputs/review/red-flags.md: blockers and warnings before human review

Verification used for this scaffold

- Automated tests: 12 passing unit tests with unittest
- Verified commands:
  - local capability check
  - workspace initialization
  - local analysis pipeline
  - assumptions output
  - slide pack generation
  - visual selection behavior
  - sidecar text fallback
  - persisted extracted artifacts for downstream review
  - requirement coverage matrix generation
  - specialist pass sequence generation
  - red-flag report generation

Next logical upgrades

- richer Docling extraction pipeline
- OCR tuning for image-heavy packs
- stronger requirement classification
- optional PPTX generation
- richer visual renderers
- role-specific review modes
