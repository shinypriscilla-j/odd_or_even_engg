"""LocalAdapter — a JSON-file backend. Default for development; GitHubAdapter comes later."""
import hashlib
import json
import os
import threading

from .base import Adapter


class LocalAdapter(Adapter):
    def __init__(self, data_file: str, artifacts_dir: str):
        self.data_file = data_file
        self.artifacts_dir = artifacts_dir
        self._lock = threading.Lock()
        self._data = {"projects": {}, "capabilities": {}, "units": {},
                      "ledgers": {}, "artifacts": {}}
        if os.path.exists(data_file):
            with open(data_file, encoding="utf-8") as f:
                self._data = json.load(f)

    def _save(self):
        os.makedirs(os.path.dirname(self.data_file), exist_ok=True)
        tmp = self.data_file + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(self._data, f, indent=2)
        os.replace(tmp, self.data_file)

    def get(self, collection, id):
        with self._lock:
            return self._data[collection].get(id)

    def put(self, collection, item):
        with self._lock:
            self._data[collection][item["id"]] = item
            self._save()

    def list(self, collection):
        with self._lock:
            return list(self._data[collection].values())

    def append_ledger(self, id, entry):
        with self._lock:
            log = self._data["ledgers"].setdefault(id, [])
            entry = dict(entry, seq=len(log) + 1)
            log.append(entry)
            self._save()
            return entry["seq"]

    def read_ledger(self, id):
        with self._lock:
            return list(self._data["ledgers"].get(id, []))

    def put_artifact(self, workitem_id, type, content):
        ref = hashlib.sha1(content.encode("utf-8")).hexdigest()[:10]
        path = os.path.join(self.artifacts_dir, workitem_id, type)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            f.write(content)
        with self._lock:
            key = f"{workitem_id}:{type}"
            self._data["artifacts"].setdefault(key, []).append({"ref": ref, "path": path})
            self._save()
        return {"ref": ref, "url": path, "name": type, "store": "local"}

    def get_artifact(self, workitem_id, type, ref=""):
        with self._lock:
            versions = list(self._data["artifacts"].get(f"{workitem_id}:{type}", []))
        if not versions:
            return None
        rec = versions[-1] if not ref else next((v for v in versions if v["ref"] == ref), None)
        if rec is None:
            return None
        with open(rec["path"], encoding="utf-8") as f:
            return {"ref": rec["ref"], "content": f.read()}
