"""The adapter (backend) interface the WorkItem classes talk to.

WorkItem hides this from the service; a GitHubAdapter (Projects v2 + sub-issues + git) will
implement the same methods so flipping the backend changes nothing above it.
"""
from abc import ABC, abstractmethod


class Adapter(ABC):
    # --- work items ---
    @abstractmethod
    def get(self, collection: str, id: str) -> dict | None: ...

    @abstractmethod
    def put(self, collection: str, item: dict) -> None: ...

    @abstractmethod
    def list(self, collection: str) -> list: ...

    # --- state_log (append-only) ---
    @abstractmethod
    def append_ledger(self, id: str, entry: dict) -> int: ...

    @abstractmethod
    def read_ledger(self, id: str) -> list: ...

    # --- artifacts (spec only) ---
    @abstractmethod
    def put_artifact(self, workitem_id: str, type: str, content: str) -> dict:
        """Write the artifact and return a reference the record can carry:
        ``{"ref": <pinnable id>, "url": <live link>, "name": <display>, "store": <where>}``."""
        ...

    @abstractmethod
    def get_artifact(self, workitem_id: str, type: str, ref: str = "") -> dict | None: ...

    # --- artifact versioning (optional; backend-defined pin) ---
    def current_spec_ref(self) -> str:
        """Current pinnable version of the spec store (e.g. git HEAD commit SHA). '' if none/unsupported."""
        return ""
