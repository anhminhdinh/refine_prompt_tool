#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)"
PYTHON=""

if command -v python3 >/dev/null 2>&1; then
  PYTHON="$(command -v python3)"
elif command -v python >/dev/null 2>&1; then
  PYTHON="$(command -v python)"
fi

if [ -z "$PYTHON" ]; then
  printf '%s\n' 'python3/python not found on PATH' >&2
  exit 1
fi

exec "$PYTHON" "$SCRIPT_DIR/refine_prompt_gate.py" "$@"
