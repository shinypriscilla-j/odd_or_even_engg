# axworks-sor — service documentation

`axworks-sor` is a local-first **System of Record (SoR)** exposed as an [MCP](https://modelcontextprotocol.io)
server over stdio. It records the status, history, spec activities, engineering surfaces and spec files of a
**work-item hierarchy — Project → Capability → Unit** — so work has a single authoritative place to read
"where is this and what has happened to it".

This is axworks2's `sor-mcp` brought over **wholesale** (the package is renamed `aidlc_sor → axworks_sor`; the
server stays `axworks-sor`). The axworks3 workflow drives the **Unit** level only: one root Project + Capability
(`AXW` / `AXW-C001`) is auto-provisioned and every unit is created under it (`AXW-C001-U001`).

This document describes the service internals. For setup and day-to-day use, see `README.md`.

---

## 1. What problem it solves

The SoR:

- holds the authoritative **record** for each work item (status, owner, tracker, artifact refs, and — for units —
  engineering surfaces and lane);
- keeps an **append-only ledger** of every status change, surface change, work-package/activity signal;
- seeds and tracks a per-item **tracker** (work-packages, each with activities and their last signal);
- records the **spec documents** as artifacts addressed by `(work-item id, type)`;
- projects status/scalars onto the backend's native metadata (GitHub labels, optionally Projects v2).

It is deliberately **rule-free**: the SoR only *records* the state a caller sets. It does not run skills, and —
beyond the per-type legal-transition map — it gates nothing. There is **no `next_step`**: the workflow runs the
five spec skills in order and reads `tracker_get` to see what has signalled.

---

## 2. Architecture

```
MCP tools (server.py)
      │  dict-in / dict-out, errors wrapped to {"error": …}
      ▼
SorService (service.py)        thin delegation layer
      │
      ▼
WorkItem hierarchy (model/)    Project · Capability · Unit over a shared WorkItem base:
      │                         CRUD, legal transitions, ledger, tracker, surfaces, artifacts
      ▼
Adapter interface (adapters/base.py)
      ├── LocalAdapter   (adapters/local.py)    JSON record + a copy of each artifact under sor-data/   [default]
      └── GitHubAdapter  (adapters/github.py)   issues (record+ledger) + sub-issues + Contents-API spec files
                                                 + label / Projects-v2 projection (adapters/projection.py)
```

Everything **above** the `Adapter` interface is backend-agnostic: the model, ledger shape, tracker, status
machines, surfaces and tools are identical regardless of where the data lives. `TrackerTemplates` (trackers.py)
supplies the seed tracker; `bootstrap.py` holds the root ids.

### File-by-file

| File | Responsibility |
|---|---|
| `server.py` | FastMCP server named `axworks-sor`; declares the 20 `@mcp.tool()` functions; `_run()` wraps `SorError`/`ValueError` into `{"error": …}`; `_make_adapter()` selects the backend; `_LazyService` defers building the service (and the GitHub client) until the first tool call, so the server always boots and lists its tools even with no `GITHUB_TOKEN`. |
| `service.py` | `SorService` — binds the adapter + templates to `WorkItem`; `_TYPES = {project, capability, unit}`; generic `create/update/get`, typed `*_create`/`*_list` wrappers, status/surface transitions, ledger, tracker, rollup and artifact calls — all plain dict-in/dict-out. |
| `model/work_item.py` | `WorkItem` base — adapter/template binding, `seed_tracker`, CRUD (`get`/`list_all`/`load` with id-regex dispatch via the subclass registry), `update` (per-subclass `UPDATABLE`), generic legal transitions (incl. `blocked`/`withdrawn`), `_pin_artifacts` on freeze, ledger, tracker (`workpackage_update`/`activity_update`), artifact `put`/`get`/`list`. |
| `model/project.py` | `Project` — root item; INITIAL `active`; idempotent on id; `rollup()` over its capabilities. |
| `model/capability.py` | `Capability` — child of a Project; id `…-C###` (auto or explicit); INITIAL `draft`. |
| `model/unit.py` | `Unit` — child of a Capability; id `…-C###-U###`; INITIAL `draft`; `surfaces` (api/ui) + `surface_transition`; `lane`; freeze states `{handed-off, verified}`. |
| `model/__init__.py` | Wires `WorkItem._registry = [Project, Capability, Unit]` (used by `WorkItem.load()`). |
| `bootstrap.py` | Root ids `ROOT_PROJECT="AXW"` / `ROOT_CAPABILITY="AXW-C001"` and `ensure_root(svc)` — idempotently create the root Project + Capability so Units can be created. |
| `enums.py` | Coded id regexes, `entity_kind()`, `next_coded_id()`, the per-type `*_STATUS` lists and `*_TRANSITIONS` maps, `ENGINEERING_STATUS`/`SURFACE`/`LANE`/`PHASE`/`PERSONA`, `today()`. |
| `types.py` | `LedgerEntry` dataclass (`frm`/`to`, `by`, `prefix`, `note`, `date`, `seq`; `from`/`frm` wire mapping); `Surfaces` dataclass (api/ui → EngineeringStatus, validated). |
| `errors.py` | `SorError` — domain/validation error. |
| `config.py` | `Config` + `load_config()` — reads `config.yaml` (or `AXWORKS_SOR_CONFIG`); `data_dir` → `sor.json` + `artifacts/`; backend + github params; `trackers_dir` override. Token comes from env, never config. |
| `trackers.py` | `TrackerTemplates` — loads the bundled (or `trackers_dir`-overridden) work-package template per type and `seed()`s a fresh all-`pending` tracker snapshot on create. |
| `tracker_templates/{project,capability,unit}.json` | The bundled templates. `unit.json` = one work-package `unit-spec` with the five spec skills + `spec-approval`. |
| `adapters/base.py` | Abstract `Adapter` — records, ledger, artifacts, and an optional `current_spec_ref()` pin hook (default `""`). |
| `adapters/local.py` | `LocalAdapter` — one thread-locked JSON file, atomic temp-file writes; each artifact **copied** to `sor-data/artifacts/<id>/<type>` with a kept version list. |
| `adapters/github.py` | `GitHubAdapter` — one issue per work item; record+ledger in a hidden `<!-- sor:data -->` block (source of truth) mirrored as human tables; Contents-API spec files; sub-issue hierarchy + label/Projects-v2 projection (best-effort GraphQL). |
| `adapters/github_client.py` | Minimal REST + GraphQL client over `urllib` (no extra deps). |
| `adapters/projection.py` | `FieldProjector` strategy — `LabelProjector` (scalars → `prefix:value` labels, now) and `ProjectsV2Projector` (single-select fields, later). The `sor:data` block stays source of truth; projection is one-way. |

---

## 3. The records

Every work item is a flat dict with a seeded tracker. The three kinds and their distinctive fields:

```jsonc
// Project (root) — status active
{ "id": "AXW", "type": "project", "alias": "axworks3", "status": "active",
  "owner": "@axworks", "artifact_refs": [], "tracker": [ … ] }

// Capability — child of a project, status draft
{ "id": "AXW-C001", "type": "capability", "project_id": "AXW", "alias": "Features",
  "status": "draft", "phase": "bss", "owner_persona": "PM",
  "outcome_refs": [], "artifact_refs": [], "signals": [], "gate": null, "tracker": [ … ] }

// Unit — child of a capability, status draft (the work item the spec workflow drives)
{ "id": "AXW-C001-U001", "type": "unit", "project_id": "AXW", "capability_id": "AXW-C001",
  "alias": "agency-search", "status": "draft", "phase": "eng-spec",
  "surfaces": {"api": "not-started", "ui": "n/a"},   // EngineeringStatus per surface
  "lane": "business-change", "owner_persona": "@ba", "target_repo": {},
  "change_id": null, "artifact_refs": [ … ], "signals": [], "gate": null, "tracker": [ … ] }
```

### Identity & creation

- **Coded ids** (`enums.py`): `AXW` (`PROJECT_ID_RE`) → `AXW-C001` (`CAP_ID_RE`) → `AXW-C001-U001` (`UNIT_ID_RE`).
  `entity_kind(id)` infers the kind from the id (most specific first); `WorkItem.load(id)` dispatches to the
  right subclass by matching `ID_RE`.
- **Child creation requires an existing parent.** `Capability.create` needs a live `project_id`; `Unit.create`
  needs a live `capability_id` and reads `project_id` off it. An unknown parent raises `SorError`.
- **Id minting.** With no explicit id, the next `-C###` / `-U###` is minted from existing siblings
  (`next_coded_id`). Pass an explicit id for a deterministic, idempotent create (it must match the parent).
- **Root bootstrap.** Because a Unit needs a Capability needs a Project, `bootstrap.ensure_root()` (run by
  `configure.py`, or `scripts/bootstrap_root.py`) idempotently creates `AXW` + `AXW-C001`. The unit-only
  workflow then creates every unit with `unit_create(capability_id="AXW-C001", …)`.
- **Updatable fields** per subclass `UPDATABLE` (e.g. a Unit's `alias`, `owner_persona`, `lane`, `surfaces`,
  `target_repo`); **status is never updated directly** — only via `status_transition` (a surface via
  `surface_transition`).

---

## 4. Status machines

Each type has its own forward map (`enums.py`); `blocked`/`withdrawn` are handled generically by
`WorkItem.is_legal_transition()`.

| Type | Lifecycle (forward) | Initial |
|---|---|---|
| Project | `active ↔ paused`, both → `archived` (terminal) | `active` |
| Capability | `draft → decomposed → in-progress → verified → accepted` | `draft` |
| Unit | `draft → framed → designed → ready → handed-off → building → verified → accepted`; `verified/accepted → amending → ready` | `draft` |

**The unit spec workflow uses the front of the Unit lifecycle:** `draft` (created) → `framed` (requirements) →
`designed` (design) → `ready` (readiness passed) → `handed-off` (human approval). `building/verified/accepted`
and the `amending` loop are the engineering phase (not driven by the current five skills).

Generic rules (any type):
- **`withdrawn`** — reachable from any non-withdrawn state.
- **`blocked`** — reachable from any state except `blocked`/`withdrawn`; from `blocked` you may resume to any
  state except `withdrawn`.

`transition()` is a no-op (not an error) if already in the target; an illegal move raises `SorError`. Every
transition appends a `LedgerEntry` (prefix `status`).

### The freeze

`Unit.FREEZE_STATUSES = {handed-off, verified}`. On entering a freeze state, `_pin_artifacts()` stamps each
recorded artifact ref with `adapter.current_spec_ref()` — the **spec-repo HEAD commit** on the GitHub backend.
On the **local** backend `current_spec_ref()` is the base default `""`, so the freeze is a no-op (nothing to
pin to). There is no uncommitted-worktree gate.

---

## 5. Tracker & activities

The tracker is the per-item list of **work-packages**, each with its **activities**. It is **seeded as a
snapshot on create** from the bundled template (later template edits affect only new items; restart to pick up
edits), and is **rule-free** — the SoR records whatever state a caller sets, with no gates.

Bundled `unit.json` — one work-package, six activities (the five axworks3 skills + spec-approval):

```
unit-spec:  ba-unit-intent · ba-unit-requirements · architect-unit-design ·
            architect-unit-tasks · ba-unit-readiness · spec-approval
```

- `workpackage_update(id, work_package, state, by, note="", refs=None)` — record a work-package's state
  (any value) and optionally attach `refs`; ledger prefix `workpackage:<wp>`.
- `activity_update(id, work_package, activity, state, by, note="")` — record an activity's state within a
  work-package; ledger prefix `activity:<wp>`. `state` is free-form (the five skills use
  `pending | success | warning | blocking | n/a`); only referential integrity is enforced (the work-package and
  activity must exist).

`spec-approval` is recorded by the human approver at the `ready → handed-off` gate, not by a skill.

**Overriding the templates:** set `trackers_dir` in `config.yaml` to a folder of `project/capability/unit`
`.json`/`.yaml` files; missing files fall back to the bundled defaults.

---

## 6. Surfaces (engineering status, units only)

A Unit carries `surfaces = {api, ui}`, each an `ENGINEERING_STATUS`
(`n/a · not-started · in-progress · verified · blocked`). `surface_transition(id, surface, to, by, note="")`
advances one surface along `ENGINEERING_TRANSITIONS` (`not-started → in-progress → verified`, plus
blocked/resume), appends a `surface:<surface>` ledger row, and is **decoupled from the lifecycle status** — it
does not move the unit's `draft/framed/…` status. `n/a` means the surface does not apply (set from the unit's
`kind` at create: `api`, `ui`, or `api+ui`).

---

## 7. Ledger

An append-only history per work item. Each `LedgerEntry` row:

| field | meaning |
|---|---|
| `seq` | 1-based sequence, assigned by the adapter on append |
| `date` | ISO date (defaults to today) |
| `from` / `to` | states, surface states, or signal values; `from` on the wire, `frm` in code |
| `by` | actor (`@handle` / persona) — required for transitions and updates |
| `prefix` | `status` · `surface:<surface>` · `workpackage:<wp>` · `activity:<wp>` |
| `note` | free text; auto-filled (e.g. `draft -> framed`) if omitted |

Rows are never mutated or deleted — history is the audit trail.

---

## 8. Artifacts (the spec documents)

Artifacts are the spec documents, addressed by `(work-item id, type)` where `type` may be nested
(`contracts/openapi.yaml`). Unlike axworks3's earlier single-copy design, the axworks2 store keeps a **copy**:

| Tool | Behaviour |
|---|---|
| `artifact_put(workitem_id, type, content)` | Store `content` (local: write `sor-data/artifacts/<id>/<type>` + keep a version; github: commit via Contents API) and record a ref on the item. |
| `artifact_get(workitem_id, type, ref="")` | Fetch content — latest, or the version matching `ref`. |
| `artifact_list(workitem_id, prefix="")` | The recorded refs (`{type, name, url, store, ref}`); `prefix` filters by type (e.g. `contracts/`). |

A ref recorded on the item is `{workitem_id, type, name, url, store}`; recording **replaces** any prior ref of
the same `type` (dedup by type — re-putting updates, never duplicates). The pin (`ref`) is stamped on freeze.
The local adapter sandboxes the path (absolute paths and `..` segments rejected).

---

## 9. Backends

Two adapters behind one interface; selected by `backend:` in `config.yaml`.

| | `backend: local` (default) | `backend: github` |
|---|---|---|
| records + ledger | `sor-data/sor.json` (gitignored, per-machine) | one tracker-repo **issue** per item (`sortype:<kind>`); record+ledger in a hidden `<!-- sor:data -->` block mirrored as Details / Tracker / Artifacts / State Log tables |
| hierarchy | `project_id`/`capability_id` fields | the same, plus best-effort GitHub **sub-issues** |
| scalars (status/phase/owner/lane/surfaces) | fields on the record | **labels** (`status:` `phase:` `owner:` `lane:` `surface-api:` `surface-ui:`) via `LabelProjector`; optional Projects v2 single-select via `ProjectsV2Projector` |
| artifacts | copy under `sor-data/artifacts/<id>/…` | `<id-as-path>/<type>` in the spec repo via the Contents API (commit SHAs, pinnable) |
| freeze pin | `""` (no-op) | spec-repo HEAD commit |
| credential | none | `GITHUB_TOKEN` (env, passed through `.mcp.json`) |

### LocalAdapter notes
- Single JSON doc `{projects, capabilities, units, ledgers, artifacts}`, guarded by a `threading.Lock`; every
  write is atomic (temp file + `os.replace`).
- `put_artifact` writes `artifacts_dir/<id>/<type>` and appends to a per-`<id>:<type>` version list; `ref` is a
  10-char SHA-1 prefix of the content. `get_artifact` serves the latest version, or a specific `ref`.

### GitHubAdapter notes
- **One issue per work item**, titled `"<id> — <alias>"`, found by the `sortype:<kind>` label + exact
  title-prefix match. The **source of truth** is the hidden `<!-- sor:data -->` JSON block; the human tables are
  re-rendered on every write.
- Issue lookup uses the **repo issues endpoint** (read-after-write consistent), *not* `/search/issues`
  (eventually consistent) — so minting the next coded id never duplicates an id. Single page of 100 (paginate if
  a type ever exceeds that).
- Spec files go through the Contents API at `<id-as-path>/<type>` (e.g. `AXW/C001/U001/design.md`); refs are
  **commit** SHAs (pinnable), not blob SHAs.
- Sub-issue linking (unit→capability→project) and Projects v2 status are **GraphQL and best-effort** — wrapped so
  a missing board or unavailable sub-issue API never breaks the record or ledger; the hierarchy is still recorded
  in `project_id`/`capability_id` and the body remains source of truth.

---

## 10. Configuration

`load_config()` reads, in order: the `path` arg → `AXWORKS_SOR_CONFIG` env → `./config.yaml`. With no file it
defaults to the local backend.

```yaml
backend: local            # local | github

# local backend
data_dir: sor-data        # → sor-data/sor.json (record+ledger) + sor-data/artifacts/ (spec docs)
# trackers_dir: ./my-templates   # optional template override (project/capability/unit)

# github backend (also export GITHUB_TOKEN)
# github:
#   owner: acxworks
#   project_id: ""        # Projects v2 node id — optional, status sync best-effort
# repositories:
#   tracker: acxworks/axworks3   # issues: record + ledger + sub-issues
#   spec:    acxworks/axworks3   # git files: spec artifacts
```

The GitHub **token is read from `GITHUB_TOKEN` only** (never stored in config). `.mcp.json` passes it through as
`${GITHUB_TOKEN}`; it is inert for the local backend.

---

## 11. MCP tools

All 20 tools (`server.py`). Errors return `{"error": "<message>"}` rather than raising.

| Tool | Purpose |
|---|---|
| `project_create(code, alias, owner)` | Create a project (idempotent on id). |
| `project_list()` | List all projects. |
| `capability_create(project_id, alias, owner_persona)` | Create a capability under a project (id auto-assigned). |
| `capability_list(project_id)` | Capabilities under a project. |
| `unit_create(capability_id, alias, owner_persona, lane="business-change", api="n/a", ui="n/a")` | Create a unit under a capability (id auto-assigned); `api`/`ui` seed the surfaces. |
| `unit_list(capability_id)` | Units under a capability. |
| `workitem_create(type, fields)` / `workitem_update(id, fields)` / `workitem_get(id)` | Generic dict-in/out create / update (mutable fields) / read for any kind. |
| `status_get(id)` | Current status. |
| `status_transition(id, to, by, note="")` | Move through the type's status machine; freeze pins artifact refs. |
| `surface_transition(id, surface, to, by, note="")` | Advance a unit's `api`/`ui` engineering surface. |
| `ledger_read(id)` | Append-only history. |
| `tracker_get(id)` | Work-packages + activities and their last signals. |
| `workpackage_update(id, work_package, state, by, note="", refs=None)` | Record a work-package's state. |
| `activity_update(id, work_package, activity, state, by, note="")` | Record a skill's signal within a work-package. |
| `rollup_get(project_id)` | Derived status rollup over a project's capabilities. |
| `artifact_put(workitem_id, type, content)` | Store a spec document and record its ref. |
| `artifact_get(workitem_id, type, ref="")` | Read a document (latest or a given ref). |
| `artifact_list(workitem_id, prefix="")` | Recorded documents, optionally filtered by type prefix. |

---

## 12. Running, packaging & tests

- **Entry point**: console script `axworks-sor` → `axworks_sor.server:main` → `mcp.run()` (stdio). Also
  `python -m axworks_sor.server`.
- **Launch wrappers**: `run-server.sh` / `run-server.cmd`, registered in `../.mcp.json` by `configure.py`.
- **Packaging** (`pyproject.toml`): setuptools, `src/` layout; deps `mcp>=1.2.0,<2` + `pyyaml>=6.0`; dev extra
  `pytest`; `tracker_templates/*.json` bundled as package data; `requires-python >=3.10`.
- **Setup**: `python3 sor-mcp/configure.py` (6 steps) — Python ≥ 3.10 check, `.venv` + `-e .[dev]`, offline
  tests, `config.yaml`, **root provision** (`scripts/bootstrap_root.py`), and merge into `../.mcp.json`.
  Idempotent; `--force` overwrites config, `--no-install` skips venv/tests/provision.
- **Tests** (all runnable standalone with `PYTHONPATH=src`):
  - `tests/test_service.py` — service/model, tracker, surfaces, artifacts, rollup.
  - `tests/test_github_mapping.py` — the github body/label pure helpers.
  - `tests/test_projection.py` — the label/Projects-v2 projector seam.
  - `tests/mcp_client_smoke.py` — end-to-end MCP client smoke check.

---

## 13. Design notes & current limitations

- **Unit-only workflow over a full hierarchy.** The model keeps axworks2's Project→Capability→Unit; the workflow
  exercises only Units under the single root `AXW-C001`. Project/Capability tools exist for provisioning + parity.
- **Rule-free tracker.** The SoR records state the caller sets; it does not gate transitions on activity
  completion. Gates/rules are a deliberate future addition.
- **No `next_step`.** The orchestration axworks2 derived externally is not reproduced; the workflow sequences the
  five skills itself and reads `tracker_get` for progress.
- **Copy-store artifacts.** Each `artifact_put` stores a copy (local dir or spec-repo commit) and keeps versions;
  freeze pins the ref (spec-repo commit on github; no-op on local).
- **Single page of github issues.** `_search_type()` fetches 100 issues; pagination is a TODO if a type ever
  exceeds that.
- **Best-effort Projects v2 + sub-issues.** Board status and the issue hierarchy are wrapped and non-fatal; the
  issue body remains the source of truth with or without a provisioned board.
- axworks2's `sor-mcp` (`_backup/axworks2/`) is **untouched** — this is an adapted copy, not a link.
```
