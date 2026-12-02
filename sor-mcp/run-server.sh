#!/bin/sh
# Self-locating launcher for the axworks-sor MCP server. Claude Code starts project MCP servers
# from the project root (axworks3/), so resolve everything from this script's own folder.
here=$(CDPATH= cd "$(dirname "$0")" && pwd)
cd "$here" || exit 1
export PYTHONPATH="$here/src"
export AXWORKS_SOR_CONFIG="$here/config.yaml"
exec "$here/.venv/bin/python" -m axworks_sor.server
