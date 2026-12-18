# Tool A: Tasks

Total budget: **165 minutes of work + 15 minutes buffer = 180 minutes.** Each phase ends in a check you can run. Do not start a phase until the previous check passes. Requirement and test IDs refer to `requirements.md` and `design.md`.

## Progress

| Phase | Status | Notes |
|---|---|---|
| T0 | Done | Clean venv installs. `config.py` (os.environ only), `pytest.ini`, `main.py` and `GET /api/meta` done. The static mount is deferred to T4 (there is no `static/` yet). |
| T1 | Done | `loader.py`, `validation.py`, `store.py`, `context.py`; `GET /api/data-checks` done in T3. `python -m app.loader --report` shows 22/4/50/245 to 21/4/49/243 and 14 issues. |
| T2 | Done | `rules/rating.py`, `rules/flags.py`; golden values match `analysis/oracle_A.py` (21 of 21 comparisons). |
| T5 | Partly done | **Pre-session brief built** (`app/brief.py`, `GET /api/coachees/{id}/brief`, coach-only, computed, no note text). **Not built, by instruction:** the AI module (`ai_client.py`), AI-drafted GAS levels, and the AI panel. The tool runs fully without AI. |
| T4 | Done | `GET /` serves the page; `app/static/` holds `index.html`, `app.css` and `js/*.js` (no build step, no CDN). Role switch fed by `/api/subjects`. Coachee, coach, sponsor and partner views, caseload with sortable table and wellbeing alert, goal cards (depth bands and rating history), Data Checks with a handling filter, formula box on every score page. Tests: `test_ui_static.py`, `tests/js`, `test_ui_browser.py` plus `tools/ui_check.mjs` (48 browser checks). `/brief` and the AI panel belong to T5. |
| T3 | Done | `access.py`, `views.py`, `api.py`; routes: meta, subjects, pathway, caseload, notes, sponsor and partner overview, data-checks. Permission, privacy, canary and Data Checks tests. `/brief` and the AI routes belong to T5. |

| Phase | Minutes | Cumulative | Ends with |
|---|---|---|---|
| T0 Scaffold | 10 | 10 | server starts, `/api/meta` answers |
| T1 Load, validate, Data Checks data | 30 | 40 | A1–A15 and "None" tests pass |
| T2 Rules: rating, GAS, flags | 25 | 65 | golden-value tests pass |
| T3 API and role enforcement | 20 | 85 | permission and leak tests pass |
| T4 Frontend | 35 | 120 | 4-role click-through passes |
| T5 AI module, drafts, brief | 20 | 140 | AI-off and AI-on tests pass |
| T6 Docs, memo, demo, logs | 25 | 165 | fresh-install run and 2-minute demo |
| Buffer | 15 | 180 | rehearse the live "add a flag" change |

Decision gate at the end of T4 (120 min): if T4 is not finished, skip T5 except the T5.1 stub of `ai_client.py` (so the AI switch and module exist), and record the rest as "next". Cut order if behind: AI drafts, then the brief, then the partner split. Never cut: roles, privacy, Data Checks, tests for A1–A15.

---

## T0. Scaffold (10 min)

- T0.1 Scaffold already exists (`app/`, `tests/`, `requirements.txt` with loose ranges, `README.md`, `docs/`). Confirm it installs. (R14.1)
- T0.2 `config.py` with `AS_OF`, `DATA_DIR`, `AI_*` from environment. Never read the system date for calculations. (R14.3)
- T0.3 `main.py` with `/api/meta` and static file mount. One smoke test.
- T0.4 Install in a clean virtualenv to confirm the Python 3.15 install works (design risk 1).

**Check:** `python3 -m venv .venv`, `.venv/bin/pip install -r requirements.txt`, `.venv/bin/uvicorn app.main:app`, then `curl localhost:8000/api/meta` shows `as_of: 2026-12-10`, `ai_enabled: false`. `pytest -q` shows 1 passed.

## T1. Load, validate, Data Checks data (30 min)

- T1.1 `loader.py`: read the 4 CSVs with no NA conversion; `is_missing()` = empty or whitespace only. (R2.2, R2.5)
- T1.2 `validation.py`: dedupe, reference checks, date parsing, as-of and engagement-window checks, field checks, escalation normalisation, aggregated info records, invariants. One function per issue type, each returning `(kept, issues)`. (R3)
- T1.3 `store.py`: in-memory SQLite, `private_notes` in its own table, `sessions` without the note. (R10.1)
- T1.4 `GET /api/data-checks` returning raw issue records (role filter comes in T3).
- T1.5 Tests: `test_A1` to `test_A15`, `test_issue_count_and_invariants`, `test_source_files_unchanged`, and all four "None" regression tests. (design §9.1, §9.2)
- T1.6 Write the expected-output file `tests/golden.py` from design §9.3.

**Check:** `pytest tests/test_data_checks.py tests/test_none_regression.py -q` is green. A debug command (`python -m app.loader --report`) prints raw rows 22/4/50/245, kept 21/4/49/243, 14 issues.

## T2. Rules: rating, GAS, flags (25 min)

- T2.1 `rules/rating.py`: `valid_ratings`, `latest_rating`, `goal_trend` (latest minus previous, n/a under 2 ratings), `coachee_gas` (integer sum), `share_at_or_above_zero`. (R5, R6)
- T2.2 `rules/flags.py`: registry decorator plus five rule functions. (R7)
- T2.3 Tests: golden GAS values, goal latest and trend values (G005, G012, G025), the trend tests in design §9.1a, flags exactly as in §9.3, and `test_flag_registry` with a fixture flag.

**Check:** `pytest tests/test_rules.py -q` is green. Flags raised are exactly NO_SESSION_28D {CE05, CE12}, NO_RATING_CHANGE_3 {CE08}, LOW_COMMITMENTS {CE14}, ESCALATION {CE02, CE17}, OVER_CASELOAD {C04}.

## T3. API and role enforcement (20 min)

- T3.1 `access.py`: header resolution, scopes, `PERMISSIONS` dict, `require()`, per-role DTOs. (R9)
- T3.2 `api.py`: routes from design §6 except AI. Sponsor queries never select commitments, escalation or notes.
- T3.3 Data Checks filtering by role (R4.3); issue evidence never contains note text.
- T3.4 Tests: `test_matrix`, 401/403 cases, `test_sponsor_never_sees_private_note`, `test_non_coach_roles_no_note_or_alert`, `test_escalation_alert_coach_only`, `test_canary_note`, `test_every_resource_has_a_rule`.

**Check:** `pytest tests/test_permissions.py -q` is green. Manual: `curl -H "X-Role: sponsor" -H "X-Subject: Bank Beta|Head of function" localhost:8000/api/sponsor/overview` returns no `private_note`. The same call with the partner header on `/api/coachees/CE17/notes` returns 403.

## T4. Frontend (35 min)

- T4.1 Shell: role and subject selectors fed by `/api/subjects`, as-of date, AI status. (R9.1)
- T4.2 Coachee view and goal card (five levels, baseline, latest, trend value, SVG rating history, formula box). (R5, R6.3)
- T4.3 Coach view: caseload table with flag badges and reasons, coach caseload warning, escalation banner "Refer under the wellbeing protocol", coachee detail with private note. (R7.2, R8)
- T4.4 Sponsor view and partner view (all coaches, GAS summary with n, flags without escalation).
- T4.5 Data Checks screen with counts and before/after rows. (R4.1)
- T4.6 Text via `textContent`; no CDN; logical CSS properties. (N1, N2)

**Check:** manual click-through list, all must pass: (1) coachee CE08 sees own pathway and no flags. (2) coach C04 sees the escalation banner on CE17 and the over-caseload warning. (3) coach C01 sees the banner on CE02 only. (4) sponsor `Bank Beta|Head of function` sees goals and GAS, no notes, no flags. (5) partner sees all coaches and no escalation anywhere. (6) Data Checks shows 14 records. (7) Formula box visible on each GAS view. Also `pytest tests/test_static.py` (page returns 200, contains no external URLs).

## T5. AI module, drafts, brief (20 min)

- T5.1 `ai_client.py`: `is_enabled`, `AiInput`, `draft_gas_levels`, `_call_model`, `stub` provider, `openai_compatible` provider (configuration only; not exercised in the demo). (R11)
- T5.2 Draft table, create/approve/reject routes, overlay of approved levels, "Draft" label, approver and UTC time. Guards for AI off, escalated coachee, wrong coach.
- T5.3 `brief.py` and `/api/coachees/{id}/brief` with facts attached to each number. (R12.2)
- T5.4 Tests: all of design §9.5; run the whole suite twice (AI off and AI on with the stub). (R13.3)
- T5.5 UI: AI panel in coach goal view (hidden when AI is off) and the brief panel.

**Check:** `AI_ENABLED=0 pytest -q` and `AI_ENABLED=1 pytest -q` both green. With AI on, drafting levels for a CE08 goal shows a "Draft" label; approving shows the approving coach id and a UTC time. For a CE17 goal the server answers 409.

## T6. Docs, memo, demo, logs (25 min)

- T6.1 README (5 min): 3 run commands, what is built, what is left out and why (including Q-defaults), the role-switch limit, the AI switch.
- T6.2 Partner memo, one page (10 min): lead with the answer; what the tool does; what the data shows (21 of 21 at or above 0, which cannot separate good from poor coaching; 2 inactive coachees; 1 low-commitment coachee; 2 escalations; C04 over cap); top 3 risks (data quality, privacy by role switch only, no consent capture); next step.
- T6.3 Demo (5 min): record at most 2 minutes. Script: coach C04 caseload and the CE17 alert (20 s); GAS formula (15 s); sponsor view without notes (20 s); partner Data Checks showing the 14 issues (25 s); AI off vs on draft with Draft label and approval (25 s); close (15 s).
- T6.4 AI log (5 min): add the build-phase entries, including at least one real AI error, how it was caught and the test that now prevents it. Candidate from Phase 1: the `None` string read as null, now covered by `test_none_*`. Replace it with a real build-phase error if one occurs.

**Check:** in a fresh virtualenv, the README's three commands start the app and `pytest -q` is green. The recorded demo runs 120 seconds or less. The memo fits one page.

## Buffer (15 min)

Rehearse the live follow-up: add one new flag (for example "no sponsor check-in in the last 3 sessions") as a single function plus one test, in under 5 minutes. Use the rest to fix anything the checks above exposed.

---

## Traceability

| Requirement | Task | Test |
|---|---|---|
| R1, R2 | T1.1, T1.6 | `test_source_files_unchanged`, `test_none_*` |
| R3, R4 | T1.2, T1.4, T3.3, T4.5 | `test_A1`–`test_A15`, `test_issue_count_and_invariants` |
| R5, R6 | T2.1, T4.2 | golden GAS and goal tests |
| R7, R8 | T2.2, T4.3 | flag tests, `test_escalation_alert_coach_only` |
| R9, R10 | T3 | `test_matrix`, leak tests, `test_canary_note` |
| R11, R12 | T5 | §9.5 tests |
| R13 | all | `test_flag_registry`, both AI passes |
| R14 | T0, T6 | fresh-install check |

## Open items that need your answer before or during the build

The defaults in `requirements.md` §5 (Q1 to Q16) apply unless you change them. The ones that change numbers or visibility are:

1. **Q1** how a sponsor is scoped (default `bank + sponsor_role`).
2. **Q5** whether the partner may see escalation (default no).
3. **Q7** S0161 excluded as outside the engagement window (not in your decision list).
4. **Q2 and Q3** the exact meaning of "no rating change over 3 sessions" and the commitments window.
5. **Q9** AI blocked for escalated coachees (default yes).
