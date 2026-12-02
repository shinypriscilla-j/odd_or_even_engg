"""SoR service — a thin delegation layer over the WorkItem classes.

Dict-in / dict-out: create(type, data) and update(id, data) take a JSON dict; get(id) returns a dict.
Holds no domain logic — it forwards to Project/Capability/Unit/WorkItem.
"""
from .errors import SorError
from .model import WorkItem, Project, Capability, Unit
from .trackers import TrackerTemplates

_TYPES = {"project": Project, "capability": Capability, "unit": Unit}


class SorService:
    def __init__(self, adapter, templates=None):
        WorkItem.bind(adapter)
        WorkItem.bind_templates(templates or TrackerTemplates())

    # ---- generic dict-driven CRUD ----
    def create(self, type: str, data: dict) -> dict:
        cls = _TYPES.get(type)
        if not cls:
            raise SorError(f"unknown type {type!r} (expected project|capability|unit)")
        return cls.create(data).to_dict()

    def update(self, id: str, data: dict) -> dict:
        return WorkItem.update(id, data).to_dict()

    def get(self, id: str) -> dict:
        return WorkItem.load(id).to_dict()

    # ---- typed create wrappers (build a dict, delegate) ----
    def project_create(self, code, alias, owner):
        return self.create("project", {"id": code, "alias": alias, "owner": owner})

    def capability_create(self, project_id, alias, owner_persona):
        return self.create("capability",
                           {"project_id": project_id, "alias": alias, "owner_persona": owner_persona})

    def unit_create(self, capability_id, alias, surfaces, lane, owner_persona):
        return self.create("unit", {"capability_id": capability_id, "alias": alias,
                                     "surfaces": surfaces, "lane": lane, "owner_persona": owner_persona})

    # ---- lists ----
    def project_list(self):
        return [p.to_dict() for p in Project.list_all()]

    def capability_list(self, project_id):
        return [c.to_dict() for c in Capability.list_for_project(project_id)]

    def unit_list(self, capability_id):
        return [u.to_dict() for u in Unit.list_for_capability(capability_id)]

    # ---- status / ledger ----
    def status_get(self, id):
        return {"id": id, "status": WorkItem.load(id).status}

    def status_transition(self, id, to, by, note=""):
        return WorkItem.load(id).transition(to, by, note)

    def surface_transition(self, id, surface, to, by, note=""):
        item = WorkItem.load(id)
        if not isinstance(item, Unit):
            raise SorError("surfaces apply to units only")
        return item.surface_transition(surface, to, by, note)

    def ledger_read(self, id):
        return [e.to_dict() for e in WorkItem.load(id).ledger()]

    # ---- tracker (work-packages + activities; record-keeping only) ----
    def tracker_get(self, id):
        return {"id": id, "tracker": WorkItem.load(id).tracker()}

    def workpackage_update(self, id, work_package, state, by, note="", refs=None):
        return WorkItem.load(id).workpackage_update(work_package, state, by, note, refs)

    def activity_update(self, id, work_package, activity, state, by, note=""):
        return WorkItem.load(id).activity_update(work_package, activity, state, by, note)

    # ---- derived rollup over a project's capabilities ----
    def rollup_get(self, project_id):
        return Project.get(project_id).rollup()

    # ---- artifacts ----
    def artifact_put(self, workitem_id, type, content):
        return WorkItem.load(workitem_id).put_artifact(type, content)

    def artifact_get(self, workitem_id, type, ref=""):
        return WorkItem.load(workitem_id).get_artifact(type, ref)

    def artifact_list(self, workitem_id, prefix=""):
        return {"workitem_id": workitem_id,
                "artifacts": WorkItem.load(workitem_id).list_artifacts(prefix)}
