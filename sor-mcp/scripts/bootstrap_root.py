#!/usr/bin/env python3
"""Provision the root Project + Capability so Units can be created (unit-only workflow).

Idempotent. Reads config.yaml (cwd or AXWORKS_SOR_CONFIG). Run from the sor-mcp dir:

    .venv/bin/python scripts/bootstrap_root.py
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from axworks_sor.bootstrap import ensure_root
from axworks_sor.config import load_config
from axworks_sor.service import SorService
from axworks_sor.trackers import TrackerTemplates


def _make_adapter(cfg):
    if cfg.backend == "local":
        from axworks_sor.adapters.local import LocalAdapter
        return LocalAdapter(cfg.data_file, cfg.artifacts_dir)
    from axworks_sor.adapters.github import GitHubAdapter
    return GitHubAdapter(cfg)


def main():
    cfg = load_config()
    svc = SorService(_make_adapter(cfg), TrackerTemplates(cfg.trackers_dir))
    ids = ensure_root(svc)
    print(f"root ready — project {ids['project']}, capability {ids['capability']} "
          f"(create units with capability_id={ids['capability']})")


if __name__ == "__main__":
    main()
