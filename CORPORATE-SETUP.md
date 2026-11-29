# Corporate setup

## Recommended model

If your team uses locked-down corporate laptops, do not ask every user to install the runtime locally.

Recommended approach:

1. prepare one approved runtime host or shared workstation
2. install Python 3.10+ there
3. clone this repo there
4. install the repo-local runtime dependencies there once
5. let team members access that prepared repo through VS Code
6. let team members place client files into `workspaces/<client>/inputs/raw/`
7. let team members work through the `RFP Architect` agent

This is the cleanest way to avoid batch files, local installer friction, and per-laptop Python setup issues.

## One-time admin preparation

Windows PowerShell:

```powershell
$env:PYTHONNOUSERSITE="1"
$env:PYTHONPATH="$PWD\.runtime\site;$PWD\src"
py -3 -m pip install --isolated --disable-pip-version-check --no-cache-dir --upgrade --target .runtime\site -r requirements-runtime.txt
py -3 -m rfp_architect doctor
```

macOS/Linux:

```bash
export PYTHONNOUSERSITE=1
export PYTHONPATH="$PWD/.runtime/site:$PWD/src"
python3 -m pip install --isolated --disable-pip-version-check --no-cache-dir --upgrade --target .runtime/site -r requirements-runtime.txt
python3 -m rfp_architect doctor
```

## Team member workflow after admin setup

1. open the prepared repo in VS Code
2. run the task `RFP Architect: Init Workspace`
3. put client files into `workspaces/<client>/inputs/raw/`
4. optionally put analyst notes into `workspaces/<client>/inputs/notes/`
5. run the task `RFP Architect: Analyze Workspace`
6. refine outputs through the `RFP Architect` agent

## Important boundary

On team laptops, this model does not require:

- batch installers
- PowerShell install scripts
- global Python package installs
- PATH changes
- registry changes
- system package manager usage

It does still require:

- VS Code
- the chosen VS Code assistant extension
- access to the prepared runtime host or prepared repo
