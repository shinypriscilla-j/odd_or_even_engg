# API Tasks — Odd or Even Number Checker

| | |
|---|---|
| **Project** | AXW — axworks3 |
| **Capability** | AXW-C001 — Features |
| **Unit** | AXW-C001-U001 — odd-or-even-checker |
| **Story** | As a user, I want to enter a whole number and check whether it is odd or even, so that I can quickly identify the type of number without calculating it myself (requirements § 1) |
| **Type** | API + UI — the UI side is in ui-tasks.md |
| **Repo** | Not recorded — Files name the component only |
| **Depends on units** | None |
| **Built from** | requirements.md (53d2dec) · api-design.md (v1.0.0, 0a93ec6) · no contracts/ file (API § 6: "–") |
| **Status** | Approved |
| **Approved by** | ArunVijay-VS, 2026-12-01 |

## Summary

One operation, `POST /odd-even-checks`, that validates one entry and returns its Even/Odd result sentence or the reason it was refused.
5 development tasks in 4 stages. Nothing blocked.
Size: pass — 12 development tasks across both files, 3 error codes, 15 decision-table rows.

> **How to read this.** Work the phases in order. In Development, each task is one commit with two subtasks to
> tick: Build and Unit test. Tasks in the same stage can run in parallel. Code review and Shoulder check are done
> once, for the whole unit.

## Build order

| Stage | Tasks |
|---|---|
| 1 | B01 |
| 2 | B02 · B03 |
| 3 | B04 |
| 4 | B05 |

## Error codes

| Code | Status | When | Message |
|---|---|---|---|
| `OEC-4001` | 400 | `number` absent, `null`, or empty after trimming (AC-02/Empty, BR-03) | "Please enter a number" |
| `OEC-4002` | 400 | `number` is neither a whole number nor a decimal — letters, symbols, `1e3`, `1,000`, `0x1F`, or not a JSON string (AC-02/Letters, AC-02/Symbols, BR-03) | "Please enter a valid number" |
| `OEC-4003` | 400 | `number` has a decimal point (AC-02/Decimal, AC-02/Decimal ending in zero, BR-03) | "Please enter a whole number" |

## Not needed for this unit

- Authentication — None, public; no `401` (API § 1, D-01).
- Rate limit — "–"; no `429` (API § 1).
- Idempotency key — No; the operation changes no state (API § 1).
- Contract file — OpenAPI spec "–"; types are written to match API § 3–§ 5 (API § 6).
- Downstream dependencies — None; no `502`/`504` (API § 7).
- Service levels — "–" (API § 7).
- Audit trail — N/A, no operation changes data (API § 8).

## 1 · Development

#### B01 Add the check request, result and error types
**Depends on:** none
**Covers:** FR-01, FR-02
**Source:** API § 3 Request Body Schema · API § 4 Response Body Schema · API § 5 Standard Error Response Format
**Files:** Odd or Even Checker service — request, result and error types

- [ ] **Build**
  - Request: `number`, string, required; JSON, `Content-Type: application/json`.
  - An absent, `null` or non-string `number` reaches validation (B02); request parsing never refuses it on its own.
  - Result: `number` (string), `parity` (`EVEN` | `ODD`), `message` (string). No id.
  - Error: `error` object with `code`, `message`, `field`, `correlationId`, `timestamp`.
- [ ] **Unit test** — the types' unit-test file
  - Each type serialises with exactly the fields and names in Build.
  - The API § 5 example error and the API § 4 example result round-trip unchanged.

#### B02 Refuse an empty, non-numeric or decimal entry
**Depends on:** B01
**Covers:** FR-02, BR-03, `OEC-4001`, `OEC-4002`, `OEC-4003`
**Source:** API § 3 `number` Constraints · API § 5 · D-02
**Files:** Odd or Even Checker service — entry validator

- [ ] **Build**
  - Remove spaces at both ends of `number` before any rule.
  - Rules run in this order; the first that matches wins.
  - 1 · absent, `null`, or empty after trimming → 400 `OEC-4001`.
  - 2 · an optional `+` or `-` followed by one or more digits 0–9 → accepted, any length (Q-03); passed to B03.
  - 3 · an optional sign, then digits with a single `.` (`4.5`, `4.0`, `.5`, `4.`) → 400 `OEC-4003`.
  - 4 · anything else, including letters, symbols, `1e3`, `1,000`, `0x1F`, or a value that is not a JSON string → 400 `OEC-4002`.
  - Every refusal names field `number` and carries no result.
- [ ] **Unit test** — the validator's unit-test file. AC-02 cases: B04. Boundaries Build doesn't spell out:

  | Input | Result | Covers |
  |---|---|---|
  | `number` absent | `OEC-4001` | BR-03 |
  | `null` | `OEC-4001` | BR-03 |
  | `"   "` | `OEC-4001` | BR-03 |
  | `".5"` · `"4."` · `"-4.5"` | `OEC-4003` | BR-03 |
  | `"4.5.1"` · `"1e3"` · `"1,000"` · `"0x1F"` · `"-"` · `"+-7"` | `OEC-4002` | BR-03 |
  | `7` (JSON number) | `OEC-4002` | BR-03 |
  | `"-0"` · a 23-digit number | accepted | FR-01 |

#### B03 Classify a whole number and write its result sentence
**Depends on:** B01
**Covers:** FR-01, BR-01, BR-02
**Source:** API § 4 Response Body Schema
**Files:** Odd or Even Checker service — parity classifier

- [ ] **Build**
  - `number` is written cleanly: no surrounding spaces, no `+`, no leading zeros.
  - A number equal to zero is written `0`, whatever its sign (`-0` → `0`).
  - `-007` → `-7`: the `-` of a non-zero number is kept.
  - `parity` is decided from the last digit only: 0, 2, 4, 6, 8 → `EVEN`; otherwise `ODD`. Zero and negatives follow the same rule.
  - Never converted to a fixed-size integer: a number of any length is classified.
  - `message` is `"<number> is an Even number"` or `"<number> is an Odd number"`, using the cleaned `number`.
- [ ] **Unit test** — the classifier's unit-test file. AC-01 cases: B04. Cases Build doesn't spell out:

  | Input | `number` | `parity` |
  |---|---|---|
  | `-007` | `-7` | `ODD` |
  | `-000` | `0` | `EVEN` |
  | `10` | `10` | `EVEN` |
  | 100 digits ending in `1` | the same 100 digits | `ODD` |

#### B04 Serve `POST /odd-even-checks`
**Depends on:** B02, B03
**Covers:** FR-01, FR-02, AC-01, AC-02, BR-03, `OEC-4001`, `OEC-4002`, `OEC-4003`
**Source:** API § 2 · API § 3 Headers · API § 4 · API § 5
**Files:** Odd or Even Checker service — check operation

- [ ] **Build**
  - `POST /odd-even-checks`, `Content-Type: application/json`; any caller, no `Authorization` (D-01).
  - Runs B02; when accepted, runs B03.
  - Success → `200 OK` with `number`, `parity`, `message`.
  - Refusal → `400` with `error.code`, `error.message` (from Error codes), `error.field` = `number`, `error.correlationId`, `error.timestamp`; no `parity` or `message` sentence.
  - `X-Correlation-ID`: the request's value, or one generated when absent; returned on every response.
  - Nothing is stored (OUT-01).
- [ ] **Unit test** — the operation's unit-test file — **Given** the service is running, **when** `POST /odd-even-checks` is sent with `{ "number": <Input> }` (AC-01) → `200 OK`:

  | Input | `number` | `parity` | `message` | Covers |
  |---|---|---|---|---|
  | `"8"` | `8` | `EVEN` | "8 is an Even number" | AC-01/Positive even |
  | `"7"` | `7` | `ODD` | "7 is an Odd number" | AC-01/Positive odd |
  | `"0"` | `0` | `EVEN` | "0 is an Even number" | AC-01/Zero |
  | `"-4"` | `-4` | `EVEN` | "-4 is an Even number" | AC-01/Negative even |
  | `"-3"` | `-3` | `ODD` | "-3 is an Odd number" | AC-01/Negative odd |
  | `"-0"` | `0` | `EVEN` | "0 is an Even number" | AC-01/Negative zero |
  | `" 7 "` | `7` | `ODD` | "7 is an Odd number" | AC-01/Surrounding spaces |
  | `"+7"` | `7` | `ODD` | "7 is an Odd number" | AC-01/Leading plus |
  | `"007"` | `7` | `ODD` | "7 is an Odd number" | AC-01/Leading zeros |
  | `"12345678901234567890123"` | `12345678901234567890123` | `ODD` | "12345678901234567890123 is an Odd number" | AC-01/Beyond standard integer range |

  **Refused** (AC-02) — each returns `400`, its code and message, `field` = `number`, and no result.

  | Input | Code | Covers |
  |---|---|---|
  | `""` | `OEC-4001` | AC-02/Empty |
  | `"abc"` | `OEC-4002` | AC-02/Letters |
  | `"#"` | `OEC-4002` | AC-02/Symbols |
  | `"4.5"` | `OEC-4003` | AC-02/Decimal |
  | `"4.0"` | `OEC-4003` | AC-02/Decimal ending in zero |

  - `X-Correlation-ID` sent → the same value returned, on a `200` and on a `400`.
  - `X-Correlation-ID` absent → one generated and returned, and equal to `error.correlationId` on a `400`.

#### B05 Log each check without the entry
**Depends on:** B04
**Covers:** FR-01, FR-02
**Source:** API § 8 Log Points · Mandatory Fields · Must NOT Be Logged
**Files:** Odd or Even Checker service — check operation logging

- [ ] **Build**
  - Request In — INFO: correlation ID, method, path, timestamp.
  - Request Validation — WARN: the code (`OEC-4001`, `OEC-4002` or `OEC-4003`) and field `number`.
  - Business Logic — INFO: check completed, with `parity` and the length in digits of the number.
  - Exception Handling — ERROR, on any unexpected failure: exception type, stack trace (internal only), correlation ID.
  - Response Out — INFO: correlation ID, status code, total latency.
  - Every entry carries `timestamp` (ISO 8601, UTC), `level`, `correlationId`, `service`, `environment`, `endpoint`, `statusCode`, `durationMs`, `message`.
  - Never log the raw `number` entry or the cleaned `number`.
  - Never log full request or response bodies, or any secret or token.
- [ ] **Unit test** — the logging unit-test file
  - A `200` and a `400` each write their log points once, at their level, with every mandatory field.
  - Entry `"12345678901234567890123"` → Business Logic logs length 23; no log entry contains the number.
  - An unexpected failure → one ERROR entry with the exception type and correlation ID.

## 2 · Unit test

- [ ] The full unit-test suite passes in one run.
- [ ] Every AC and decision-table row in Coverage has a passing unit test.

## 3 · Code review

| # | Check | Source | ✓ |
|---|---|---|---|
| 1 | `POST /odd-even-checks` takes `{ "number": string }` and returns `200` with `number`, `parity`, `message` | API § 2–4 | [ ] |
| 2 | `OEC-4001`, `OEC-4002`, `OEC-4003` are returned with status `400`, the exact message, `field` `number`, and no result | API § 5 | [ ] |
| 3 | The `number` rules run in the order 1–4, after trimming, with no length limit | API § 3 | [ ] |
| 4 | `X-Correlation-ID` is echoed, or generated when absent, on every response | API § 3 Headers | [ ] |
| 5 | Every log point is written at its level, with the mandatory fields | API § 8 | [ ] |
| 6 | The raw or cleaned `number`, full bodies, secrets and tokens are never logged | API § 8 Must NOT Be Logged | [ ] |
| 7 | Nothing out of scope is built: no number or result is stored | requirements § 2 Out · OUT-01 | [ ] |
| 8 | Every Development task has its unit tests in the same commit | § 1 | [ ] |

**Reviewed by:** — · **Date:** —

## 4 · Shoulder check (manual)

| AC | Show | Expect | ✓ |
|---|---|---|---|
| AC-01 Classify a whole number | `POST /odd-even-checks` with each AC-01 entry: 8, 7, 0, -4, -3, -0, " 7 ", +7, 007, 12345678901234567890123 | `200` with the row's Outcome as `message` (e.g. -0 → "0 is an Even number") | [ ] |
| AC-02 Refuse an invalid entry | `POST /odd-even-checks` with "", abc, #, 4.5, 4.0 | `400` `OEC-4001`; `OEC-4002`; `OEC-4002`; `OEC-4003`; `OEC-4003` — no result | [ ] |

**Checked by:** — · **With developer:** — · **Date:** —

## Coverage

| Requirement | Built by | Unit tested by | Shoulder check |
|---|---|---|---|
| FR-01 Classify a whole number | B01, B03, B04, B05 | B03, B04 | — |
| FR-02 Refuse an invalid entry | B01, B02, B04, B05 | B02, B04 | — |
| AC-01 Classify a whole number (10 rows) | B04 | B04 | ✓ |
| AC-02 Refuse an invalid entry (5 rows) | B04 | B04 | ✓ |
| BR-01 Even/Odd rule | B03 | B03, B04 | — |
| BR-02 Result sentence | B03 | B03, B04 | — |
| BR-03 Invalid entry refused | B02, B04 | B02, B04 | — |
| `OEC-4001` | B02, B04 | B02, B04 | — |
| `OEC-4002` | B02, B04 | B02, B04 | — |
| `OEC-4003` | B02, B04 | B02, B04 | — |

All requirements built and unit tested ✓

## Change log

| Date | Change | By |
|---|---|---|
| 2026-12-01 | v1 — initial tasks | ArunVijay-VS |
