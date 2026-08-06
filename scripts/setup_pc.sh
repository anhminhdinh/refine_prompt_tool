#!/usr/bin/env bash
set -euo pipefail
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

args=()
for arg in "$@"; do
  case "$arg" in
    --agent-stack-only) ;;
    *) args+=("$arg") ;;
  esac
done
exec "$SCRIPT_DIR/install_agent_stack.sh" "${args[@]}"
