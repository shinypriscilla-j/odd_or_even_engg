"""WorkItem — the base of the Project → Capability → Unit hierarchy.

It owns the shared CRUD, status-transition, state_log and artifact logic, and **hides the
adapter** (local / GitHub) behind `self.adapter()`. Subclasses declare their metadata
(KIND, COLLECTION, STATUSES, TRANSITIONS, INITIAL, ID_RE) and their own `create(...)`.
The service just delegates to these classes.
"""
from .. import enums, trackers
from ..adapters.base import Adapter
from ..errors import SorError
from ..types import LedgerEntry


class WorkItem:
    # --- metadata: overridden by each subclass ---
    KIND: str = ""
    COLLECTION: str = ""
    STATUSES: list = []
    TRANSITIONS: dict = {}
    INITIAL: str = ""
    ID_RE = None
    UPDATABLE: tuple = ()        # fields `update()` may change (never id/type/status/parent)
    FREEZE_STATUSES: frozenset = frozenset()   # on reaching one, pin artifact_refs to the current spec ref

    _adapter: Adapter | None = None     # bound once at bootstrap
    _registry: list = []                # [Project, Capability, Unit] — set in model/__init__
    _templates = None                   # TrackerTemplates (bound at bootstrap; default = bundled)

    def __init__(self, data: dict):
        self._data = data

    # ---- adapter binding (abstracts the backend from the service) ----
    @classmethod
    def bind(cls, adapter: Adapter) -> None:
        WorkItem._adapter = adapter

    @classmethod
    def adapter(cls) -> Adapter:
        if WorkItem._adapter is None:
            raise RuntimeError("no adapter bound — call WorkItem.bind(adapter) first")
        return WorkItem._adapter

    @classmethod
    def bind_templates(cls, templates) -> None:
        WorkItem._templates = templates

    @classmethod
    def templates(cls):
        if WorkItem._templates is None:
            WorkItem._templates = trackers.TrackerTemplates()   # bundled defaults
        return WorkItem._templates

    def seed_tracker(self) -> "WorkItem":
        """Instantiate this record's `tracker` from the type's standard spec (snapshot at create)."""
        self._data["tracker"] = type(self).templates().seed(self._data)
        return self

    # ---- identity / fields ----
    @property
    def id(self) -> str:
        return self._data["id"]

    @property
    def status(self) -> str:
        return self._data["status"]

    @property
    def alias(self) -> str:
        return self._data.get("alias", "")

    def to_dict(self) -> dict:
        return dict(self._data)

    # ---- read ----
    @classmethod
    def get(cls, id: str) -> "WorkItem":
        data = cls.adapter().get(cls.COLLECTION, id)
        if not data:
            raise SorError(f"{cls.KIND} {id!r} not found")
        return cls(data)

    @classmethod
    def list_all(cls) -> list:
        return [cls(d) for d in cls.adapter().list(cls.COLLECTION)]

    @classmethod
    def load(cls, id: str) -> "WorkItem":
        """Load any work item by id, dispatching to the right subclass."""
        for sub in WorkItem._registry:
            if sub.ID_RE and sub.ID_RE.match(id):
                return sub.get(id)
        raise SorError(f"not a valid work-item id: {id!r}")

    # ---- write ----
    def save(self) -> "WorkItem":
        self.adapter().put(self.COLLECTION, self._data)
        return self

    def _log_created(self, by: str) -> None:
        self.adapter().append_ledger(
            self.id, LedgerEntry(to=self.status, by=by, frm=None,
                                 note=f"created — {self.alias}").to_dict())

    # ---- update (JSON dict in; status is NOT updatable — use a transition) ----
    def _coerce(self, field: str, value):
        """Hook for subclasses to normalize an updated field (e.g. a Unit's surfaces)."""
        return value

    @classmethod
    def update(cls, id: str, data: dict) -> "WorkItem":
        item = cls.load(id)                       # dispatch to the right subclass by id
        data = dict(data or {})
        if "status" in data:
            raise SorError("status is changed via status_transition, not update")
        for field in type(item).UPDATABLE:
            if field in data:
                item._data[field] = item._coerce(field, data[field])
        item.save()
        return item

    # ---- status transitions (common to all subclasses) ----
    def is_legal_transition(self, to: str) -> bool:
        frm = self.status
        if to not in self.STATUSES or frm == to:
            return False
        if "withdrawn" in self.STATUSES and to == "withdrawn":
            return frm != "withdrawn"
        if "blocked" in self.STATUSES and to == "blocked":
            return frm not in ("blocked", "withdrawn")
        if frm == "blocked":
            return to != "withdrawn"
        return to in self.TRANSITIONS.get(frm, set())

    def transition(self, to: str, by: str, note: str = "") -> dict:
        frm = self.status
        if frm == to:
            return {"id": self.id, "status": to, "seq": None, "note": "no-op (already in state)"}
        if not self.is_legal_transition(to):
            raise SorError(f"illegal {self.KIND} transition {frm} -> {to}")
        if not by:
            raise SorError("by is required")
        seq = self.adapter().append_ledger(
            self.id, LedgerEntry(to=to, by=by, frm=frm, note=note or f"{frm} -> {to}").to_dict())
        self._data["status"] = to            # Status field = last state_log entry
        if to in self.FREEZE_STATUSES:       # freeze the spec version this item was advanced on
            self._pin_artifacts()
        self.save()
        return {"id": self.id, "status": to, "seq": seq}

    def _pin_artifacts(self) -> None:
        """Stamp each artifact_ref with the current spec ref (the adapter-defined pin). No-op if none."""
        refs = self._data.get("artifact_refs") or []
        if not refs:
            return
        ref = self.adapter().current_spec_ref()
        if not ref:
            return
        for a in refs:
            if isinstance(a, dict):
                a["ref"] = ref

    def ledger(self) -> list:
        return [LedgerEntry.from_dict(e) for e in self.adapter().read_ledger(self.id)]

    # ---- tracker: work-packages + activities (seeded from the spec; record-keeping only) ----
    # The SoR records whatever state the orchestrator sets — no gates, no legal-transition rules
    # (those live with the orchestrator for now; rules can be added to the SoR later).
    def tracker(self) -> list:
        return list(self._data.get("tracker") or [])

    def _work_package(self, wp_id: str) -> dict:
        wp = next((w for w in (self._data.get("tracker") or []) if w.get("id") == wp_id), None)
        if not wp:
            raise SorError(f"no work-package {wp_id!r} on {self.id}")
        return wp

    def workpackage_update(self, wp_id: str, state: str, by: str, note: str = "", refs=None) -> dict:
        """Record a work-package's state (any value — the orchestrator decides). Logs a
        `workpackage:<id>` ledger event; may attach `refs`."""
        if not by:
            raise SorError("by is required")
        wp = self._work_package(wp_id)
        frm = wp.get("state")
        wp["state"] = state
        if refs is not None:
            wp["refs"] = refs
        seq = self.adapter().append_ledger(self.id, LedgerEntry(
            to=state, by=by, frm=frm, prefix=f"workpackage:{wp_id}",
            note=note or f"workpackage:{wp_id} {frm} -> {state}").to_dict())
        self.save()
        return {"id": self.id, "work_package": wp_id, "state": state, "seq": seq}

    def activity_update(self, wp_id: str, activity: str, state: str, by: str, note: str = "") -> dict:
        """Record an activity's state within a work-package (one of enums.ACTIVITY_STATE).
        Logs an `activity:<wp>` ledger event."""
        if not by:
            raise SorError("by is required")
        if state not in enums.ACTIVITY_STATE:
            raise SorError(f"invalid activity state {state!r} "
                           f"(expected {'|'.join(enums.ACTIVITY_STATE)})")
        wp = self._work_package(wp_id)
        act = next((a for a in wp.get("activities", []) if a.get("name") == activity), None)
        if not act:
            raise SorError(f"no activity {activity!r} in work-package {wp_id!r} of {self.id}")
        frm = act.get("state")
        act["state"] = state
        seq = self.adapter().append_ledger(self.id, LedgerEntry(
            to=state, by=by, frm=frm, prefix=f"activity:{wp_id}",
            note=note or f"activity:{wp_id}/{activity} {frm} -> {state}").to_dict())
        self.save()
        return {"id": self.id, "work_package": wp_id, "activity": activity, "state": state, "seq": seq}

    # ---- artifacts (spec only) ----
    def put_artifact(self, type: str, content: str) -> dict:
        info = self.adapter().put_artifact(self.id, type, content)
        # Record the artifact ON the work item so the issue carries it as the durable record
        # (the renderer's Artifacts section reads artifact_refs). Dedup by type: re-putting an
        # artifact updates its reference, never duplicates. The pin (`ref`) is stamped on freeze
        # by _pin_artifacts; until then the live `url` is the reference of record.
        entry = {"workitem_id": self.id, "type": type,
                 "name": info.get("name") or type,
                 "url": info.get("url", ""), "store": info.get("store", "")}
        refs = self._data.setdefault("artifact_refs", [])
        refs[:] = [r for r in refs if r.get("type") != type] + [entry]
        self.save()
        return {**entry, "ref": info.get("ref", "")}

    def get_artifact(self, type: str, ref: str = "") -> dict:
        got = self.adapter().get_artifact(self.id, type, ref)
        if got is None:
            raise SorError(f"artifact {type} for {self.id} not found")
        return {"workitem_id": self.id, "type": type, **got}

    def list_artifacts(self, prefix: str = "") -> list:
        """Enumerate every artifact recorded on this work item (the durable `artifact_refs`),
        each `{type, name, url, store, ref}`. `prefix` filters by `type` (e.g. "source/" for the
        raw requirements package). Backend-agnostic — reads the record, not the store."""
        refs = self._data.get("artifact_refs", [])
        return [r for r in refs if not prefix or (r.get("type") or "").startswith(prefix)]
