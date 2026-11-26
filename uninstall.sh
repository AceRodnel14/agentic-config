#!/usr/bin/env bash
# Uninstall the user-scoped agentic-config setup for one tool.
set -eu

usage() {
  echo "usage: uninstall.sh claude|kiro|antigravity|codex" >&2
  exit 2
}

[ $# -eq 1 ] || usage
case $1 in
  claude | kiro | antigravity | codex) ;;
  *) usage ;;
esac

command -v python3 >/dev/null 2>&1 || {
  echo "uninstall.sh: python3 is required" >&2
  exit 1
}
repo=$(cd "$(dirname "$0")" && pwd -P)
exec python3 -I "$repo/scripts/manage_install.py" uninstall "$1" "$repo"
