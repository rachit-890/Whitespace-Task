# Tool A: 1:1 Coaching Pathway Tracker. Requirements

Status: spec only, no application code yet. As-of date for every calculation: **2026-12-10**. The data folder `/data/toolA_coaching/` is read-only for this project.

## 0. Fixed decisions (given by the owner, not up for debate in the build)

| ID | Decision |
|---|---|
| D1 | Latest rating of a goal = the most recent session with a valid rating (integer −2..+2, non-blank) dated on or before the as-of date. Ties on date go to the higher `session_id`. |
| D2 | A coachee is *active* when engagement_start ≤ as-of ≤ engagement_end (inclusive). |
| D3 | Dates are parsed as ISO `YYYY-MM-DD` first, then `DD/MM/YYYY`. Anything else is invalid. |
| D4 | Rows that are exact duplicates (every column identical) are de-duplicated and logged. |
| D5 | Orphan rows (reference to a record that does not exist) are quarantined and listed. |
| D6 | The literal text `None` is a string value and never a null. |
| D7 | Stack: Python 3 + FastAPI, plain HTML/JS, in-memory SQLite. Runs in 3 commands or fewer. |
| D8 | The tool works fully with AI off. All AI calls live in `ai_client.py`. AI output is labelled "Draft" with approver and timestamp. |
| D9 | Roles (coachee, coach, sponsor, partner) are enforced on the server. Sponsor responses never contain the private note. The AI never receives the private note. |
| D10 | Bad rows appear on a Data Checks screen with their effect on results. No bad row is used silently. |
| D11 | Trend of a goal = latest valid rating minus the previous valid rating. With fewer than 2 valid ratings the trend is "n/a". The baseline is not a session rating and is not used in the trend. |

## 1. Glossary

- **GAS**: Goal Attainment Scaling. Each goal has five written levels, −2 (worse than today) to +2 (best plausible), with 0 as the expected outcome.
- **Valid rating**: one of −2, −1, 0, 1, 2.
- **Included session**: a session row that passes the row-level checks in R3 (it may still have an excluded field).
- **Coach caseload**: the number of active, non-quarantined coachees assigned to a coach.

## 2. Functional requirements

Each requirement has acceptance criteria (AC). Test IDs are in `design.md` §9.

### R1. Data loading
- R1.1 The app loads `coachees.csv`, `coaches.csv`, `goals.csv`, `sessions.csv` from `DATA_DIR` (default `data/toolA_coaching`) at start-up. No manual editing, no copy.
- R1.2 AC: the SHA-256 of all four files is identical before and after start-up and after the full test run.
- R1.3 AC: raw row counts are 22 / 4 / 50 / 245 and the loader reports them.
- R1.4 AC: kept counts after validation are 21 coachees, 4 coaches, 49 goals, 243 sessions. Raw minus kept equals the number of dropped rows, and each dropped row has an issue record.

### R2. Parsing rules
- R2.1 Dates follow D3. `22/09/2026` becomes 2026-09-22 and is logged as a correction.
- R2.2 The only missing value is an empty or whitespace-only field. The strings `None`, `NA`, `N/A`, `null` are ordinary strings (D6).
- R2.3 AC: after load, 11 coachees have `nationalisation_track == "None"` (a `str`, not `None`); the 21 tracks split 11 None / 6 Emiratisation / 4 Saudisation.
- R2.4 The escalation flag is normalised case-insensitively: `y`/`yes` becomes `Y`, `n`/`no` becomes `N`. Any other value is an issue and counts as not escalated.
- R2.5 The CSV reader must not apply any default NA conversion.

### R3. Validation and handling of bad rows
All handling is applied in the load layer. Source files are never changed. Handling types: DEDUPED, QUARANTINED (record removed), EXCLUDED_ROW, EXCLUDED_FIELD (row kept, field not used), CORRECTED (value fixed, note kept), FLAGGED (used as is, warning shown).

| Issue | Row | Handling | Effect on results |
|---|---|---|---|
| A1 | CE07 twice (lines 8, 23) | DEDUPED | counted once; C02 caseload is 5, not 6 |
| A2 | CE21 coach C05 not in coaches.csv | FLAGGED, listed on Data Checks | CE21 stays in GAS and in the share at or above 0. No coach can open CE21. Partner and the matching sponsor scope (Bank Alpha, Head of function) still see CE21. CE21 is not counted in any caseload check |
| A4 | G050 for CE99 (no such coachee, truncated levels, no sessions) | QUARANTINED, listed on Data Checks | excluded from GAS and from every pathway; 49 goals remain |
| A5 | G005 baseline blank | FLAGGED | baseline shown as "missing"; not imputed |
| A6 | S0023 rating 3 | EXCLUDED_FIELD (rating) | session still counts for date and commitments; rating not used. G005 latest is 2 (S0025) |
| A7 | S0058 rating blank | EXCLUDED_FIELD (rating) | as A6. G012 latest is 0 (S0060) |
| A8 | S0092 kept 5 > made 3 | EXCLUDED_FIELD (commitments), listed on Data Checks | the row is excluded from the commitments ratio and from displayed commitment totals (CE09 ratio is 42 of 50 = 84%, not 47 of 53); its rating (1) is still used |
| A9 | S0212 `22/09/2026` | CORRECTED | parsed as 2026-09-22 |
| A10 | S0125 dated 2026-12-18 > as-of | EXCLUDED_ROW | not used anywhere. G025 latest is 1, not 2 |
| A11 | S0161 dated 2026-06-26, before CE15 engagement start 2026-07-06 | EXCLUDED_ROW | not used for trend or flags. See Q7 |
| A12 | S0014 escalation `yes` | CORRECTED | treated as `Y`; coach alert for CE02 |
| A13 | S0190 (CE17) escalated; note text contains "wellbeing concern raised" | FLAGGED | note text is redacted from Data Checks; visible only to the assigned coach |
| A14 | 12 goals have baseline −2 but level −1 reads "No change from baseline" | FLAGGED (info, one aggregated record) | baseline shown as given |
| A15 | 11 coachees have the string `None` as nationalisation track | FLAGGED (info, one aggregated record) | kept as a string; displayed as "None (no track)" |

A3 (C04 over caseload) and A16 (CE14 low commitments; CE05 and CE12 inactive) are real business signals, so they appear as flags (R7), not as Data Checks rows.

- R3.1 Every dropped, excluded, corrected or flagged item above produces an issue record: `issue_id`, severity, file, line, row key, field, what is wrong, handling, effect on results.
- R3.2 AC: the loader produces exactly 14 issue records (A1, A2, A4–A15).
- R3.3 A record with the same ID but different content is a conflict. All conflicting rows are quarantined and listed. (Defensive rule; not present in this data.)
- R3.4 A session whose date is outside the coachee's engagement window (before start or after end) is EXCLUDED_ROW.

### R4. Data Checks screen
- R4.1 A screen lists every issue record in a table with the columns above, plus counts by handling type and the before/after row counts per file.
- R4.2 AC: every row removed or changed in R3 appears here. Evidence shown is non-sensitive (IDs and values, never `private_note` text).
- R4.3 Visibility: the partner sees every issue except the escalation-related ones (A12, A13 and the unrecognised-flag check X5), because those would reveal that a coachee is escalated (Q5). A coach sees issues for their own coachees (including their escalation-related ones) plus file-level issues (issues not tied to a coachee who exists, such as A4, A14 and A15). File-level aggregated records (A14, A15) show a count-only wording to coaches so other coaches' coachee and goal IDs are not listed. The A2 issue (CE21, missing coach) is visible to the partner only, because no coach owns CE21. Coachee and sponsor have no access.

### R5. Pathway view (per coachee)
- R5.1 For each goal: statement, competency, the five written levels (−2 to +2), baseline, latest rating (D1), the position of the latest rating on the five levels, and the trend (R5.2).
- R5.2 **Trend rule (D11):** trend = latest valid rating minus the previous valid rating (same ordering as D1: date, then `session_id`). Shown as a signed number with an arrow (for example +1 up, 0 flat, −1 down). With fewer than 2 valid ratings the trend is "n/a". The baseline is shown beside it but is not part of the calculation. A small chart of the valid ratings (baseline marked at the start) is drawn as a visual aid and is labelled "rating history", not "trend".
- R5.3 Excluded values (A6, A7, A10, A11) never appear in the trend or in the latest rating.
- R5.4 AC: G005 has no baseline, ratings 0, 0, 1, 2, latest 2, trend +1. G012 has baseline −2, ratings −2, −1, 0, 0, latest 0, trend 0. G025 has baseline −1, ratings 0, 0, 1, 1, latest 1, trend 0 (golden values in design §9.3). A goal with one valid rating shows trend "n/a" (fixture test; no goal in this data has fewer than 4).

### R6. GAS score
- R6.1 **Coachee GAS** = (sum of the latest rating of each included goal that has at least one valid rating) ÷ (number of those goals). Equal weights.
- R6.2 **Share at or above 0** = (number of coachees with GAS ≥ 0) ÷ (number of coachees that have a GAS). The comparison uses the integer sum, not a rounded mean.
- R6.3 The formula and the as-of date are shown on every screen that shows GAS, with the numerator and denominator.
- R6.4 A coachee with no rated goal shows "n/a" and is outside the denominator.
- R6.5 AC: with the Phase 2 rules the share is 21 of 21 (100%) and the mean of coachee GAS is 1.17. Golden per-coachee values are in design §9.
- R6.6 Scope: coachee sees own GAS. Coach sees own caseload. Sponsor sees their scope. Partner sees all. Every screen states n.
- R6.7 CE21 (coach C05 missing) is included in GAS and in the share at or above 0. G050 (coachee CE99 does not exist) is excluded from all GAS figures. Both are listed on Data Checks.

### R7. Coach flags (coach caseload view)
Each flag is one rule function (design §5). Flags carry code, level, plain-language reason and the numbers behind them.

| Code | Level | Definition | Expected on this data |
|---|---|---|---|
| NO_SESSION_28D | coachee | days between the coachee's latest included session on or before as-of and as-of is greater than 28; no session at all also flags | CE05 (40 d), CE12 (40 d) |
| NO_RATING_CHANGE_3 | goal, shown on coachee | the last 3 valid ratings of a goal are identical; fewer than 3 valid ratings is "not enough data", not a flag | CE08 (G017, G018) |
| LOW_COMMITMENTS | coachee | kept ÷ made < 0.5 over all included sessions with valid commitments; made = 0 gives no flag | CE14 (5 of 35) |
| ESCALATION | coachee | any included session with normalised escalation `Y` | CE02 (coach C01), CE17 (coach C04) |
| OVER_CASELOAD | coach | active coachees assigned > `max_active_coachees` | C04 (6 > 4) |

- R7.1 AC: the flags above and no others are raised on this data.
- R7.2 The caseload view lists each coach's coachees, flag badges with the reason, GAS, last-session date and days since.
- R7.3 Adding a flag is a one-function change plus one test (R13).

### R8. Escalation alert
- R8.1 If a coachee has the ESCALATION flag, the alert text **"Refer under the wellbeing protocol"** is shown to the assigned coach only, on the caseload row and on the coachee page.
- R8.2 The alert is never shown to coachee, sponsor or partner. The ESCALATION flag and `escalation_flag` field are not present in their responses (see Q5).
- R8.3 The AI never receives the private note, and AI features are disabled for goals of an escalated coachee (see Q9).

### R9. Roles and access (server-side)
- R9.1 Roles: coachee, coach, sponsor, partner. A role switch (no login) sets role and subject. The server checks both on every request.
- R9.2 The permission matrix in design §4 is the contract. A request outside it returns 403 with no data in the body. Missing or unrecognised role, or a missing subject, returns 401. Responses never echo the request.
- R9.3 AC: for every role × endpoint × subject pair the response matches the matrix (parameterised test).
- R9.4 The role switch is a demonstration device, not authentication. Anyone can send any header. This limit is stated in the README.

### R10. Private note protection
- R10.1 `private_note` is stored in a separate table and is returned by exactly one endpoint, to the assigned coach.
- R10.2 AC: for sponsor, coachee and partner responses on every endpoint, the serialised JSON contains no `private_note` key, no text "Private coach note" and no text "wellbeing concern". This includes error bodies and the Data Checks screen.
- R10.3 AC: a canary string planted in a test copy of a note never appears in any non-coach response and never in any captured AI prompt.

### R11. AI switch and AI module
- R11.1 One switch: environment variable `AI_ENABLED` (default `false`; accepts `false`/`true`/`0`/`1`, case-insensitive; anything else counts as false). With it off, no AI code path runs and the app works fully.
- R11.2 All AI calls go through `ai_client.py`. No other module imports a model SDK or opens a network connection for AI.
- R11.3 The module's inputs are restricted to `goal_statement` and `competency`. It cannot receive session data or notes by construction.
- R11.4 Provider and endpoint are configuration (`AI_PROVIDER`, `AI_BASE_URL`, `AI_MODEL`, `AI_API_KEY`) so a UAE- or KSA-hosted model can be swapped in. Default provider with AI on is a deterministic offline `stub`, so the demo needs no paid service.
- R11.5 Every AI output is stored with status **Draft**, model, provider, created-at, and, once reviewed, approver and approved-at. The UI prints "Draft" next to it. Unapproved drafts are visible only to the creating coach.
- R11.6 A human approves: only the assigned coach can approve or reject, and may edit before approving.
- R11.7 Transparency (ICF): an on-screen notice says AI is used only to draft levels for coach review, never for chat or session content. No coachee-facing AI. Consent is not in the data (see Q14).

### R12. Should-haves chosen (the brief says pick one or two)
- R12.1 **AI-drafted GAS levels** from a goal statement. The coach edits and approves. Needs R11.
- R12.2 **Pre-session brief** for the coach, built only from computed data (GAS, flags with numbers, goals with latest vs baseline, days since last session, commitments kept). No AI, so every number is traceable.
- R12.3 Stretch only if time remains: GAS split by finance vs non-finance and by nationalisation track on the partner screen.

### R13. Tests and traceability
- R13.1 Every planted error in `logs/DATA_ISSUES.md` section A has a test (design §9).
- R13.2 A regression test pins the "None" parsing bug found in Phase 1 (design §9.2).
- R13.3 The suite runs with AI off by default and has a second pass with AI on (stub).

### R14. Run and delivery
- R14.1 Three commands or fewer: create the virtual environment, install, start the server; then open the URL. The README lists them. Supported Python: 3.11 and later.
- R14.2 No paid service and no internet needed to view or run the tool.
- R14.3 The app never reads the system date for calculations. The as-of date comes from configuration (`AS_OF`, default 2026-12-10). Audit timestamps for AI approvals use the real clock (UTC) and are shown as such.

## 3. Non-functional requirements

- N1 Text from the data is rendered as text (no HTML injection).
- N2 No external CDN, fonts or scripts.
- N3 Start-up load and every endpoint respond in under 1 second on this data.
- N4 Server logs never contain `private_note` text.
- N5 Plain-language wording on screen (no jargon beyond "GAS", which is defined on screen).

## 4. Out of scope (will not build)

AI coaching chat, video, booking, payments, a login system, any HR connection, editing of CSV data, persistence across restarts, and a real Arabic layout (README will say RTL was not built; the markup avoids hard-coded left/right so it can be added).

## 5. Ambiguities and the default I will use unless told otherwise

| ID | Ambiguity | Default |
|---|---|---|
| Q1 | The sponsor is a role (HR business partner, Head of function, Line manager), not a person. Who does a sponsor see? | Sponsor identity is `bank + sponsor_role` (12 pairs in the data). A sponsor sees only coachees with that pair. |
| Q2 | "No rating change over the last 3 sessions": 3 equal ratings, or 4 sessions with no change? Any goal or all goals? | The last 3 valid ratings of a goal are equal. The coachee is flagged if any goal is flagged. |
| Q3 | "Commitments kept": all sessions to date, or a recent window? | Cumulative over included sessions up to the as-of date. |
| Q4 | "No session in 28 days": is exactly 28 days a flag? Which goal's session? | Flag when more than 28 days. Any goal's session counts. |
| Q5 | Does the partner see the escalation flag? The brief says only the coach sees the alert. | No. The partner sees all other flags. Safeguarding information stays with the coach. |
| Q6 | Who may read `private_note`? | Only the assigned coach, for their own coachees. |
| Q7 | S0161 falls before the engagement start. It was not in your decision list. | Excluded row, listed on Data Checks. It does not change any latest rating or flag. |
| Q8 | An invalid rating on an otherwise good session: drop the whole row or only the rating? | Only the rating (S0023, S0058). The session still counts for date and commitments. |
| Q9 | Should AI be allowed for goals of an escalated coachee? | No. AI draft endpoints return 409 for CE02 and CE17 goals. |
| Q10 | Who sees the Data Checks screen? | Partner (all except escalation-related issues) and coach (own coachees and file-level issues). Closed in Phase 4. |
| Q11 | CE21's coach C05 does not exist. | CE21 stays in GAS and stays visible to the partner and the matching sponsor scope. No coach can open CE21. The A2 issue is listed on Data Checks (partner view). |
| Q12 | Do approved AI levels replace the CSV levels? | They are stored as an overlay in memory, labelled "Coach-approved, AI draft", and lost on restart. The CSV is never written. |
| Q13 | The share at or above 0 is 100% here and does not change if bad rows are included. | Shown honestly with n = 21. The partner memo will say it cannot separate good from poor coaching on this data. |
| Q14 | There is no consent field for AI use in the data. | The tool shows an AI notice and AI is coach-initiated only. Real consent capture is listed as a next step. |
| Q15 | Does the baseline count as the "previous rating" in the trend? Your rule says latest valid minus previous valid. | No. The baseline is not a session rating, so with one valid session rating the trend is "n/a" even though a baseline exists (R5.2, D11). Confirmed by the owner in Phase 3 (closed). |
| Q16 | Is the role switch acceptable as "server-side enforcement"? | Yes for the MVP: the server checks role and subject on every call. It is not authentication (R9.4). |
