"""AIDLC SoR — local MCP server (stdio). PoC scope: Project + Capability.

Run:  axworks-sor            (console script, after `pip install -e .`)
  or: python -m axworks_sor.server
Config: ./config.yaml (or AXWORKS_SOR_CONFIG). Tools are the SoR services (see specifications/).
"""
from mcp.server.fastmcp import FastMCP

from .config import load_config
from .adapters.local import LocalAdapter
from .adapters.github import GitHubAdapter
from .errors import SorError
from .service import SorService
from .trackers import TrackerTemplates


def _make_adapter(cfg):
    if cfg.backend == "local":
        return LocalAdapter(cfg.data_file, cfg.artifacts_dir)
    if cfg.backend == "github":
        return GitHubAdapter(cfg)
    raise RuntimeError(f"unknown backend {cfg.backend!r} (expected 'local' or 'github')")


_cfg = load_config()


class _LazyService:
    """Build the real service (and its backend adapter) on first use, not at import.

    The GitHub adapter requires GITHUB_TOKEN when constructed; building it at import would make the
    whole MCP server fail to start (and surface **no** tools) whenever the token is absent. Deferring
    it lets the server always boot and list its tools; a missing/invalid token then shows up as a
    clear error on the first tool call instead of a dead server at startup.
    """

    _real = None

    def __getattr__(self, name):
        if _LazyService._real is None:
            _LazyService._real = SorService(_make_adapter(_cfg), TrackerTemplates(_cfg.trackers_dir))
        return getattr(_LazyService._real, name)


_svc = _LazyService()

mcp = FastMCP("axworks-sor")


def _run(fn, **kw):
    try:
        return fn(**kw)
    except (SorError, ValueError) as e:
        return {"error": str(e)}


# ---- projects ----
@mcp.tool()
def project_create(code: str, alias: str, owner: str) -> dict:
    """Create a project. code=coded id e.g. 'AMS'; alias=human name; owner='@handle'. Idempotent."""
    return _run(_svc.project_create, code=code, alias=alias, owner=owner)


@mcp.tool()
def project_list() -> dict:
    """List all projects."""
    return {"projects": _svc.project_list()}


# ---- capabilities ----
@mcp.tool()
def capability_create(project_id: str, alias: str, owner_persona: str) -> dict:
    """Create a capability under a project (id auto-assigned, e.g. AMS-C001). alias + owner_persona required."""
    return _run(_svc.capability_create, project_id=project_id, alias=alias, owner_persona=owner_persona)


@mcp.tool()
def capability_list(project_id: str) -> dict:
    """List capabilities under a project."""
    return _run(lambda **k: {"capabilities": _svc.capability_list(**k)}, project_id=project_id)


# ---- units ----
@mcp.tool()
def unit_create(capability_id: str, alias: str, owner_persona: str,
                lane: str = "business-change", api: str = "n/a", ui: str = "n/a") -> dict:
    """Create a unit under a capability (id auto-assigned, e.g. AMS-C001-U001).

    api / ui = EngineeringStatus per surface (n/a · not-started · in-progress · verified · blocked);
    n/a means the surface does not apply. lane = new-feature · business-change · design-change · defect-fix.
    """
    return _run(_svc.unit_create, capability_id=capability_id, alias=alias,
                surfaces={"api": api, "ui": ui}, lane=lane, owner_persona=owner_persona)


@mcp.tool()
def unit_list(capability_id: str) -> dict:
    """List units under a capability."""
    return _run(lambda **k: {"units": _svc.unit_list(**k)}, capability_id=capability_id)


# ---- generic JSON dict in / out ----
@mcp.tool()
def workitem_create(type: str, fields: dict) -> dict:
    """Create a work item from a JSON dict. `type` = project|capability|unit; `fields` = the record, e.g.
    project {id, alias, owner} · capability {project_id, alias, owner_persona} ·
    unit {capability_id, alias, owner_persona, lane, surfaces}. Returns the created record as JSON."""
    return _run(_svc.create, type=type, data=fields)


@mcp.tool()
def workitem_update(id: str, fields: dict) -> dict:
    """Update a work item's mutable fields from a JSON dict (status is NOT here — use status_transition).
    Returns the updated record as JSON."""
    return _run(_svc.update, id=id, data=fields)


# ---- status / ledger ----
@mcp.tool()
def workitem_get(id: str) -> dict:
    """Get any work item (project/capability/unit) by id."""
    return _run(_svc.get, id=id)


@mcp.tool()
def status_get(id: str) -> dict:
    """Current status of a work item (project/capability/unit)."""
    return _run(_svc.status_get, id=id)


@mcp.tool()
def status_transition(id: str, to: str, by: str, note: str = "") -> dict:
    """Transition a work item's status (canon-validated); appends a state_log entry atomically."""
    return _run(_svc.status_transition, id=id, to=to, by=by, note=note)


@mcp.tool()
def surface_transition(id: str, surface: str, to: str, by: str, note: str = "") -> dict:
    """Advance a unit's engineering surface (api|ui) through EngineeringStatus
    (not-started → in-progress → verified; blocked/resume). Appends a surface:<surface> ledger
    event; does NOT change the unit's lifecycle status (execution on the unit)."""
    return _run(_svc.surface_transition, id=id, surface=surface, to=to, by=by, note=note)


@mcp.tool()
def ledger_read(id: str) -> dict:
    """Read the append-only state_log (audit log) of a work item."""
    return _run(lambda **k: {"entries": _svc.ledger_read(**k)}, id=id)


# ---- tracker (work-packages + activities; record-keeping only) ----
@mcp.tool()
def tracker_get(id: str) -> dict:
    """The work-package + activity tracker of a work item (seeded from the standard spec on create)."""
    return _run(_svc.tracker_get, id=id)


@mcp.tool()
def workpackage_update(id: str, work_package: str, state: str, by: str,
                       note: str = "", refs: list | None = None) -> dict:
    """Record a work-package's state (any value — the orchestrator decides next steps). Appends a
    workpackage:<id> ledger event; may attach refs. The SoR only records — it enforces no gate."""
    return _run(_svc.workpackage_update, id=id, work_package=work_package, state=state, by=by,
                note=note, refs=refs)


@mcp.tool()
def activity_update(id: str, work_package: str, activity: str, state: str, by: str,
                    note: str = "") -> dict:
    """Record an activity's state within a work-package. state must be one of:
    pending | success | warning | blocking. Appends an activity:<wp> ledger event."""
    return _run(_svc.activity_update, id=id, work_package=work_package, activity=activity,
                state=state, by=by, note=note)


@mcp.tool()
def rollup_get(project_id: str) -> dict:
    """Derived status rollup for a project (capabilities + status counts)."""
    return _run(_svc.rollup_get, project_id=project_id)


# ---- artifacts (spec only) ----
@mcp.tool()
def artifact_put(workitem_id: str, type: str, content: str) -> dict:
    """Store a spec document (e.g. type='capability.md') for a work item; returns its ref."""
    return _run(_svc.artifact_put, workitem_id=workitem_id, type=type, content=content)


@mcp.tool()
def artifact_get(workitem_id: str, type: str, ref: str = "") -> dict:
    """Fetch a spec or source document at a ref (latest if omitted)."""
    return _run(_svc.artifact_get, workitem_id=workitem_id, type=type, ref=ref)


@mcp.tool()
def artifact_list(workitem_id: str, prefix: str = "") -> dict:
    """List every document recorded on a work item, each {type, name, url, store, ref}.
    Pass prefix='source/' to get just the raw requirements package; '' for all."""
    return _run(_svc.artifact_list, workitem_id=workitem_id, prefix=prefix)


def main() -> None:
    mcp.run()


if __name__ == "__main__":
    main()
