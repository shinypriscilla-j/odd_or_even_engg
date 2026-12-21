"""Complex value types (dataclasses). Can be swapped for pydantic models later —
the MCP SDK already depends on pydantic — without changing callers.
"""
from dataclasses import dataclass
from typing import Optional

from . import enums


@dataclass
class LedgerEntry:
    """One append-only state_log row. `frm`/`to` are statuses; `from` on the wire."""
    to: str
    by: str
    note: str = ""
    frm: Optional[str] = None
    prefix: str = "status"
    change: Optional[str] = None
    date: Optional[str] = None
    seq: Optional[int] = None

    def to_dict(self) -> dict:
        return {"seq": self.seq, "date": self.date or enums.today(), "from": self.frm,
                "to": self.to, "by": self.by, "change": self.change,
                "prefix": self.prefix, "note": self.note}

    @classmethod
    def from_dict(cls, d: dict) -> "LedgerEntry":
        return cls(seq=d.get("seq"), date=d.get("date"), frm=d.get("from"), to=d["to"],
                   by=d.get("by", ""), change=d.get("change"),
                   prefix=d.get("prefix", "status"), note=d.get("note", ""))


@dataclass
class Surfaces:
    """A unit's engineering surfaces → EngineeringStatus. `n/a` = not applicable."""
    api: str = "n/a"
    ui: str = "n/a"

    def __post_init__(self):
        for s in (self.api, self.ui):
            if s not in enums.ENGINEERING_STATUS:
                raise ValueError(f"invalid EngineeringStatus {s!r}")

    def to_dict(self) -> dict:
        return {"api": self.api, "ui": self.ui}

    @classmethod
    def from_input(cls, v) -> "Surfaces":
        if isinstance(v, Surfaces):
            return v
        v = v or {}
        return cls(api=v.get("api", "n/a"), ui=v.get("ui", "n/a"))
