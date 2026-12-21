"""Root container for the unit-only workflow.

axworks2's model is Project -> Capability -> Unit, and a Unit must hang under a Capability.
The axworks3 workflow drives the Unit level only, so we auto-provision ONE root Project + Capability
and create every feature as a Unit under it. These ids are the single source of truth; the skills
create units with capability_id = ROOT_CAPABILITY.
"""
from .service import SorService

ROOT_PROJECT = "AXW"              # project code (PROJECT_ID_RE: ^[A-Z][A-Z0-9]{1,15}$)
ROOT_CAPABILITY = "AXW-C001"      # the one capability every unit hangs under
ROOT_OWNER = "@axworks"


def ensure_root(svc: SorService) -> dict:
    """Idempotently create the root Project + Capability. Returns their ids."""
    svc.create("project", {"id": ROOT_PROJECT, "alias": "axworks3", "owner": ROOT_OWNER})
    svc.create("capability", {"id": ROOT_CAPABILITY, "project_id": ROOT_PROJECT,
                              "alias": "Features", "owner_persona": "PM"})
    return {"project": ROOT_PROJECT, "capability": ROOT_CAPABILITY}
