# Decisions

As-of date for every calculation: 2026-12-10. Tool A only. Spec references (D, Q, R numbers) point to `spec/requirements.md`.

| # | Decision | Rationale |
|---|---|---|
| 1 | Latest rating = most recent session with a valid rating (-2 to +2, non-blank) dated on or before 2026-12-10 | A rating from the future or an invalid value must not decide where a coachee stands (D1) |
| 2 | Active coachee = as-of date within the engagement dates (inclusive) | Caseload limits should count only people being coached now (D2) |
| 3 | Dates parsed as ISO first, then DD/MM/YYYY | S0212 uses 22/09/2026, and 22 cannot be a month, so there is no ambiguity in this data (D3) |
| 4 | Exact duplicate rows are deduped and logged (CE07) | Counting one person twice would inflate a caseload (D4) |
| 5 | The literal text "None" in nationalisation_track stays a string | It is a real value ("no track"), and treating it as missing was a Phase 1 bug (D6) |
| 6 | Escalation flag is normalised: yes or Y becomes Y | One row (S0014) uses "yes"; ignoring it would hide a wellbeing referral |
| 7 | Sessions before engagement start (S0161) are excluded from latest rating and listed | A session outside the engagement is not trustworthy evidence of progress (Q7) |
| 8 | Future-dated sessions (S0125) are excluded from latest rating and listed | The as-of date means events after it have not happened yet |
| 9 | G050/CE99 is excluded from GAS and listed. CE21 stays in GAS, with missing coach C05 flagged on Data Checks | G050 belongs to nobody. CE21 is a real coachee whose only problem is a missing coach record |
| 10 | Sponsor scope = bank + sponsor role | The data gives a sponsor role, not a person, so this is the narrowest scope the data supports (Q1) |
| 11 | Partner sees no escalation flag or alert. Only the assigned coach sees the alert and the private note | Wellbeing information stays with the person responsible for it (Q5, Q6) |
| 12 | AI drafting returns 409 for escalated coachees' goals | Conservative: no generated content for a coachee under a wellbeing referral (Q9) |
| 13 | "No rating change" = the last 3 valid ratings of a goal are equal; any flagged goal flags the coachee | A literal reading of "no rating change over the last 3 sessions" (Q2) |
| 14 | Commitments kept = cumulative up to the as-of date. Rows where kept > made (S0092) are excluded from the ratio and listed | A row that cannot be true must not move a percentage (Q3) |
| 15 | The role switch is a demo device, not authentication. The server checks role and subject on every call | The brief asks for a role switch, not a login; the limit is stated in the README (R9.4) |
| 16 | Should-haves chosen: AI-drafted GAS levels and the pre-session brief (the brief uses no AI) | The brief says pick one or two; these two show AI used with limits, and data used without AI |
| 17 | Python 3.11 or later is supported. Package version ranges are loose on purpose | The machine that runs this is unknown; tight pins cause install failures |
| 18 | Trend of a goal = latest valid rating minus the previous valid rating; "n/a" with fewer than 2 valid ratings. The baseline is not used | Rule given by the owner (D11) |
| 19 | Share at or above 0 compares the integer sum of latest ratings, not a rounded mean | Avoids rounding errors at the boundary (R6.2) |
| 20 | Config reads `os.environ` only. There is no `.env` parser. `.env.example` is a template of variable names to export | No extra package, no hidden file reading (owner decision, Phase 3) |
| 21 | Trend with fewer than 2 valid ratings is "n/a", even when a baseline exists | Owner decision, Phase 3 (D11, Q15 closed) |
| 22 | A flag rule returns `FlagHit(reason, facts)` or None; the registry adds code, level, subject and visibility | Keeps a new flag to one function with no repeated boilerplate |
| 23 | Missing or unrecognised role, or blank subject: 401. Unknown subject, forbidden resource or out-of-scope coachee: 403 with `{"detail":"forbidden"}`. Only the partner gets 404 for something that does not exist. No error echoes the request | Callers learn nothing about what exists; the spec only named missing headers (401) and unknown subjects (403), so unrecognised role is my reading |
| 24 | The partner's Data Checks omit the escalation-related issues (A12 flag normalised, A13 note text, X5 unrecognised flag) | Those records would reveal that a coachee is escalated, which the partner must not learn (Q5). Spec R4.3 and design section 4 updated |
| 25 | Coaches see count-only wording for aggregated file-level issues (A14, A15) | The full message lists coachee and goal IDs from other coaches' caseloads |
| 26 | The data layer has narrow reads (`rating_rows`, `commitment_rows`, `session_dates`, `escalation_rows`). A role's flags that it may not see are not evaluated | "Not selected, not merely filtered": a sponsor request never reads commitments, escalation or notes; the partner request never reads escalation |
| 27 | Exceptions are caught in the middleware, logged by type only, and answered with a generic 500. The SQLite connection is shared across threads behind a lock | A message could contain data, and a re-raised exception makes the server log a traceback. FastAPI runs sync routes in a thread pool |
| 28 | Pydantic response models use `extra="forbid"` and exist per role | A field that is not declared cannot be emitted by mistake |
| 29 | `GET /` serves the app; `/static` serves its files; `/docs` and `/redoc` are off | The UI must open from `uvicorn app.main:app`. The docs pages load assets from a CDN, which breaks "works offline" |
| 30 | The page opens as the White Spaces partner | The partner is the least-privileged role that still shows everything useful; it never shows escalation |
| 31 | A strict Content-Security-Policy on `/` and `/static` (`default-src 'none'`, own scripts, styles, connections only); no inline styles or scripts | Text from the data could never run as code, and nothing can load from outside |
| 32 | The UI reads data only as text nodes (`createTextNode`), never `innerHTML`; a test bans the unsafe calls | Goal statements and notes come from data files |
| 33 | Visual direction: a Gulf hydrographic chart (depth bands for the five levels). Chosen by the design skill's roll (degraded, no challengers), not by a decision page, because this CLI session cannot hold one | Recorded in `PRODUCT.md`, `.impeccable/surfaces/` and `DESIGN.md`. Say if you want a different world |
| 34 | The browser test drives real Chrome over the DevTools protocol with Node's built-in WebSocket (`tools/ui_check.mjs`) and is skipped when Node or Chrome is absent | No extra packages, and the page is actually clicked through for each role |
| 35 | In a caseload table a row with no flags says "No flags", never "None" | "None" reads like a missing value; a test fails if the literal appears as a flag cell |
| 36 | The pre-session brief is computed from existing rule outputs plus fixed sentence templates, is open to the assigned coach only, and never contains private note text. It does include the wellbeing line when the coachee has the escalation flag | The brief is the coach's own view, where the alert is already shown; the note text stays on the notes screen only |
| 37 | The brief leaves out the note-related Data Checks record (A13) and lists the other records that changed a number for the coachee | A13 changes no figure and would point at the note |
| 38 | "Sponsor check-in" in the brief = the most recent date, on or before the as-of date, on which any of the coachee's goal rows has check-in Y | The data has one flag per goal per session; the spec does not define a session-level check-in |
| 39 | Brief permissions live in `FEATURE_PERMISSIONS` and its route in its own router (`app/brief.py`), not in the T3 table and router | Owner rule: no existing test's expected value may change. The T3 test pins the T3 route list, so adding a route to it would have meant editing it. A new test checks both routers together |
| 40 | `/api/meta` has `ai_drafting_built: false` and the page shows "AI: Off" unless a drafting feature exists | `AI_ENABLED=true` must not make the page claim an AI feature that is not there |
| 41 | The memo does not report how many coachees have a wellbeing alert | The partner must not learn about escalation (Q5); the memo goes to partners |

## Open questions (defaults are used until you decide)

| Question | Default in the spec |
|---|---|
| Who sees the Data Checks screen? (Q10) | Closed in Phase 4: partner sees all except escalation-related issues. A coach sees issues for own coachees plus issues not tied to an existing coachee (A4, A14, A15). The CE21 issue (A2) is partner only |
| Do approved AI levels replace the CSV levels? (Q12) | Stored as an in-memory overlay labelled "Coach-approved, AI draft", lost on restart |
| Consent for AI use has no field in the data (Q14) | AI is coach-initiated only; real consent capture is a next step |
| `logs/DATA_ISSUES.md` now covers Tool A only | The Tool B and C lists were moved unchanged to `analysis/DATA_ISSUES_toolB_toolC.md`; delete that file if you prefer |
