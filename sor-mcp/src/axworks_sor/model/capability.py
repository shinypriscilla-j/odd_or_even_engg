"""Capability — child of Project; parent of Units."""
from .. import enums
from ..errors import SorError
from .work_item import WorkItem


class Capability(WorkItem):
    KIND = "capability"
    COLLECTION = "capabilities"
    STATUSES = enums.CAPABILITY_STATUS
    TRANSITIONS = enums.CAPABILITY_TRANSITIONS
    INITIAL = "draft"
    ID_RE = enums.CAP_ID_RE
    UPDATABLE = ("alias", "owner_persona", "outcome_refs")

    @classmethod
    def create(cls, data: dict) -> "Capability":
        """Create from a JSON dict: {project_id, alias, owner_persona, [outcome_refs,…]}. Id auto-assigned."""
        data = dict(data or {})
        project_id = data.get("project_id")
        if not project_id or not cls.adapter().get("projects", project_id):
            raise SorError(f"project {project_id!r} does not exist")
        if not data.get("alias"):
            raise SorError("alias is required")
        if not data.get("owner_persona"):
            raise SorError("owner_persona is required")
        cid = data.get("id")
        if cid:                                           # explicit id (deterministic, idempotent)
            if not cls.ID_RE.match(cid) or not cid.startswith(f"{project_id}-C"):
                raise SorError(f"capability id {cid!r} doesn't match project {project_id}")
            existing = cls.adapter().get(cls.COLLECTION, cid)
            if existing:
                return cls(existing)
        else:                                             # auto-assign next C-number
            siblings = [c["id"] for c in cls.adapter().list(cls.COLLECTION)
                        if c.get("project_id") == project_id]
            cid = enums.next_coded_id(project_id, siblings, "C")
        item = cls({
            "id": cid, "type": cls.KIND, "project_id": project_id, "alias": data["alias"],
            "status": cls.INITIAL, "phase": data.get("phase", "bss"),
            "owner_persona": data["owner_persona"],
            "outcome_refs": data.get("outcome_refs", []),
            "artifact_refs": data.get("artifact_refs", []), "signals": [], "gate": None,
        })
        item.seed_tracker()
        item.save()
        item._log_created(data["owner_persona"])
        return item

    @classmethod
    def list_for_project(cls, project_id: str) -> list:
        return [cls(c) for c in cls.adapter().list(cls.COLLECTION)
                if c.get("project_id") == project_id]
