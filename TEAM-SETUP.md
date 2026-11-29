# Team setup

## What each team member needs

- Python 3.10 or newer
- `python` or `py` available on PATH
- internet access to download Python packages
- VS Code
- the team’s chosen VS Code chat or coding assistant extension

## Start here

1. download or clone the repo
2. open the repo folder in VS Code
3. run the VS Code task `RFP Architect: Install Runtime`
4. run the VS Code task `RFP Architect: Init Workspace`
5. put the client RFP files into `workspaces/<client>/inputs/raw/`
6. use the `RFP Architect` agent

Optional notes go into:

`workspaces/<client>/inputs/notes/`

## First message to the agent

`Initialize a workspace, tell me where to put the files, then analyze them.`

## If you prefer terminal commands

Windows PowerShell:

```powershell
$env:PYTHONNOUSERSITE="1"
$env:PYTHONPATH="$PWD\.runtime\site;$PWD\src"
py -3 -m pip install --isolated --disable-pip-version-check --no-cache-dir --upgrade --target .runtime\site -r requirements-runtime.txt
py -3 -m rfp_architect init-workspace .\workspaces\acme-rfp
```

macOS/Linux:

```bash
export PYTHONNOUSERSITE=1
export PYTHONPATH="$PWD/.runtime/site:$PWD/src"
python3 -m pip install --isolated --disable-pip-version-check --no-cache-dir --upgrade --target .runtime/site -r requirements-runtime.txt
python3 -m rfp_architect init-workspace ./workspaces/acme-rfp
```
