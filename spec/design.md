# Tool A: Design

Companion to `requirements.md` (R-numbers, D-numbers and Q-numbers refer to it). Spec only. The code blocks are interface sketches, not implementation.

## 1. Architecture

```
/app                      FastAPI package (code goes here in Phase 3)
  main.py                 app factory, static files, router wiring
  config.py               AS_OF, DATA_DIR, AI_* settings (read once, injected)
  loader.py               CSV -> raw records (no interpretation)
  validation.py           checks -> clean records + Issue list (one function per issue type)
  models.py               dataclasses: Coachee, Coach, Goal, Session, Issue, FlagResult, DTOs
  store.py                in-memory SQLite, repository functions (the only SQL)
  rules/
    rating.py             latest rating, trend, goal/coachee GAS, share >= 0
    flags.py              flag registry + one function per flag
  access.py               role/subject resolution, scope, PERMISSIONS matrix, guard() dependency
  views.py                per-role response models (extra=forbid allowlists) and their builders
  context.py              RuleContext (store + as-of) and build_context()
  api.py                  routes (thin: guard -> view builder)
  ai_client.py            the only module that talks to a model
  brief.py                pre-session brief (deterministic text from computed facts)
  static/                 index.html, app.js, style.css (no build step, no CDN)
/tests                    pytest
/data/toolA_coaching      read-only input (never written)
README.md
```

Request flow: `HTTP -> access.resolve(role, subject) -> scope (set of coachee_ids) -> repository -> rules -> role serializer -> JSON`. Rules never see the role. Serializers never compute. This keeps the privacy boundary in one place.

Technology: Python 3.11 or later, FastAPI, uvicorn, `sqlite3` in memory, pytest, httpx (test client). Package version ranges are deliberately loose (see `docs/DECISIONS.md`). Checked on the development machine: Python 3.15.2 with FastAPI 0.141.1 and pydantic 2.13.5 already installed; pytest is not installed and comes from `requirements.txt`.

## 2. Data model (in-memory SQLite, rebuilt at every start)

| Table | Key columns | Notes |
|---|---|---|
| `coachees` | coachee_id, display_name, bank, sub_sector, location, function, role_type, nationalisation_track, coach_id, sponsor_role, engagement_start, engagement_end | 21 rows after dedupe. `nationalisation_track` stored as TEXT, value `'None'` is a normal string. |
| `coaches` | coach_id, coach_name, languages, max_active_coachees | 4 rows |
| `goals` | goal_id, coachee_id, goal_statement, competency, level_m2 … level_p2, baseline_rating (nullable) | 49 rows |
| `sessions` | session_id, goal_id, coachee_id, session_date (ISO), gas_rating (nullable), rating_valid, commitments_made, commitments_kept, commitments_valid, sponsor_checkin, escalation (Y/N), source_line | 243 rows. **No `private_note` column.** |
| `private_notes` | session_id, note | Only table that holds note text. Read by one repository function used by one route. |
| `issues` | issue_id, code, severity, file, line, row_key, field, message, handling, effect, coachee_id (nullable) | 14 rows (R3.2) |
| `ai_drafts` | draft_id, goal_id, kind, levels_json, status (Draft/Approved/Rejected), provider, model, created_at, approver, approved_at | Overlay only. Never exported to CSV. |
| `level_overrides` | goal_id, levels_json, draft_id | Created on approval. |

Two parallel structures are kept: raw rows (for counts) and clean rows (for use). `source_line` links every clean row to its CSV line so Data Checks can cite it.

## 3. Loading and validation pipeline (`loader.py`, `validation.py`)

Order matters. Each step is a small pure function that takes records and returns `(kept_records, [Issue])`.

1. **read**: `csv.DictReader(newline="")` with `utf-8-sig`. No NA conversion. Missing means `value.strip() == ""` only (R2.2, D6).
2. **dedupe** (A1): exact duplicates inside `coachees`, and any other file, are dropped, one issue per duplicate group. Same key with different content: quarantine all (R3.3).
3. **reference checks** (A2, A4): goals whose `coachee_id` is not in coachees (G050 / CE99) are QUARANTINED, listed on Data Checks, and excluded from GAS. Sessions whose goal is unknown or whose `coachee_id` differs from the goal's are QUARANTINED. Coachees whose `coach_id` is not in coaches (CE21 / C05) are kept, stay in GAS, and get a FLAGGED issue on Data Checks; no coach scope contains them.
4. **date parsing** (A9, A10, A11): `parse_date(s)` tries ISO, then `DD/MM/YYYY`; a DD/MM parse adds a CORRECTED issue; failure makes the row EXCLUDED_ROW. Then `session_date > AS_OF` is EXCLUDED_ROW (A10). Then outside the coachee's engagement window is EXCLUDED_ROW (A11).
5. **field checks** (A5–A8, A12): rating must be an integer −2..+2 (else EXCLUDED_FIELD, A6/A7); `commitments_kept <= commitments_made` and both non-negative integers (else EXCLUDED_FIELD, A8); baseline blank is FLAGGED (A5); escalation is normalised (A12).
6. **info checks** (A13–A15): aggregated FLAGGED records for baseline wording (12 goals), `None` tracks (11 coachees) and the note-bearing escalation row S0190.
7. **split**: `private_note` goes to `private_notes`; the `sessions` table never contains it.
8. **assert invariants**: for each file, `raw_rows == kept + deduped + quarantined + excluded`, and every removed or changed row has an issue. If not, start-up fails loudly (never silent).

Issue evidence for A13 reads "session S0190 is escalated; note text withheld". The note text is never placed in an issue.

### Handling table (the contract tests check)

| ID | Code | Handling | Scope of exclusion |
|---|---|---|---|
| A1 | DUPLICATE_ROW | DEDUPED | whole row |
| A2 | UNKNOWN_COACH | FLAGGED, listed on Data Checks (partner view) | none (coachee kept, stays in GAS) |
| A4 | ORPHAN_GOAL | QUARANTINED, listed on Data Checks | goal and its sessions; excluded from GAS |
| A5 | BASELINE_MISSING | FLAGGED | none |
| A6 | RATING_OUT_OF_RANGE | EXCLUDED_FIELD | rating only |
| A7 | RATING_BLANK | EXCLUDED_FIELD | rating only |
| A8 | COMMITMENTS_INCONSISTENT | EXCLUDED_FIELD, listed on Data Checks | commitments only: excluded from the commitments ratio and displayed totals; rating still used |
| A9 | DATE_FORMAT_DDMMYYYY | CORRECTED | none |
| A10 | SESSION_AFTER_AS_OF | EXCLUDED_ROW | whole row |
| A11 | SESSION_OUTSIDE_ENGAGEMENT | EXCLUDED_ROW | whole row |
| A12 | ESCALATION_FLAG_NONCANONICAL | CORRECTED | none |
| A13 | ESCALATION_NOTE_SENSITIVE | FLAGGED | none |
| A14 | BASELINE_LEVEL_WORDING | FLAGGED (info, aggregated) | none |
| A15 | NONE_STRING_TRACK | FLAGGED (info, aggregated) | none |

## 4. Roles, subjects and the permission matrix (`access.py`)

**Identity.** Each request sends `X-Role` and `X-Subject`. The server validates the pair against the data:

| Role | Subject | Scope (set of coachee_ids) |
|---|---|---|
| coachee | a `coachee_id` | that coachee only |
| coach | a `coach_id` present in coaches.csv | coachees whose `coach_id` equals the subject |
| sponsor | `"<bank>\|<sponsor_role>"` (a pipe joins the two parts) | coachees with that bank and sponsor_role (Q1) |
| partner | `"partner"` | all coachees |

Missing headers, an unrecognised role, or a blank subject: 401 `{"detail":"unauthenticated"}`. Unknown subject for the role (including coach `C05`, who is not in coaches.csv), a resource the role may not use, or a coachee outside the scope: 403 `{"detail":"forbidden"}` and nothing else. Only the partner gets 404 for a coachee or coach that does not exist. No error body echoes the request. The role switch is not authentication (R9.4).

**Matrix** (✔ allowed, ✖ never present in the response):

| Resource | coachee | coach | sponsor | partner |
|---|---|---|---|---|
| Pathway (goals, 5 levels, baseline, latest, trend) | own ✔ | own caseload ✔ | scope ✔ | all ✔ |
| Coachee GAS and formula | own ✔ | caseload ✔ | scope ✔ | all ✔ |
| Share at or above 0 | own n/a | caseload ✔ | scope ✔ | all ✔ |
| Commitments made and kept (counts) | own ✔ | caseload ✔ | ✖ | all ✔ |
| Flags NO_SESSION_28D, NO_RATING_CHANGE_3, LOW_COMMITMENTS | ✖ | caseload ✔ | ✖ | all ✔ |
| Flag OVER_CASELOAD (coach level) | ✖ | own coach ✔ | ✖ | all coaches ✔ |
| ESCALATION flag and alert text | ✖ | own coachees ✔ | ✖ | ✖ |
| `escalation_flag` field | ✖ | own ✔ | ✖ | ✖ |
| `private_note` | ✖ | own coachees ✔ | ✖ | ✖ |
| Data Checks | ✖ | own coachees' issues (incl. escalation-related) + file-level, count-only wording for aggregates ✔ | ✖ | all except escalation-related issues (A12, A13, X5) ✔ |
| Pre-session brief | ✖ | own coachees ✔ | ✖ | ✖ |
| AI level drafts: create, edit, approve, reject | ✖ | own goals ✔ (not for escalated coachees) | ✖ | ✖ |
| Approved AI levels (read) | own ✔ | own ✔ | scope ✔ | all ✔ |
| Unapproved drafts (read) | ✖ | creator ✔ | ✖ | ✖ |
| Meta (as-of, AI on/off, formula text) | ✔ | ✔ | ✔ | ✔ |

Notes: CE21 (coach C05 missing) is in the partner scope and in the sponsor scope `Bank Alpha|Head of function`, and in no coach scope. Issue A2 is visible to the partner only; issue A4 (no coachee exists) counts as file-level and is visible to coaches and the partner.

The matrix is a single Python dict `PERMISSIONS[(role, resource)] -> scope rule`. The routes call `require(role, resource)`; the tests iterate over the same dict, so a new resource without a rule fails the "every resource has a rule" test.

**Serialisation by allowlist.** Each role has its own pydantic response models in `views.py` (`CoacheePathwayView`, `CoachPathwayView`, `SponsorPathwayView`, `PartnerPathwayView`, and the caseload, notes, overview and Data Checks models), all with `extra="forbid"`. A field not declared on a model cannot be emitted, and a builder that passes one fails at once. The sponsor models have no commitments, flags, alert, escalation or note field at all.

**Narrow data reads.** The data layer exposes column-limited reads (`rating_rows`, `commitment_rows`, `session_dates`, `escalation_rows`) so a request selects only what its role needs. A sponsor request reads rating columns only: no commitments, escalation flag, sponsor check-in or note is selected. Flags a role may not see (ESCALATION for the partner) are not evaluated at all (`REGISTRY.evaluate(role=...)`). Note text is read by one store method, called from one view function, used by one route (`/notes`). Tests record the SQL to prove this.

## 5. Rule functions (`rules/`)

### 5.1 Rating and GAS (pure functions of clean records and `AS_OF`)

```text
valid_ratings(goal_id) -> list[(date, session_id, rating)]    # included sessions, valid ratings, date <= AS_OF, sorted by (date, session_id)
latest_rating(goal_id) -> int | None                            # last item (D1)
goal_trend(goal_id) -> Trend(history[], baseline|None, delta|None)   # delta = last valid rating - previous valid rating; None ("n/a") when fewer than 2 valid ratings; baseline is not used
coachee_gas(coachee_id) -> Gas(sum:int, n_goals:int, mean:Fraction|None)
share_at_or_above_zero(coachee_ids) -> Share(numerator, denominator, pct|None)   # numerator counts coachees with sum >= 0
```

Trend rule (D11): `delta = ratings[-1] - ratings[-2]` over the same ordered valid ratings used for `latest_rating`. `history` and `baseline` exist only to draw the "rating history" chart.

`mean` is computed as an exact fraction and rounded only for display (2 decimals). Zero goals with a rating gives `None` ("n/a").

### 5.2 Flags: one function per flag (R7.3)

Every flag is a function with the same signature, registered by a decorator. The caseload view, the brief and the partner overview all loop over the registry, so adding a flag touches one function only.

```text
@flag(code="NO_SESSION_28D", level="coachee", visible_to={"coach","partner"})
def no_session_28d(ctx: RuleContext, coachee_id) -> FlagHit | None

FlagHit: reason (plain text), facts (dict of the numbers behind it)
FlagResult (built by the registry): code, level, subject_id, severity, reason, facts, visible_to
RuleContext: store (read-only), as_of
```

| Function | Level | Rule |
|---|---|---|
| `no_session_28d` | coachee | `(AS_OF - latest included session date).days > 28`, or no included session |
| `no_rating_change_3` | coachee (facts list the goal ids) | for any goal with ≥3 valid ratings, the last 3 are equal |
| `low_commitments` | coachee | `kept/made < 0.5` summed over sessions with `commitments_valid`, made > 0 |
| `escalation` | coachee | any included session with escalation `Y`; `visible_to={"coach"}` only |
| `over_caseload` | coach | count of active coachees with this `coach_id` > `max_active_coachees`; `visible_to={"coach","partner"}` |

`visible_to` is enforced when serialising, and a test confirms the `escalation` flag never appears in partner, sponsor or coachee output.

### 5.3 Pre-session brief (`brief.py`)

Template text filled from computed facts: GAS with n, each goal's baseline → latest and trend (latest minus previous, or n/a), days since last session, kept %, active flags with reasons, last sponsor check-in date. No model call. Every figure carries its source function name in the response (`facts`) so each number is traceable.

## 6. API

All routes need `X-Role` and `X-Subject`, except `/api/meta`, `/api/subjects` and static files.

| Route | Roles | Returns |
|---|---|---|
| `GET /api/meta` | any | as_of, ai_enabled, GAS formula text, version |
| `GET /api/subjects?role=` | any | selectable ids and display names only (for the role switch) |
| `GET /api/coachees/{id}/pathway` | all four, within scope | goals, levels, baseline, latest, trend, GAS |
| `GET /api/coach/caseload` | coach (own; another `?coach_id=` is 403), partner (all coaches, or `?coach_id=`; unknown id is 404) | coachees with GAS, last session, flags; coach-level flag; alert for the coach only |
| `GET /api/coachees/{id}/notes` | coach (own) | private notes and escalation alert |
| `GET /api/coachees/{id}/brief` | coach (own) | pre-session brief |
| `GET /api/sponsor/overview` | sponsor | scope coachees with GAS, share at or above 0 |
| `GET /api/partner/overview` | partner | all coaches (caseload, over-cap), GAS summary, flags except ESCALATION |
| `GET /api/data-checks` | coach, partner | issues filtered by role, counts, before/after rows |
| `POST /api/goals/{id}/ai-levels` | coach (own, AI on) | creates a Draft |
| `POST /api/ai-drafts/{id}/approve` | coach (creator) | approves edited levels; records approver and time |
| `POST /api/ai-drafts/{id}/reject` | coach (creator) | marks Rejected |

When AI is off, the two AI POST routes return 404 `{"ai":"disabled"}` and `/api/meta` says so. The UI hides the AI controls.

## 7. AI module (`ai_client.py`)

```text
is_enabled() -> bool                                            # reads AI_ENABLED once
draft_gas_levels(inp: AiInput) -> DraftLevels | AiError          # the only public call
AiInput(goal_statement: str, competency: str)                    # no other fields exist
DraftLevels(level_m2, level_m1, level_0, level_p1, level_p2, provider, model)
_call_model(prompt: str) -> str                                  # the only function that does I/O
```

- Providers: `stub` (default, deterministic templates from the statement, no network) and `openai_compatible` (URL, key and model from environment, so a regional host can be used).
- The prompt builder accepts only `AiInput`. Session data, notes and names cannot be passed in, which meets D9 by construction.
- Output check: exactly five non-empty strings within a length limit, else `AiError` and nothing stored.
- Draft lifecycle: `Draft` (shown with a "Draft" label, provider, model, time) → coach edits → `Approved` (approver = coach subject id, `approved_at` UTC, real clock) or `Rejected`. Only approved levels reach other roles, as an overlay labelled "Coach-approved, AI draft".
- Guards: AI off → 404; goal of an escalated coachee → 409 (Q9); coach not assigned → 403.
- Network isolation test: with AI off, a socket-blocking fixture proves no connection is attempted.

## 8. Frontend (plain HTML/JS)

Single page, no build step. Top bar: role select, subject select, as-of date, AI status, "Data Checks" link. Views:

Built as `app/static/index.html`, `app.css` and `js/{main,api,dom,format,icons,goal,pages}.js`; served at `/` with a strict CSP. Hash routes: `#/`, `#/coachee/<id>`, `#/data-checks`. The look is recorded in `DESIGN.md`.

- **Coachee**: my pathway, my GAS with formula, my commitments.
- **Coach**: caseload table (flags as badges with reasons, GAS, days since last session), coach caseload warning, escalation alert banner "Refer under the wellbeing protocol" on affected rows, coachee page (pathway, private note, brief, AI draft panel).
- **Sponsor**: scope list and pathway; no notes, flags or commitments.
- **Partner**: all coaches' caseload, overall GAS and share at or above 0 with n, flags (without escalation), Data Checks.
- Goal card: five levels as a vertical scale with the baseline and latest markers, the trend value (latest minus previous, or n/a), and an inline SVG "rating history".
- Formula box on every GAS view: "GAS = sum of latest goal ratings ÷ goals with a rating. Share ≥ 0 = coachees with GAS ≥ 0 ÷ coachees with a GAS. As of 2026-12-10. n = …".
- All dynamic text uses `textContent`. Layout uses logical CSS properties (`margin-inline-start`) so RTL can be added later.

## 9. Test plan

Run with `pytest -q`. A conftest builds the app from the real CSVs in `/data` (read-only) and also from small fixture CSVs. Golden values come from the independent Phase 2 oracle (`analysis/oracle_A.py`); tests hard-code them and do not import the oracle.

### 9.1 One test per planted error (section A of DATA_ISSUES.md)

| Test | Issue | Assertion |
|---|---|---|
| `test_A1_duplicate_coachee_deduped` | A1 | CE07 appears once; 21 coachees; issue DUPLICATE_ROW cites lines 8 and 23; C02 caseload is 5 |
| `test_A2_unknown_coach_flagged` | A2 | CE21 present and counted in GAS (21 coachees with a GAS); issue UNKNOWN_COACH is on Data Checks for the partner and absent for every coach; every coach request for CE21 returns 403; partner and the sponsor for Bank Alpha / Head of function can open CE21; CE21 not in any caseload count |
| `test_A3_c04_over_caseload` | A3 | OVER_CASELOAD raised only for C04 with facts 6 > 4 |
| `test_A4_orphan_goal_quarantined` | A4 | G050 absent from goals, pathways and every GAS figure; 49 goals; issue ORPHAN_GOAL is listed on Data Checks (coach and partner) |
| `test_A5_missing_baseline` | A5 | G005 baseline is `None`, displayed "missing"; issue present; trend is still +1 (2 minus 1) because the baseline is not used |
| `test_A6_rating_out_of_range` | A6 | S0023 rating not in any trend; G005 ratings are [0,0,1,2], latest 2; session still counts for commitments (made 4, kept 3) |
| `test_A7_blank_rating` | A7 | S0058 rating excluded; G012 ratings [-2,-1,0,0], latest 0 |
| `test_A8_kept_exceeds_made` | A8 | S0092 excluded from the commitments ratio and displayed totals; CE09 ratio is 42/50 = 0.84 (not 47/53); the rating from S0092 (1) is still used; issue is listed on Data Checks |
| `test_A9_ddmmyyyy_corrected` | A9 | S0212 date is 2026-09-22; CORRECTED issue; session sorted in the right position for G043 |
| `test_A10_future_session_excluded` | A10 | S0125 absent from `sessions`; G025 latest is 1 and ratings [0,0,1,1]; CE11 GAS is 0.5 |
| `test_A11_before_engagement_excluded` | A11 | S0161 absent; CE15 has 14 included sessions |
| `test_A12_escalation_yes_normalised` | A12 | S0014 escalation is `Y`; coach C01 sees the alert for CE02; issue CORRECTED |
| `test_A13_note_text_never_in_issues` | A13 | issue for S0190 exists; its serialised text has no "wellbeing"; the coach C04 notes endpoint does return the note |
| `test_A14_baseline_wording_info` | A14 | one aggregated info issue listing 12 goals |
| `test_A15_none_track_info` | A15 | one aggregated info issue listing 11 coachees |
| `test_A16_business_signals` | A16 | flags: CE14 LOW_COMMITMENTS (5 of 35); CE05 and CE12 NO_SESSION_28D (40 days) |
| `test_issue_count_and_invariants` | R3.2, R1.4 | exactly 14 issue records; raw = kept + removed per file (22/4/50/245 → 21/4/49/243); each removed row has an issue |
| `test_source_files_unchanged` | R1.2 | SHA-256 of the four CSVs equals the values in the test (listed below), before and after the run |

SHA-256 values recorded at spec time (2026-12-16):

| File | SHA-256 |
|---|---|
| coachees.csv | `16909177a627b0c71c716e34ab7e9dfdbd1a041dfd477507d2d53393f3658d4c` |
| coaches.csv | `0e295a01b2e2b13a6ed86b379a5e9b90524e7feb54ba6ecf17b325577b11d300` |
| goals.csv | `0ec7714cbefdfe3d47bb26ee09a78e787edd0dd7aae9c9cf055f42e59ba592c6` |
| sessions.csv | `9b81a4b6db3e77804f53a551f6e5f79d81c9667bfb4e8e2debcc715197c591ab` |

### 9.1a Trend rule tests

- `test_trend_latest_minus_previous`: G005 → +1, G012 → 0, G025 → 0, G017 and G018 → 0.
- `test_trend_na_with_fewer_than_two_valid_ratings`: fixture goal with 0 and with 1 valid rating returns "n/a"; a goal with a baseline and 1 valid rating is still "n/a".
- `test_trend_ignores_excluded_ratings`: S0023 (3), S0058 (blank) and S0125 (future) never change a trend.

### 9.2 Regression test for the "None" parsing bug

Phase 1 bug: a profiler counted the text `None` as null (reported 11 nulls for `nationalisation_track`).

- `test_none_string_is_not_null`: load the real data; all 11 rows with `None` have `track == "None"` and `isinstance(track, str)`; the track counts are `{"None": 11, "Emiratisation": 6, "Saudisation": 4}` with no null entry.
- `test_is_missing_only_empty`: `is_missing("")` and `is_missing("  ")` are true; `is_missing("None")`, `"NA"`, `"N/A"`, `"null"` are false.
- `test_none_survives_sqlite_roundtrip_and_api`: the pathway API returns `"None"` as a string for a None-track coachee, and the stored column is TEXT.
- `test_no_pandas_na_defaults` (guard): the loader module does not import pandas and does not pass `na_values` or `keep_default_na`.

### 9.3 Golden results (hard-coded in tests)

| Quantity | Value |
|---|---|
| Included sessions | 243 of 245 (S0125 and S0161 excluded) |
| Coachees with a GAS | 21 |
| Share at or above 0 | 21 of 21 (100%) |
| Mean of coachee GAS | 1.17 (1.1667) |
| Coachee GAS spot values | CE01 1.50, CE03 1.67, CE08 0.00, CE09 1.33, CE11 0.50, CE14 1.00 |
| Goal latest and trend | G005: latest 2, trend +1. G012: latest 0, trend 0. G025: latest 1, trend 0. G017, G018: trend 0 |
| Commitments ratio | CE14 5/35 (0.14). CE09 42/50 (0.84), S0092 excluded |
| Distribution of latest goal ratings | +2: 23, +1: 12, 0: 14 (49 goals) |
| Flags | NO_SESSION_28D: CE05, CE12. NO_RATING_CHANGE_3: CE08 (G017, G018). LOW_COMMITMENTS: CE14. ESCALATION: CE02 (C01), CE17 (C04). OVER_CASELOAD: C04. Nothing else. |
| Caseloads (active, deduped) | C01 5, C02 5, C03 4, C04 6, C05 (not in coaches.csv) 1 |
| Role split (info) | finance 11 coachees, non-finance 10 |

### 9.4 Permission and leak tests

- `test_matrix`: parameterised over every role × resource × subject (in scope and out of scope) against `PERMISSIONS`. Out of scope is 403 with an empty detail.
- `test_missing_headers_401`, `test_unknown_subject_403`.
- `test_sponsor_never_sees_private_note`: call every GET endpoint as every sponsor subject; assert the JSON text has no `private_note`, "Private coach note", "wellbeing concern", `escalation`, "Refer under the wellbeing protocol".
- `test_non_coach_roles_no_note_or_alert`: same assertions for coachee and partner on all endpoints, including Data Checks and error bodies.
- `test_escalation_alert_coach_only`: alert text present for C01 on CE02 and for C04 on CE17; absent for every other (role, subject).
- `test_canary_note`: a fixture CSV with a unique canary in `private_note`; the canary appears only in the owning coach's notes response, never in other responses, logs or AI prompts.
- `test_every_resource_has_a_rule`: guards the matrix when a route is added.

### 9.5 AI tests

- `test_ai_off_full_app`: with `AI_ENABLED=0`, every non-AI route works; AI routes return 404; no socket opened (network blocked).
- `test_ai_input_has_only_two_fields`: `AiInput` fields equal `{goal_statement, competency}`.
- `test_ai_prompt_never_contains_note`: with AI on and the canary fixture, captured prompts contain no canary and no session data.
- `test_ai_draft_label_and_approval`: stub draft has status Draft; unapproved draft invisible to other roles; approval stores approver and a UTC timestamp; only the creating coach can approve; edit before approval is saved.
- `test_ai_blocked_for_escalated_coachee`: 409 for goals of CE02 and CE17.
- `test_ai_output_validation`: a provider returning four levels is rejected and nothing is stored.
- `test_only_ai_client_does_io`: a grep-style test asserts that no module other than `ai_client.py` imports `httpx`, `requests`, `urllib.request` or `socket` for AI use.

### 9.6 Rule tests for adding a flag

`test_flag_registry`: every registered flag has code, level, `visible_to`, and a test. A sample fixture flag is added in the test to prove one function is enough (this is the live-follow-up rehearsal).

## 10. Configuration

| Variable | Default | Meaning |
|---|---|---|
| `AS_OF` | `2026-12-10` | calculation date |
| `DATA_DIR` | `data/toolA_coaching` | read-only input |
| `AI_ENABLED` | `false` | the one AI switch (`false`/`true`/`0`/`1`) |
| `AI_PROVIDER` | `stub` | `stub` or `openai_compatible` |
| `AI_BASE_URL`, `AI_API_KEY`, `AI_MODEL` | unset | regional model host |

Run (Linux/macOS): `python3 -m venv .venv`, then `.venv/bin/pip install -r requirements.txt`, then `.venv/bin/uvicorn app.main:app`, then open `http://127.0.0.1:8000`. Tests: `.venv/bin/pytest -q`.

## 11. Design risks

1. Supported Python is 3.11 and later, but the development machine runs 3.15.2, which is outside the range anyone has tested. A fresh install could pull a package without a wheel. Mitigation: loose ranges, install in a clean virtualenv in T0, and fall back to Flask only if FastAPI fails.
2. Scope-bearing header identity is easy to spoof. This is accepted for the MVP and stated in the README.
3. The oracle and the implementation could share a wrong assumption. Mitigation: the oracle was written separately from the spec rules, and each golden value is traceable to a CSV row (listed in §9.1).
4. A 100% share at or above 0 hides real variation. The screen shows the distribution and n, and the memo says so.
