"""Field projection — surface a work item's scalar fields as GitHub-native metadata.

Strategy pattern so the surface can change without touching the adapter or the model:
  - LabelProjector (now)       : scalars -> labels  (status:draft, phase:bss, owner:BA, lane:…)
  - ProjectsV2Projector (later): scalars -> Projects v2 single-select fields (needs a board + `project` scope)

The issue body's `sor:data` block stays the **source of truth**; projection is strictly one-way
(record -> GitHub metadata). To switch surfaces, pass a different projector to GitHubAdapter.
"""
from abc import ABC, abstractmethod


def _names(labels) -> list:
    return [l["name"] if isinstance(l, dict) else l for l in (labels or [])]


class FieldProjector(ABC):
    @abstractmethod
    def reconcile_labels(self, current_labels, record) -> list:
        """Return the full label-name list to set on the issue (preserving non-managed labels)."""

    def on_put(self, adapter, issue_number: int, record: dict) -> None:
        """Optional extra projection after the issue write (e.g. GraphQL field sets). Default: nothing."""
        return None


class LabelProjector(FieldProjector):
    """Project scalar enum fields as `prefix:value` labels. No board / no extra scope needed."""

    FIELD_PREFIX = {"status": "status", "phase": "phase", "owner_persona": "owner", "lane": "lane"}
    SURFACE_PREFIX = {"api": "surface-api", "ui": "surface-ui"}

    def _managed_prefixes(self) -> list:
        return [p + ":" for p in (*self.FIELD_PREFIX.values(), *self.SURFACE_PREFIX.values())]

    def desired(self, record: dict) -> list:
        out = []
        for field, prefix in self.FIELD_PREFIX.items():
            v = record.get(field)
            if isinstance(v, str) and v:
                out.append(f"{prefix}:{v}")
        for key, prefix in self.SURFACE_PREFIX.items():
            v = (record.get("surfaces") or {}).get(key)
            if isinstance(v, str) and v and v != "n/a":   # don't label non-applicable surfaces
                out.append(f"{prefix}:{v}")
        return out

    def reconcile_labels(self, current_labels, record) -> list:
        managed = self._managed_prefixes()
        keep = [n for n in _names(current_labels) if not any(n.startswith(p) for p in managed)]
        return keep + [d for d in self.desired(record) if d not in keep]


class ProjectsV2Projector(FieldProjector):
    """Future: project scalars to Projects v2 single-select fields. Needs a board + `project` scope."""

    def reconcile_labels(self, current_labels, record) -> list:
        return _names(current_labels)   # Projects v2 doesn't use labels — leave them as-is

    def on_put(self, adapter, issue_number: int, record: dict) -> None:
        adapter._best_effort_status(record["id"], record.get("status"))   # (extend to phase/owner/lane later)
