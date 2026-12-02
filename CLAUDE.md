# axworks3 — simplified engineering spec

One feature = one **Unit** in the `axworks-sor` System of Record, with four spec documents —
`intent.md → requirements.md → design.md (+ contracts/) → tasks.md` — held **as artifacts in the SoR store**
(there is no `docs/specs/` tree). Skills in `.claude/skills/`, standards in `.claude/knowledge/standards/`.
The skills are self-contained — each embeds the document skeleton it produces.

- **SoR model (from axworks2, unchanged):** Project → Capability → Unit. The axworks3 workflow drives the **Unit**
  level only. `sor-mcp/configure.py` (`python3 sor-mcp/configure.py`) stands up the server and auto-provisions one
  root project+capability (`AXW` / `AXW-C001`); every feature is a Unit created under `AXW-C001` (id `AXW-C001-U001`).
- **Skill pattern:** every `SKILL.md` has the same five parts: Persona, Cognitive, Knowledge, Execution flow,
  Guardrails. Persona and Cognitive come from `.claude/personas/<persona>-persona.md`; Knowledge and Guardrails come
  from `.claude/agent/<persona>-agent.md`; only the Execution flow is written in the skill. See `.claude/knowledge/skill-pattern.md`.
- **No orchestrator, no `next_step`.** Run the five skills in order (ba-unit-intent →
  ba-unit-requirements → architect-unit-design → architect-unit-tasks → ba-unit-readiness); `tracker_get(<unit-id>)` shows which
  activities have signalled. Each skill records its signal to the `unit-spec` work-package via
  `activity_update(<unit-id>, "unit-spec", <skill>, <signal>, …)`.
- **Artifacts:** each skill stores its document with `artifact_put(<unit-id>, "<type>", <content>)` and reads
  prior ones with `artifact_get`. `ba-unit-readiness` is read-only (no artifact).
- **Status flow (Unit lifecycle):** `draft` (created) → `framed` (requirements) → `designed` (design) →
  `ready` (readiness passed) → `handed-off` (human approval; freezes the spec). `architect-unit-tasks` records
  its signal without advancing status.
- R-IDs are permanent. Requirements say what; design says how; tasks say in what order.
- axworks2 (`_backup/axworks2/`) is untouched — `sor-mcp/` is its SoR brought over wholesale (package renamed
  `aidlc_sor → axworks_sor`, server kept as `axworks-sor`); the skills are adapted copies.
