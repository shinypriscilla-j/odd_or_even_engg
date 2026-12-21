"""Service/canon tests. Run with pytest, or directly: python tests/test_service.py"""
import os
import sys
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

try:  # pytest for the real runner; a tiny shim for standalone `python tests/test_service.py`
    import pytest  # type: ignore
except ImportError:  # pragma: no cover
    import contextlib

    class pytest:  # type: ignore  # noqa: N801
        @staticmethod
        @contextlib.contextmanager
        def raises(exc):
            try:
                yield
            except exc:
                return
            raise AssertionError(f"{getattr(exc, '__name__', exc)} not raised")

from axworks_sor.adapters.local import LocalAdapter  # noqa: E402
from axworks_sor.errors import SorError  # noqa: E402
from axworks_sor.service import SorService  # noqa: E402


def fresh_service():
    tmp = tempfile.mkdtemp(prefix="sor-test-")
    return SorService(LocalAdapter(os.path.join(tmp, "sor.json"), os.path.join(tmp, "artifacts")))


def test_project_and_capability_creation():
    svc = fresh_service()
    p = svc.project_create("AMS", "Agent Management System", "@kk")
    assert p["id"] == "AMS" and p["status"] == "active"
    c1 = svc.capability_create("AMS", "User Authentication", "BA")
    c2 = svc.capability_create("AMS", "Billing", "BA")
    assert c1["id"] == "AMS-C001" and c2["id"] == "AMS-C002"
    assert c1["project_id"] == "AMS" and c1["status"] == "draft"


def test_artifact_put_list_get_source_and_spec():
    svc = fresh_service()
    svc.project_create("AMS", "Agency Management", "@kk")
    # ingest the raw requirements package as project-scoped source artifacts
    svc.artifact_put("AMS", "source/AM-Business-Requirements.md", "# BR\nBR-1")
    svc.artifact_put("AMS", "source/agencymanagement-full-mockup.html", "<html>mock</html>")
    svc.artifact_put("AMS", "project.md", "# AMS")           # an authored spec artifact

    all_types = [a["type"] for a in svc.artifact_list("AMS")["artifacts"]]
    assert "project.md" in all_types and "source/AM-Business-Requirements.md" in all_types

    # prefix filter isolates the raw package from authored spec
    src = [a["type"] for a in svc.artifact_list("AMS", prefix="source/")["artifacts"]]
    assert src == ["source/AM-Business-Requirements.md", "source/agencymanagement-full-mockup.html"]
    assert "project.md" not in src

    got = svc.artifact_get("AMS", "source/AM-Business-Requirements.md")
    assert got["content"].startswith("# BR") and got["ref"]

    # re-put dedups by type (one ref per document, not a duplicate row)
    svc.artifact_put("AMS", "source/AM-Business-Requirements.md", "# BR\nBR-1\nBR-2")
    again = [a["type"] for a in svc.artifact_list("AMS", prefix="source/")["artifacts"]]
    assert again.count("source/AM-Business-Requirements.md") == 1


def test_project_create_is_idempotent():
    svc = fresh_service()
    a = svc.project_create("AMS", "x", "@kk")
    b = svc.project_create("AMS", "y", "@kk")
    assert a["id"] == b["id"] and b["alias"] == "x"  # first wins


def test_status_transition_and_ledger():
    svc = fresh_service()
    svc.project_create("AMS", "AMS", "@kk")
    svc.capability_create("AMS", "User Authentication", "BA")
    t = svc.status_transition("AMS-C001", "decomposed", "@ba", "split")
    assert t["status"] == "decomposed" and t["seq"] == 2
    entries = svc.ledger_read("AMS-C001")
    assert [e["to"] for e in entries] == ["draft", "decomposed"]


def test_illegal_transition_rejected():
    svc = fresh_service()
    svc.project_create("AMS", "AMS", "@kk")
    svc.capability_create("AMS", "Cap", "BA")
    with pytest.raises(SorError):
        svc.status_transition("AMS-C001", "accepted", "@ba")  # draft/decomposed -> accepted illegal


def test_transition_is_noop_when_same_state():
    svc = fresh_service()
    svc.project_create("AMS", "AMS", "@kk")
    svc.capability_create("AMS", "Cap", "BA")
    r = svc.status_transition("AMS-C001", "draft", "@ba")
    assert r["seq"] is None


def test_artifact_roundtrip():
    svc = fresh_service()
    svc.project_create("AMS", "AMS", "@kk")
    svc.capability_create("AMS", "Cap", "BA")
    ref = svc.artifact_put("AMS-C001", "capability.md", "# Cap\n...")["ref"]
    got = svc.artifact_get("AMS-C001", "capability.md")
    assert got["ref"] == ref and got["content"].startswith("# Cap")


def test_tracker_rollup():
    svc = fresh_service()
    svc.project_create("AMS", "AMS", "@kk")
    svc.capability_create("AMS", "A", "BA")
    svc.capability_create("AMS", "B", "BA")
    svc.status_transition("AMS-C001", "decomposed", "@ba")
    tr = svc.rollup_get("AMS")
    assert tr["total"] == 2 and tr["counts"] == {"decomposed": 1, "draft": 1}


def _unit_service():
    svc = fresh_service()
    svc.create("project", {"id": "AMS", "alias": "A", "owner": "@kk"})
    svc.create("capability", {"project_id": "AMS", "alias": "C", "owner_persona": "BA"})
    svc.create("unit", {"capability_id": "AMS-C001", "alias": "U", "owner_persona": "Architect",
                        "lane": "business-change", "surfaces": {"api": "not-started", "ui": "n/a"}})
    return svc


def test_tracker_seeded_from_spec_on_create():
    svc = _unit_service()
    u = svc.get("AMS-C001-U001")
    assert [w["id"] for w in u["tracker"]] == ["unit-spec"]
    acts = u["tracker"][0]["activities"]
    assert "architect-unit-design" in [a["name"] for a in acts]
    assert all(a["state"] == "pending" for a in acts)            # seeded pending, no rules attached


def test_workpackage_and_activity_update_record_keeping():
    svc = _unit_service()
    r = svc.workpackage_update("AMS-C001-U001", "unit-spec", "active", "@arch", refs=["design.md"])
    assert r["state"] == "active" and r["seq"] == 2
    svc.activity_update("AMS-C001-U001", "unit-spec", "architect-unit-design", "success", "@arch")
    svc.workpackage_update("AMS-C001-U001", "unit-spec", "custom-state", "@arch")  # free-form, no rules
    tr = svc.tracker_get("AMS-C001-U001")["tracker"]
    wp = next(w for w in tr if w["id"] == "unit-spec")
    assert wp["state"] == "custom-state" and wp["refs"] == ["design.md"]
    assert next(a for a in wp["activities"] if a["name"] == "architect-unit-design")["state"] == "success"
    with pytest.raises(SorError):                                 # unknown activity
        svc.activity_update("AMS-C001-U001", "unit-spec", "nope", "success", "@arch")
    with pytest.raises(SorError):                                 # state outside ACTIVITY_STATE
        svc.activity_update("AMS-C001-U001", "unit-spec", "architect-unit-design", "done", "@arch")
    prefixes = {e["prefix"] for e in svc.ledger_read("AMS-C001-U001")}
    assert {"workpackage:unit-spec", "activity:unit-spec"} <= prefixes


def test_unit_create_and_dispatch():
    svc = fresh_service()
    svc.project_create("AMS", "AMS", "@kk")
    svc.capability_create("AMS", "Auth", "BA")
    u = svc.unit_create("AMS-C001", "Login API",
                        {"api": "not-started", "ui": "n/a"}, "business-change", "Architect")
    assert u["id"] == "AMS-C001-U001" and u["project_id"] == "AMS"
    assert u["surfaces"] == {"api": "not-started", "ui": "n/a"}
    # read: generic get + unit_list
    assert svc.get("AMS-C001-U001")["alias"] == "Login API"
    assert [x["id"] for x in svc.unit_list("AMS-C001")] == ["AMS-C001-U001"]
    # WorkItem.load dispatches by id → unit lifecycle
    t = svc.status_transition("AMS-C001-U001", "framed", "@ba")
    assert t["status"] == "framed"


def test_workitem_oo_shape():
    from axworks_sor.model import Project, Capability, WorkItem
    svc = fresh_service()  # binds adapter
    assert Project.KIND == "project" and Capability.INITIAL == "draft"
    p = Project.create({"id": "AMS", "alias": "AMS", "owner": "@kk"})
    assert isinstance(p, WorkItem) and p.status == "active"
    assert p.is_legal_transition("paused") is True       # active -> paused
    assert p.is_legal_transition("active") is False       # no self-transition


def test_dict_create_update_get():
    svc = fresh_service()
    p = svc.create("project", {"id": "AMS", "alias": "Agent Mgmt", "owner": "@kk"})
    assert p["id"] == "AMS" and p["status"] == "active"
    c = svc.create("capability", {"project_id": "AMS", "alias": "Auth", "owner_persona": "BA"})
    assert c["id"] == "AMS-C001" and c["phase"] == "bss"
    u = svc.update("AMS-C001", {"alias": "Authentication"})   # dict update
    assert u["alias"] == "Authentication"
    assert svc.get("AMS-C001")["alias"] == "Authentication"   # get -> JSON
    with pytest.raises(SorError):                              # status not updatable
        svc.update("AMS-C001", {"status": "decomposed"})


def test_unit_update_coerces_surfaces():
    svc = fresh_service()
    svc.create("project", {"id": "AMS", "alias": "A", "owner": "@kk"})
    svc.create("capability", {"project_id": "AMS", "alias": "C", "owner_persona": "BA"})
    svc.create("unit", {"capability_id": "AMS-C001", "alias": "U", "owner_persona": "Architect",
                        "lane": "business-change", "surfaces": {"api": "not-started", "ui": "n/a"}})
    u = svc.update("AMS-C001-U001", {"surfaces": {"api": "in-progress", "ui": "n/a"}})
    assert u["surfaces"] == {"api": "in-progress", "ui": "n/a"}


def test_surface_transition():
    svc = fresh_service()
    svc.create("project", {"id": "AMS", "alias": "A", "owner": "@kk"})
    svc.create("capability", {"project_id": "AMS", "alias": "C", "owner_persona": "BA"})
    svc.create("unit", {"capability_id": "AMS-C001", "alias": "U", "owner_persona": "Architect",
                        "lane": "business-change", "surfaces": {"api": "not-started", "ui": "n/a"}})
    r = svc.surface_transition("AMS-C001-U001", "api", "in-progress", "@eng", "PR #431 opened")
    assert r["surface"] == "api" and r["status"] == "in-progress" and r["seq"] == 2
    assert svc.get("AMS-C001-U001")["surfaces"]["api"] == "in-progress"
    assert svc.get("AMS-C001-U001")["status"] == "draft"          # lifecycle status untouched
    with pytest.raises(SorError):                                  # n/a surface can't transition
        svc.surface_transition("AMS-C001-U001", "ui", "in-progress", "@eng")
    svc.surface_transition("AMS-C001-U001", "api", "verified", "@eng")
    with pytest.raises(SorError):                                  # verified -> not-started illegal
        svc.surface_transition("AMS-C001-U001", "api", "not-started", "@eng")
    entries = svc.ledger_read("AMS-C001-U001")
    assert any(e["prefix"] == "surface:api" for e in entries)     # execution recorded in the ledger


def test_artifact_refs_pinned_on_freeze():
    tmp = tempfile.mkdtemp(prefix="sor-test-")

    class PinAdapter(LocalAdapter):
        def current_spec_ref(self):
            return "cafe1234beef"

    svc = SorService(PinAdapter(os.path.join(tmp, "sor.json"), os.path.join(tmp, "art")))
    svc.create("project", {"id": "AMS", "alias": "A", "owner": "@kk"})
    svc.create("capability", {"project_id": "AMS", "alias": "C", "owner_persona": "BA"})
    svc.create("unit", {"capability_id": "AMS-C001", "alias": "U", "owner_persona": "Architect",
                        "lane": "business-change", "surfaces": {"api": "not-started", "ui": "n/a"}})
    # seed an unpinned document reference on the unit
    from axworks_sor.model import Unit
    u = Unit.load("AMS-C001-U001")
    u._data["artifact_refs"] = [{"workitem_id": "AMS-C001-U001", "type": "requirements.md",
                                 "name": "Requirements", "url": "https://x/requirements.md", "store": "git"}]
    u.save()
    for to in ["framed", "designed", "ready"]:          # pre-freeze: no pin yet
        svc.status_transition("AMS-C001-U001", to, "@ba")
    assert "ref" not in svc.get("AMS-C001-U001")["artifact_refs"][0]
    svc.status_transition("AMS-C001-U001", "handed-off", "@ba")   # freeze → pin
    assert svc.get("AMS-C001-U001")["artifact_refs"][0]["ref"] == "cafe1234beef"


if __name__ == "__main__":  # run without pytest
    import traceback
    fns = [v for k, v in sorted(globals().items()) if k.startswith("test_")]
    failed = 0
    for fn in fns:
        try:
            fn()
            print("PASS", fn.__name__)
        except BaseException:  # noqa: BLE001
            failed += 1
            print("FAIL", fn.__name__)
            traceback.print_exc()
    print(f"\n{len(fns) - failed}/{len(fns)} passed")
    sys.exit(1 if failed else 0)
