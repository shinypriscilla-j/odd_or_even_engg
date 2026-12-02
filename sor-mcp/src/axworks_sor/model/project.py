"""Project — the root work item."""
from .. import enums
from ..errors import SorError
from .work_item import WorkItem


class Project(WorkItem):
    KIND = "project"
    COLLECTION = "projects"
    STATUSES = enums.PROJECT_STATUS
    TRANSITIONS = enums.PROJECT_TRANSITIONS
    INITIAL = "active"
    ID_RE = enums.PROJECT_ID_RE
    UPDATABLE = ("alias", "owner")

    @classmethod
    def create(cls, data: dict) -> "Project":
        """Create from a JSON dict: {id|code, alias, owner}. Idempotent on id."""
        data = dict(data or {})
        code = data.get("id") or data.get("code")
        if not code or not cls.ID_RE.match(code):
            raise SorError(f"invalid project code {code!r} (expected e.g. AMS)")
        if not data.get("alias"):
            raise SorError("alias is required")
        if not data.get("owner"):
            raise SorError("owner is required")
        existing = cls.adapter().get(cls.COLLECTION, code)
        if existing:
            return cls(existing)  # idempotent
        item = cls({"id": code, "type": cls.KIND, "alias": data["alias"],
                    "status": cls.INITIAL, "owner": data["owner"],
                    "artifact_refs": data.get("artifact_refs", [])})
        item.seed_tracker()
        item.save()
        item._log_created(data["owner"])
        return item

    def rollup(self) -> dict:
        """Derived status rollup over the project's capabilities (distinct from a work item's tracker)."""
        caps = [c for c in self.adapter().list("capabilities")
                if c.get("project_id") == self.id]
        counts: dict = {}
        for c in caps:
            counts[c["status"]] = counts.get(c["status"], 0) + 1
        return {
            "project": {"id": self.id, "alias": self.alias, "status": self.status},
            "capabilities": [{"id": c["id"], "alias": c["alias"], "status": c["status"]} for c in caps],
            "counts": counts,
            "total": len(caps),
        }
