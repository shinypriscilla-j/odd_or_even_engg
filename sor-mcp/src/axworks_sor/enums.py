"""Canonical enums, id patterns, status transitions. Mirrors specifications/canonical-model.md."""
import re
from datetime import date

# --- id patterns (coded convention: AMS / AMS-C001 / AMS-C001-U001) ---
PROJECT_ID_RE = re.compile(r"^[A-Z][A-Z0-9]{1,15}$")
CAP_ID_RE = re.compile(r"^[A-Z][A-Z0-9]{1,15}-C\d{3}$")
UNIT_ID_RE = re.compile(r"^[A-Z][A-Z0-9]{1,15}-C\d{3}-U\d{3}$")


def entity_kind(id: str) -> str:
    """Infer the work-item kind from its id (most specific first)."""
    if UNIT_ID_RE.match(id):
        return "unit"
    if CAP_ID_RE.match(id):
        return "capability"
    if PROJECT_ID_RE.match(id):
        return "project"
    raise ValueError(f"not a valid work-item id: {id!r}")


def next_coded_id(parent_id: str, existing_ids, letter: str) -> str:
    """Next `<parent>-<letter>NNN` (e.g. AMS-C001, AMS-C001-U001)."""
    pat = re.compile(rf"^{re.escape(parent_id)}-{letter}(\d{{3}})$")
    n = 0
    for i in existing_ids:
        m = pat.match(i)
        if m:
            n = max(n, int(m.group(1)))
    return f"{parent_id}-{letter}{n + 1:03d}"


# --- status enums ---
PROJECT_STATUS = ["active", "paused", "archived"]
CAPABILITY_STATUS = ["draft", "decomposed", "in-progress", "verified",
                     "accepted", "blocked", "withdrawn"]
UNIT_STATUS = ["draft", "framed", "designed", "ready", "handed-off", "building",
               "verified", "accepted", "amending", "blocked", "withdrawn"]

ENGINEERING_STATUS = ["n/a", "not-started", "in-progress", "verified", "blocked"]
SURFACE = ["api", "ui"]
LANE = ["new-feature", "business-change", "design-change", "defect-fix"]
PHASE = ["bss", "eng-spec", "eng", "assurance"]
PERSONA = ["Sponsor", "PM", "BA", "Architect", "UX Designer",
           "Software Engineer", "QA Engineer", "Merge Approver"]
# activity state within a work-package: seeded `pending`; skills record one of the signals
ACTIVITY_STATE = ["pending", "success", "warning", "blocking"]

# --- forward (happy-path) transition maps; blocked/withdrawn handled generically ---
PROJECT_TRANSITIONS = {"active": {"paused", "archived"},
                       "paused": {"active", "archived"}, "archived": set()}
CAPABILITY_TRANSITIONS = {"draft": {"decomposed"}, "decomposed": {"in-progress"},
                          "in-progress": {"verified"}, "verified": {"accepted"}, "accepted": set()}
UNIT_TRANSITIONS = {"draft": {"framed"}, "framed": {"designed"}, "designed": {"ready"},
                    "ready": {"handed-off"}, "handed-off": {"building"}, "building": {"verified"},
                    "verified": {"accepted", "amending"}, "accepted": {"amending"},
                    "amending": {"ready"}}
# per-surface EngineeringStatus (execution on the unit); blocked/n-a handled generically
ENGINEERING_TRANSITIONS = {"not-started": {"in-progress"}, "in-progress": {"verified"}, "verified": set()}


def today() -> str:
    return date.today().isoformat()
