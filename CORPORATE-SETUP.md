# Corporate setup

## Goal

Make the toolkit work on every team member laptop without batch installers, without hidden setup, and without global machine changes.

## What IT or the repo owner must standardize first

On every team laptop:

- Python 3.10 or newer installed
- `py` or `python` available on PATH
- outbound access for Python package download
- permission for the user to create `.runtime/site` inside the repo folder
- VS Code installed
- the approved VS Code assistant extension installed

## Team member setup on each laptop

1. clone or download the repo
2. open the repo in VS Code
3. run the VS Code task `RFP Architect: Install Runtime`
4. run the VS Code task `RFP Architect: Doctor`
5. run the VS Code task `RFP Architect: Init Workspace`
6. place client files into `workspaces/<client>/inputs/raw/`
7. use the `RFP Architect` agent

Optional analyst notes go into:

`workspaces/<client>/inputs/notes/`

## What this setup does not do

It does not:

- run `.bat` installers
- change PATH
- change the registry
- install global Python packages
- use system package managers

It only:

- uses the Python already installed on the laptop
- installs Docling Slim and its dependency tree into `.runtime/site` inside the repo
- runs the toolkit from that repo-local runtime

## If the VS Code task fails

That means the laptop is still blocked at the Python or package-download level.
The fix is not another installer wrapper.
The fix is for IT to unblock the prerequisite that failed.
