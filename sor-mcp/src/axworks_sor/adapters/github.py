"""GitHubAdapter — the SoR over the GitHub ecosystem.

  work item  -> an issue in the tracker repo (label `sortype:<kind>`; id lives in the title + body record)
  record     -> a machine-readable `<!-- sor:data … -->` block in the issue body (source of truth)
  state_log  -> the same block's `ledger`, also rendered as a human `## State Log` table (body, not comments)
  hierarchy  -> GitHub sub-issues (best-effort, GraphQL)
  status + scalars -> projected as labels (`status: · phase: · lane: · owner: · surface-*`) by the default
                LabelProjector; a Projects v2 single-select mapping is an optional projection
                (ProjectsV2Projector, best-effort GraphQL) behind the same seam
  artifacts  -> git files in the spec repo via the Contents API (spec only)

Core (issues + search + body + labels + artifacts) is REST; Projects v2 / sub-issues are GraphQL and
best-effort (wrapped) so the record + ledger remain correct without a provisioned board.
Needs a GitHub token (GITHUB_TOKEN); a Projects v2 board is optional (only the ProjectsV2Projector uses it).
See README.
"""
import base64
import json
import re
import urllib.parse

from .. import enums
from .base import Adapter
from .github_client import GitHubClient, GitHubError
from .projection import FieldProjector, LabelProjector

_SOR_RE = re.compile(r"<!-- sor:data\n(.*?)\n-->", re.DOTALL)
_KIND = {"projects": "project", "capabilities": "capability", "units": "unit"}


# ---------------- pure body helpers (unit-tested offline) ----------------
def id_path(id: str) -> str:
    """Canonical id -> spec-repo path (AMS-C001-U001 -> AMS/C001/U001)."""
    return id.replace("-", "/")


def _state_log_table(ledger: list) -> str:
    rows = ["| # | date | from | to | by | note |", "|---|------|------|----|----|------|"]
    for e in ledger:
        rows.append(f"| {e.get('seq', '')} | {e.get('date', '')} | {e.get('from') or '—'} "
                    f"| {e.get('to', '')} | {e.get('by', '')} | {e.get('note', '')} |")
    return "\n".join(rows)


def _details_table(record: dict | None) -> str:
    """Human-visible view of the record fields (the hidden sor:data block stays the source of truth)."""
    if not record:
        return "_(no record)_"
    rows = ["| field | value |", "|---|---|"]
    for k, v in record.items():
        if k in ("artifact_refs", "tracker"):   # rendered separately as their own sections
            continue
        if isinstance(v, (list, dict)):
            v = "—" if not v else json.dumps(v)
        elif v is None:
            v = "—"
        rows.append(f"| `{k}` | {v} |")
    return "\n".join(rows)


def _artifacts_section(record: dict | None) -> str:
    """Document references as clickable links (name → url), with the relative type."""
    refs = (record or {}).get("artifact_refs") or []
    if not refs:
        return ""
    rows = ["\n## Artifacts\n"]
    for a in refs:
        name = a.get("name") or a.get("type", "")
        url = a.get("url", "")
        typ = a.get("type", "")
        pin = a.get("ref")
        suffix = f" — `{typ}`" + (f" · pinned `{pin[:7]}`" if pin else "")
        rows.append(f"- [{name}]({url}){suffix}" if url else f"- {name}{suffix}")
    return "\n".join(rows) + "\n"


def _tracker_section(record: dict | None) -> str:
    """Work-packages and their activities, each with its recorded state (the actual instance)."""
    wps = (record or {}).get("tracker") or []
    if not wps:
        return ""
    rows = ["\n## Tracker\n"]
    for w in wps:
        rows.append(f"- **{w.get('name') or w.get('id')}** — {w.get('state') or '—'}")
        for a in w.get("activities", []):
            rows.append(f"  - {a.get('name')} · {a.get('state') or '—'}")
    return "\n".join(rows) + "\n"


def render_body(record: dict | None, ledger: list, description: str = "") -> str:
    header = description or (record or {}).get("alias", "")
    blob = json.dumps({"record": record, "ledger": ledger}, indent=2)
    return (f"{header}\n\n## Details\n\n{_details_table(record)}\n\n"
            f"<!-- sor:data\n{blob}\n-->\n"
            f"{_tracker_section(record)}{_artifacts_section(record)}"
            f"\n## State Log\n\n{_state_log_table(ledger)}\n")


def parse_body(body: str):
    m = _SOR_RE.search(body or "")
    if not m:
        return None, []
    try:
        blob = json.loads(m.group(1))
    except json.JSONDecodeError:
        return None, []
    return blob.get("record"), blob.get("ledger", [])


# ---------------- adapter ----------------
class GitHubAdapter(Adapter):
    def __init__(self, config, projector: FieldProjector | None = None):
        self.cfg = config
        self.client = GitHubClient(config.github_token)
        self.owner = config.github_owner
        self.project_id = config.github_project_id
        self._tracker = self._repo(config.tracker_repo)
        self._spec = self._repo(config.spec_repo)
        self._num: dict[str, int] = {}      # id -> issue number
        self._schema = None                  # Projects v2 field schema (lazy)
        # how scalar fields are surfaced as GitHub metadata (labels now → Projects v2 later)
        self.projector = projector or LabelProjector()

    def _repo(self, name: str) -> str:
        if not name:
            return ""
        return name if "/" in name else f"{self.owner}/{name}"

    # ---- issue lookup (by type-label + exact title-prefix match; no per-id label) ----
    def _search_type(self, kind: str) -> list:
        # Use the repo issues endpoint (read-after-write CONSISTENT), NOT /search/issues
        # (eventually-consistent index): minting the next coded id reads this list, so a
        # just-created sibling that the search index hasn't picked up yet would mint a
        # DUPLICATE id and overwrite the prior work item. The REST issues list reflects a
        # new issue immediately. (`labels` filters by the structural type label; the issues
        # endpoint also returns PRs, so drop anything carrying a `pull_request` key.)
        label = urllib.parse.quote(f"sortype:{kind}")
        res = self.client.rest(
            "GET", f"/repos/{self._tracker}/issues?labels={label}&state=all&per_page=100")
        return [it for it in (res or []) if "pull_request" not in it]
        # note: single page (100) — paginate if a type ever exceeds that

    def _number(self, id: str):
        if id in self._num:
            return self._num[id]
        try:
            kind = enums.entity_kind(id)
        except ValueError:
            return None
        for it in self._search_type(kind):
            if it.get("title", "").split(" — ")[0] == id:   # title is "<id> — <alias>"
                self._num[id] = it["number"]
                return it["number"]
        return None

    def _issue(self, num: int) -> dict:
        return self.client.rest("GET", f"/repos/{self._tracker}/issues/{num}")

    # ---- work items ----
    def get(self, collection, id):
        num = self._number(id)
        if not num:
            return None
        try:
            issue = self._issue(num)
        except GitHubError:                 # stale search hit (e.g. issue deleted) — forget it
            self._num.pop(id, None)
            return None
        record, _ = parse_body(issue.get("body") or "")
        return record

    def list(self, collection):
        out = []
        for it in self._search_type(_KIND[collection]):
            rec, _ = parse_body(it.get("body") or "")
            if rec:
                out.append(rec)
                self._num.setdefault(rec["id"], it["number"])   # warm the lookup cache
        return out

    def put(self, collection, item):
        kind = _KIND[collection]
        id = item["id"]
        title = f'{id} — {item.get("alias", "")}'
        num = self._number(id)
        issue = None
        if num:
            try:
                issue = self._issue(num)
            except GitHubError:                 # stale (deleted) — fall through to create
                self._num.pop(id, None)
                num = None
        if num and issue is not None:
            _, ledger = parse_body(issue.get("body") or "")
            labels = self.projector.reconcile_labels(issue.get("labels", []), item)
            self.client.rest("PATCH", f"/repos/{self._tracker}/issues/{num}",
                             {"title": title, "body": render_body(item, ledger), "labels": labels})
        else:
            base = [{"name": f"sortype:{kind}"}]                # structural (type); id is in title + body
            labels = self.projector.reconcile_labels(base, item)   # + projected scalar labels
            created = self.client.rest("POST", f"/repos/{self._tracker}/issues",
                                       {"title": title, "body": render_body(item, []), "labels": labels})
            num = created["number"]
            self._num[id] = num
            self._best_effort_link_parent(item, created)
        self.projector.on_put(self, num, item)   # extra projection (no-op for labels; GraphQL for Projects v2)

    # ---- state_log ----
    def append_ledger(self, id, entry):
        num = self._number(id)
        if not num:
            raise GitHubError(f"no issue for {id!r}")
        record, ledger = parse_body(self._issue(num).get("body") or "")
        entry = dict(entry, seq=len(ledger) + 1)
        ledger.append(entry)
        self.client.rest("PATCH", f"/repos/{self._tracker}/issues/{num}",
                         {"body": render_body(record, ledger)})
        return entry["seq"]

    def read_ledger(self, id):
        num = self._number(id)
        if not num:
            return []
        _, ledger = parse_body(self._issue(num).get("body") or "")
        return ledger

    # ---- artifacts (spec repo, Contents API) ----
    def put_artifact(self, workitem_id, type, content):
        path = f"{id_path(workitem_id)}/{type}"
        url = f"/repos/{self._spec}/contents/{path}"
        body = {"message": f"artifact: {workitem_id} {type}",
                "content": base64.b64encode(content.encode()).decode()}
        try:
            existing = self.client.rest("GET", url)
            if existing.get("sha"):
                body["sha"] = existing["sha"]
        except GitHubError:
            pass
        res = self.client.rest("PUT", url, body)
        return {"ref": res["commit"]["sha"],                         # pinnable commit sha
                "url": (res.get("content") or {}).get("html_url", ""),  # live navigation link
                "name": type,
                "store": self._spec}

    def get_artifact(self, workitem_id, type, ref=""):
        path = f"{id_path(workitem_id)}/{type}"
        url = f"/repos/{self._spec}/contents/{path}" + (f"?ref={ref}" if ref else "")
        try:
            res = self.client.rest("GET", url)
        except GitHubError:
            return None
        resolved = ref or self._latest_commit_sha(path)   # always a COMMIT sha, not the blob sha
        return {"ref": resolved,
                "content": base64.b64decode(res.get("content", "")).decode()}

    def _latest_commit_sha(self, path: str) -> str:
        q = urllib.parse.quote(path)
        try:
            commits = self.client.rest("GET", f"/repos/{self._spec}/commits?path={q}&per_page=1")
            if commits:
                return commits[0]["sha"]
        except (GitHubError, KeyError, IndexError):
            pass
        return ""

    def current_spec_ref(self) -> str:
        """Spec repo HEAD commit SHA — the snapshot a freeze transition pins artifacts to."""
        try:
            commits = self.client.rest("GET", f"/repos/{self._spec}/commits?per_page=1")
            if commits:
                return commits[0]["sha"]
        except (GitHubError, KeyError, IndexError):
            pass
        return ""

    # ---- best-effort Projects v2 + sub-issues (need a provisioned board) ----
    def _project_schema(self):
        if self._schema is None:
            q = """query($p:ID!){ node(id:$p){ ... on ProjectV2 { fields(first:50){ nodes{
                   ... on ProjectV2FieldCommon { id name }
                   ... on ProjectV2SingleSelectField { id name options { id name } } } } } } }"""
            data = self.client.graphql(q, {"p": self.project_id})
            fields = (data.get("node") or {}).get("fields", {}).get("nodes", [])
            self._schema = {f["name"]: f for f in fields if f.get("name")}
        return self._schema

    def _add_to_project(self, content_node_id: str) -> str:
        m = """mutation($p:ID!,$c:ID!){ addProjectV2ItemById(input:{projectId:$p,contentId:$c}){ item{ id } } }"""
        d = self.client.graphql(m, {"p": self.project_id, "c": content_node_id})
        return d["addProjectV2ItemById"]["item"]["id"]

    def _best_effort_status(self, id: str, status):
        if not self.project_id or not status:
            return
        try:
            num = self._number(id)
            issue = self._issue(num)
            item_id = self._add_to_project(issue["node_id"])
            sf = self._project_schema().get("Status")
            if not sf:
                return
            opt = next((o["id"] for o in sf.get("options", []) if o["name"] == status), None)
            if not opt:
                return
            m = """mutation($p:ID!,$i:ID!,$f:ID!,$o:String!){ updateProjectV2ItemFieldValue(
                   input:{projectId:$p,itemId:$i,fieldId:$f,value:{singleSelectOptionId:$o}}){ projectV2Item{ id } } }"""
            self.client.graphql(m, {"p": self.project_id, "i": item_id, "f": sf["id"], "o": opt})
        except GitHubError:
            pass  # board not provisioned yet — record + ledger are still correct

    def _best_effort_link_parent(self, item: dict, issue: dict):
        parent_id = item.get("capability_id") if item.get("type") == "unit" else \
            (item.get("project_id") if item.get("type") == "capability" else None)
        if not parent_id:
            return
        try:
            pnum = self._number(parent_id)
            if not pnum:
                return
            parent_node = self._issue(pnum)["node_id"]
            m = """mutation($i:ID!,$s:ID!){ addSubIssue(input:{issueId:$i, subIssueId:$s}){ issue{ id } } }"""
            self.client.graphql(m, {"i": parent_node, "s": issue["node_id"]})
        except GitHubError:
            pass  # sub-issue linking unavailable — hierarchy still recorded in project_id/capability_id
