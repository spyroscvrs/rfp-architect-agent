#!/usr/bin/env bash
set -euo pipefail
ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PYTHON_BIN="${PYTHON_BIN:-python3}"
export PYTHONNOUSERSITE=1
export PYTHONPATH="$ROOT_DIR/.runtime/site:$ROOT_DIR/src"
exec "$PYTHON_BIN" -m rfp_architect "$@"
