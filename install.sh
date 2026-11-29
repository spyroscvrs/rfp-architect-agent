#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$ROOT_DIR"
export PYTHONNOUSERSITE=1
export PIP_DISABLE_PIP_VERSION_CHECK=1
export PIP_NO_CACHE_DIR=1

PYTHON_BIN="${PYTHON_BIN:-python3}"

if ! command -v "$PYTHON_BIN" >/dev/null 2>&1; then
  echo "Python not found: $PYTHON_BIN"
  exit 1
fi

mkdir -p .runtime/site
"$PYTHON_BIN" -m pip install --isolated --disable-pip-version-check --no-cache-dir --upgrade --target .runtime/site -r requirements-runtime.txt

echo ""
echo "Installation complete."
echo "Runtime dependency folder: $ROOT_DIR/.runtime/site"
echo "Runtime dependency profile: docling only"
echo ""
echo "What team members need in advance:"
echo "  - Python 3.10+"
echo "  - internet access for Python package download"
echo "  - VS Code and the chosen chat extension"
echo ""
echo "Where to place client files:"
echo "  workspaces/<client>/inputs/raw"
echo "Optional analyst notes:"
echo "  workspaces/<client>/inputs/notes"
echo ""
echo "Run commands with:"
echo "  ./rfp-architect.sh doctor"
echo "  ./rfp-architect.sh init-workspace ./workspaces/acme-rfp"
echo "  ./rfp-architect.sh analyze ./workspaces/acme-rfp --title \"Acme RFP\""
