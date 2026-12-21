"""Offline tests for the GitHub adapter's pure mapping (no token / no network)."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from axworks_sor.adapters import Adapter, GitHubAdapter  # noqa: E402
from axworks_sor.adapters.github import render_body, parse_body, id_path  # noqa: E402
from axworks_sor.adapters.github_client import GitHubClient, GitHubError  # noqa: E402


class _Cfg:  # minimal stand-in for Config
    github_token = "ghs_dummy"
    github_owner = "acme"
    github_project_id = "PVT_x"
    tracker_repo = "tracker"
    spec_repo = "specs"


def test_id_path():
    assert id_path("AMS") == "AMS"
    assert id_path("AMS-C001") == "AMS/C001"
    assert id_path("AMS-C001-U001") == "AMS/C001/U001"


def test_render_parse_roundtrip():
    record = {"id": "AMS-C001", "type": "capability", "project_id": "AMS",
              "alias": "User Authentication", "status": "decomposed", "owner_persona": "BA"}
    ledger = [
        {"seq": 1, "date": "2026-10-18", "from": None, "to": "draft", "by": "BA",
         "change": None, "prefix": "status", "note": "created — User Authentication"},
        {"seq": 2, "date": "2026-10-18", "from": "draft", "to": "decomposed", "by": "@ba",
         "change": None, "prefix": "status", "note": "split"},
    ]
    body = render_body(record, ledger)
    assert "## State Log" in body and "| 2 |" in body and "| — |" in body  # None -> em dash
    r2, l2 = parse_body(body)
    assert r2 == record and l2 == ledger  # lossless


def test_parse_body_absent():
    assert parse_body("just a plain issue body") == (None, [])


def test_client_requires_token():
    try:
        GitHubClient("")
        raise AssertionError("expected GitHubError")
    except GitHubError:
        pass


def test_adapter_is_an_adapter_and_offline_construct():
    a = GitHubAdapter(_Cfg())
    assert isinstance(a, Adapter)
    assert a._tracker == "acme/tracker" and a._spec == "acme/specs"  # owner/name resolution


if __name__ == "__main__":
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
