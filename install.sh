#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$ROOT_DIR"

PYTHON_BIN="${PYTHON_BIN:-python3}"

if ! command -v "$PYTHON_BIN" >/dev/null 2>&1; then
  echo "Python not found: $PYTHON_BIN"
  exit 1
fi

"$PYTHON_BIN" -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip setuptools wheel
python -m pip install -e .

echo ""
echo "Installation complete."
echo "Environment: $ROOT_DIR/.venv"
echo ""
echo "Team workflow:"
echo "  1. close this window"
echo "  2. open this folder in VS Code"
echo "  3. use the RFP Architect agent"
echo "  4. ask it to run the doctor check"
echo ""
echo "If you want to test from terminal first:"
echo "  .venv/bin/python -m rfp_architect doctor"
