# Corporate setup

## Goal

Make the toolkit work on every team member laptop without batch installers, without hidden setup, and without repo-driven machine changes.

## What IT or the repo owner must standardize first

On every team laptop:

- Python 3.10 or newer installed
- `py` or `python` available on PATH
- Docling Slim installed in that same Python environment
- VS Code installed
- the approved VS Code assistant extension installed

## Recommended installation commands

Windows PowerShell:

```powershell
py -3 -m pip install --upgrade docling-slim
```

macOS/Linux:

```bash
python3 -m pip install --upgrade docling-slim
```

## Team member workflow on each laptop

1. clone or download the repo
2. open the repo in VS Code
3. run the VS Code task `RFP Architect: Doctor`
4. run the VS Code task `RFP Architect: Init Workspace`
5. place client files into `workspaces/<client>/inputs/raw/`
6. use the `RFP Architect` agent

Optional analyst notes go into:

`workspaces/<client>/inputs/notes/`

## What this repo does not do

This repo does not:

- run `.bat` installers
- change PATH
- change the registry
- install global Python packages
- use system package managers

It only expects Python and Docling Slim to already exist on the laptop.
