# axworks-sor — System of Record (local MCP server)

axworks2's `sor-mcp` brought over wholesale: the `Adapter` interface, append-only ledger, seeded tracker,
legal status transitions, surfaces, and the **Project → Capability → Unit** model — unchanged (the package is
renamed `aidlc_sor → axworks_sor`; the server stays `axworks-sor`). The axworks3 workflow drives the **Unit**
level only: `configure.py` auto-provisions one root project+capability (`AXW` / `AXW-C001`) and every feature is a
**Unit** created under it (id `AXW-C001-U001`).

## Setup (once per machine)
```sh
cd axworks3
python3 sor-mcp/configure.py        # venv + deps + offline tests + config.yaml + root provision + ../.mcp.json
claude                               # from axworks3/ — approve the 'axworks-sor' project server
```
Windows: `py sor-mcp\configure.py`. Local backend needs no token.
Check: ask Claude "list units" (`unit_list AXW-C001`), or `cd sor-mcp && .venv/bin/python tests/mcp_client_smoke.py`.
Offline tests: `PYTHONPATH=src python3 tests/test_service.py` (also `test_github_mapping.py`, `test_projection.py`).
Re-provision the root by hand: `cd sor-mcp && .venv/bin/python scripts/bootstrap_root.py`.

## What it records (local backend)
| Thing | Where |
|---|---|
| project/capability/unit records, status, ledger, tracker | `sor-mcp/sor-data/sor.json` (gitignored — per machine) |
| spec documents (artifacts) | `sor-mcp/sor-data/artifacts/<unit-id>/<type>` — a copy in the SoR store, addressed by `(unit-id, type)` |
| freeze pin | artifact refs pinned at `handed-off` (`current_spec_ref`; a no-op on the local backend) |

## Backends
Two backends behind one `Adapter` interface — everything above the adapter (model, ledger, tracker,
status machine, tools) is identical; only where the record and artifacts live changes. Select with
`backend:` in `config.yaml` (see `config.example.yaml`).

| | `backend: local` (default) | `backend: github` |
|---|---|---|
| records + ledger | `sor-data/sor.json` | tracker-repo **issues** (record + ledger in a `<!-- sor:data -->` body block; `status:`/`kind:` labels; optional best-effort Projects v2; sub-issue hierarchy) |
| spec artifacts | `sor-data/artifacts/<unit-id>/…` | the spec repo via the Contents API |
| token | none | `GITHUB_TOKEN` (passed through `.mcp.json` `env`) |

To use github: set `backend: github`, fill the `github:`/`repositories:` block in `config.yaml`,
`export GITHUB_TOKEN=…`, re-run `configure.py` (provisions the root as issues), and re-open Claude Code.

## Unit lifecycle (the spec workflow)
`draft` (created) → `framed` (requirements) → `designed` (design) → `ready` (readiness passed) →
`handed-off` (human approval; freezes the spec). `building → verified → accepted` and the `amending` loop are the
engineering phase (not driven by the current five skills). Any state → `blocked` / `withdrawn`.

Tracker work-package `unit-spec`: `ba-unit-intent · ba-unit-requirements · architect-unit-design ·
architect-unit-tasks · ba-unit-readiness · spec-approval` — each `pending | success | warning | blocking | n/a`.

## Tools
Units: `unit_create · unit_list`. Any work item: `workitem_create · workitem_update · workitem_get · status_get ·
status_transition · surface_transition · ledger_read`. Tracker: `tracker_get · workpackage_update ·
activity_update`. Artifacts: `artifact_put · artifact_get · artifact_list`. Also `project_create · project_list ·
capability_create · capability_list · rollup_get` (root provisioning / parity — the workflow uses units only).

## Layout
```
src/axworks_sor/
  enums.py  types.py  errors.py  config.py  trackers.py          # from axworks2
  bootstrap.py                                                    # root project+capability ids (AXW / AXW-C001)
  model/{work_item,project,capability,unit}.py                   # the WorkItem hierarchy (axworks2)
  adapters/{base,local,github,github_client,projection}.py       # local + github backends (axworks2)
  service.py  server.py                                          # FastMCP stdio server 'axworks-sor'
  tracker_templates/{project,capability,unit}.json               # unit.json reconciled to the 5 skills
scripts/bootstrap_root.py                                        # idempotent root provision (run by configure.py)
tests/{test_service,test_github_mapping,test_projection,mcp_client_smoke}.py
```
Everything above the `Adapter` interface is backend-agnostic.
