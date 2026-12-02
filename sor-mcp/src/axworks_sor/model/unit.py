"""Unit — child of Capability; carries engineering surfaces + lane."""
from .. import enums
from ..errors import SorError
from ..types import LedgerEntry, Surfaces
from .work_item import WorkItem


class Unit(WorkItem):
    KIND = "unit"
    COLLECTION = "units"
    STATUSES = enums.UNIT_STATUS
    TRANSITIONS = enums.UNIT_TRANSITIONS
    INITIAL = "draft"
    ID_RE = enums.UNIT_ID_RE
    UPDATABLE = ("alias", "owner_persona", "lane", "surfaces", "target_repo")
    FREEZE_STATUSES = frozenset({"handed-off", "verified"})   # pin the spec a unit was advanced on

    @classmethod
    def create(cls, data: dict) -> "Unit":
        """Create from a JSON dict: {capability_id, alias, owner_persona, [lane, surfaces,…]}. Id auto-assigned."""
        data = dict(data or {})
        capability_id = data.get("capability_id")
        cap = cls.adapter().get("capabilities", capability_id) if capability_id else None
        if not cap:
            raise SorError(f"capability {capability_id!r} does not exist")
        if not data.get("alias"):
            raise SorError("alias is required")
        lane = data.get("lane", "business-change")
        if lane not in enums.LANE:
            raise SorError(f"invalid lane {lane!r}")
        if not data.get("owner_persona"):
            raise SorError("owner_persona is required")
        uid = data.get("id")
        if uid:                                           # explicit id (deterministic, idempotent)
            if not cls.ID_RE.match(uid) or not uid.startswith(f"{capability_id}-U"):
                raise SorError(f"unit id {uid!r} doesn't match capability {capability_id}")
            existing = cls.adapter().get(cls.COLLECTION, uid)
            if existing:
                return cls(existing)
        else:                                             # auto-assign next U-number
            siblings = [u["id"] for u in cls.adapter().list(cls.COLLECTION)
                        if u.get("capability_id") == capability_id]
            uid = enums.next_coded_id(capability_id, siblings, "U")
        item = cls({
            "id": uid, "type": cls.KIND, "project_id": cap["project_id"],
            "capability_id": capability_id, "alias": data["alias"], "status": cls.INITIAL,
            "surfaces": Surfaces.from_input(data.get("surfaces")).to_dict(), "lane": lane,
            "phase": data.get("phase", "eng-spec"), "target_repo": data.get("target_repo", {}),
            "change_id": None, "owner_persona": data["owner_persona"],
            "artifact_refs": [], "signals": [], "gate": None,
        })
        item.seed_tracker()
        item.save()
        item._log_created(data["owner_persona"])
        return item

    def _coerce(self, field: str, value):
        if field == "surfaces":
            return Surfaces.from_input(value).to_dict()
        return value

    # ---- execution on the unit: per-surface EngineeringStatus transitions ----
    def is_legal_surface_transition(self, surface: str, to: str) -> bool:
        frm = (self._data.get("surfaces") or {}).get(surface)
        if frm is None or frm == "n/a":         # surface not applicable to this unit
            return False
        if to not in enums.ENGINEERING_STATUS or to == "n/a" or frm == to:
            return False
        if to == "blocked":
            return frm != "blocked"
        if frm == "blocked":
            return True                         # resume from blocked to any real status
        return to in enums.ENGINEERING_TRANSITIONS.get(frm, set())

    def surface_transition(self, surface: str, to: str, by: str, note: str = "") -> dict:
        """Advance one engineering surface (api|ui). Appends a `surface:<surface>` ledger event;
        does NOT touch the unit's lifecycle status (they are decoupled)."""
        if surface not in enums.SURFACE:
            raise SorError(f"invalid surface {surface!r} (expected api|ui)")
        surfaces = dict(self._data.get("surfaces") or {})
        frm = surfaces.get(surface, "n/a")
        if frm == to:
            return {"id": self.id, "surface": surface, "status": to, "seq": None,
                    "note": "no-op (already in state)"}
        if not self.is_legal_surface_transition(surface, to):
            raise SorError(f"illegal surface:{surface} transition {frm} -> {to}")
        if not by:
            raise SorError("by is required")
        seq = self.adapter().append_ledger(self.id, LedgerEntry(
            to=to, by=by, frm=frm, prefix=f"surface:{surface}",
            note=note or f"surface:{surface} {frm} -> {to}").to_dict())
        surfaces[surface] = to
        self._data["surfaces"] = surfaces
        self.save()
        return {"id": self.id, "surface": surface, "status": to, "seq": seq}

    @classmethod
    def list_for_capability(cls, capability_id: str) -> list:
        return [cls(u) for u in cls.adapter().list(cls.COLLECTION)
                if u.get("capability_id") == capability_id]
