"""Tracker templates — the standard work-package + activity list per work-item type (the
**specification**), bundled with the SoR.

Encapsulated in the server (not in a consumer's `.claude/`): the SoR owns the template, and consumers
only ever see the *seeded* tracker (the **actual** instance) via the MCP tools — never the template.

  - **Bundled defaults** live in `tracker_templates/*.json` (this package) = the specification.
  - An optional **`trackers_dir`** (config.yaml) overrides them per type; missing files fall back to
    bundled. JSON always; YAML too if PyYAML is importable.

Deliberately **rule-free** for now: the template is just the list of work-packages and their activities.
The SoR only **records** state the orchestrator sets (no gates, no legal-transition checks). Rules can be
added later as the model matures. Seeding is **snapshot-on-create**: template edits affect only new items;
existing trackers are unchanged (restart to pick up edits).
"""
import json
import os

_BUNDLED = os.path.join(os.path.dirname(__file__), "tracker_templates")


def _read(path):
    with open(path, encoding="utf-8") as f:
        if path.endswith((".yaml", ".yml")):
            import yaml  # optional; only needed for YAML overrides
            return yaml.safe_load(f)
        return json.load(f)


class TrackerTemplates:
    def __init__(self, override_dir: str | None = None):
        self.override_dir = override_dir

    def _find(self, base: str):
        for d in (self.override_dir, _BUNDLED):
            if not d:
                continue
            for ext in (".json", ".yaml", ".yml"):
                p = os.path.join(d, base + ext)
                if os.path.exists(p):
                    return _read(p)
        return None

    def for_type(self, type: str) -> list:
        """The work-package template (specification) for a type, else []."""
        tpl = self._find(type)
        return tpl.get("work_packages", []) if tpl else []

    def seed(self, record: dict) -> list:
        """Instantiate the actual tracker for a new record: the work-packages + activities, all `pending`."""
        out = []
        for wp in self.for_type(record.get("type")):
            out.append({
                "id": wp["id"], "name": wp.get("name", wp["id"]), "state": "pending",
                "activities": [{"name": a, "state": "pending"} for a in wp.get("activities", [])],
            })
        return out
