#!/usr/bin/env python3
"""One-command setup for the axworks-sor MCP server (macOS / Linux / Windows). Stdlib only.

    macOS / Linux:  python3 sor-mcp/configure.py
    Windows:        py sor-mcp\\configure.py

Idempotent: 1) check Python ≥ 3.10  2) create sor-mcp/.venv + install  3) run offline tests
4) write sor-mcp/config.yaml (local backend)  5) write ../.mcp.json (merging, not clobbering).
Adapted from axworks2/sor-mcp/configure.py.
"""
from __future__ import annotations

import argparse
import json
import os
import platform
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent            # .../axworks3/sor-mcp
ROOT = HERE.parent                                 # .../axworks3
IS_WINDOWS = os.name == "nt"
VENV_DIR = HERE / ".venv"
VENV_PY = VENV_DIR / ("Scripts/python.exe" if IS_WINDOWS else "bin/python")
CONFIG = HERE / "config.yaml"
MCP_JSON = ROOT / ".mcp.json"
SERVER = "axworks-sor"


def step(n, msg):
    print(f"\n[{n}/6] {msg}")


def die(msg):
    print(f"\nERROR: {msg}", file=sys.stderr)
    sys.exit(1)


def run(cmd, **kw):
    return subprocess.run(cmd, check=True, **kw)


def main():
    p = argparse.ArgumentParser(description="Configure the axworks-sor MCP server.")
    p.add_argument("--force", action="store_true", help="overwrite an existing config.yaml")
    p.add_argument("--no-install", action="store_true", help="skip pip install + tests")
    a = p.parse_args()

    step(1, "Checking Python")
    if sys.version_info < (3, 10):
        die(f"Python 3.10+ required; this is {platform.python_version()}.")
    print(f"OK — Python {platform.python_version()} on {platform.system()}")

    step(2, "Creating the virtualenv + installing dependencies")
    if not VENV_PY.exists():
        run([sys.executable, "-m", "venv", str(VENV_DIR)])
    if a.no_install:
        print("skipped (--no-install)")
    else:
        run([str(VENV_PY), "-m", "pip", "install", "-q", "--upgrade", "pip"])
        run([str(VENV_PY), "-m", "pip", "install", "-q", "-e", ".[dev]"], cwd=str(HERE))
        print(f"OK — {VENV_DIR}")

    step(3, "Offline tests (boot check)")
    if a.no_install:
        print("skipped (--no-install)")
    else:
        for t in ("tests/test_service.py", "tests/test_github_mapping.py", "tests/test_projection.py"):
            try:
                run([str(VENV_PY), t], cwd=str(HERE),
                    env={**os.environ, "PYTHONPATH": str(HERE / "src")})
            except subprocess.CalledProcessError:
                die(f"offline tests failed ({t}) — see the traceback above.")

    step(4, "config.yaml")
    if CONFIG.exists() and not a.force:
        print("kept the existing config.yaml (use --force to overwrite)")
    else:
        CONFIG.write_text((HERE / "config.example.yaml").read_text(encoding="utf-8"), encoding="utf-8")
        print("OK — local backend; record + artifacts in sor-mcp/sor-data/")

    step(5, "Provisioning the root Project + Capability (unit-only workflow)")
    if a.no_install:
        print("skipped (--no-install)")
    else:
        try:
            run([str(VENV_PY), "scripts/bootstrap_root.py"], cwd=str(HERE),
                env={**os.environ, "PYTHONPATH": str(HERE / "src")})
        except subprocess.CalledProcessError:
            die("root provisioning failed — see the traceback above.")

    step(6, f"Registering '{SERVER}' in {MCP_JSON.name}")
    cfg = {}
    if MCP_JSON.exists():
        try:
            cfg = json.loads(MCP_JSON.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            die(f"{MCP_JSON} is not valid JSON — fix or delete it and re-run.")
    server = ({"command": "cmd", "args": ["/c", "sor-mcp\\run-server.cmd"]} if IS_WINDOWS
              else {"command": "sh", "args": ["sor-mcp/run-server.sh"]})
    server["env"] = {"GITHUB_TOKEN": "${GITHUB_TOKEN}"}   # used only by the github backend; inert for local
    cfg.setdefault("mcpServers", {})[SERVER] = server
    MCP_JSON.write_text(json.dumps(cfg, indent=2) + "\n", encoding="utf-8")
    print(f"OK — {MCP_JSON}")

    print("\nDone. Open Claude Code on axworks3/ (run `claude` from that folder), approve the")
    print("'axworks-sor' project server when asked, then try: “list units” (unit_list AXW-C001).")
    smoke = r".venv\Scripts\python.exe" if IS_WINDOWS else ".venv/bin/python"
    print(f"Scripted check:  cd sor-mcp && {smoke} tests/mcp_client_smoke.py")


if __name__ == "__main__":
    main()
