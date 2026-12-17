# 1:1 Coaching Pathway Tracker (Tool A)

Status: **data loading, validation, the rule functions (GAS, trend, flags), the JSON API with server-side role enforcement, and the web page that uses it are built and tested. There is no AI module yet.** Everything marked TODO depends on code that is not written. Statements in "Specified" form describe what the build must do, not what it does today.

## 1. What it is

A small web tool for White Spaces that turns each manager's coaching goals into a pathway (five written levels, baseline, latest rating, trend) that the coachee, coach, sponsor and White Spaces partner can see, without exposing private coach notes. It scores progress with Goal Attainment Scaling (GAS) as of 2026-12-10.

## 2. Run it

Supported Python: 3.11 and later. Linux and macOS commands:

```
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/uvicorn app.main:app
```

Then open http://127.0.0.1:8000

Then open **http://localhost:8000**: the app is served at `/` (plain HTML, CSS and JavaScript, no internet needed). The JSON API is under `/api` (for example `curl http://127.0.0.1:8000/api/meta`). The page opens as the White Spaces partner; use **View as** in the left panel to switch role, and the second select (filled from `/api/subjects`) to choose who. The interactive `/docs` page is switched off because it loads its files from a CDN. TODO: verify in a fresh clone after the full build, and add Windows equivalents if needed.

Configuration is read from environment variables only (`AS_OF`, `DATA_DIR`, `AI_ENABLED`, `AI_API_KEY`, ...). There is no `.env` file reader: export the variables in your shell. `.env.example` lists the names.

## 3. Run tests

```
.venv/bin/pytest -q
```

Covers configuration, data checks (A1 to A16), the "None" regression tests, the GAS, trend and flag rules, and the API: permission matrix, privacy (including SQL-level proof for the sponsor), a canary test for private notes, and Data Checks visibility. The page is tested too: served files and security headers, no external resources, no unsafe DOM calls, contrast, logical CSS, JavaScript unit tests (`node`), and a real-browser click-through for every role (`tools/ui_check.mjs`, needs Node and Chrome; skipped when missing). TODO: AI tests do not exist yet.

## 4. Roles and what each can see

Implemented and tested at the API and in the page. Enforced on the server on every call (role and subject), not only in the page. Send `X-Role` and `X-Subject` headers. A missing or unrecognised role is 401; an unknown subject, a resource the role may not use, or a coachee outside the role's scope is 403 with an empty body (`{"detail":"forbidden"}`).

| | Coachee | Coach | Sponsor | Partner |
|---|---|---|---|---|
| Pathway and GAS | own | own caseload | their bank + sponsor-role scope | all |
| Commitments made and kept | own | own caseload | no | all |
| Coach flags | no | own caseload (all five) | no | all except escalation |
| Escalation alert "Refer under the wellbeing protocol" | no | own coachees only | no | no |
| Private coach note | no | own coachees only | **never** | no |
| Data Checks | no | own coachees plus issues not tied to a coachee | no | all except escalation-related issues |

**The role switch is a demo device and is NOT authentication.** Anyone can send any role and subject. The server checks the pair on every call so the rules are tested, but there is no login, no password and no identity proof. A real deployment needs real sign-in.

The sponsor never receives the private note, commitments or escalation data: they are not even selected from the database for a sponsor request (tests record the SQL), and the sponsor responses are built from models that have no such fields. CE21 (whose coach C05 is missing from the coaches file) cannot be opened by any coach; the partner and the matching sponsor (Bank Alpha, Head of function) can.

## 5. How the numbers are computed

Specified (TODO after build: confirm against the running tool and its golden-value tests). All calculations use the as-of date 2026-12-10, never today's date.

- **Valid rating:** a whole number from -2 to +2. Blank or out-of-range values are not valid.
- **Latest rating (per goal):** the most recent session with a valid rating dated on or before the as-of date. Same-day ties go to the higher session ID.
- **Trend (per goal):** latest valid rating minus the previous valid rating. With fewer than 2 valid ratings the trend is "n/a". The baseline is not used.
- **GAS (per coachee):** sum of the latest ratings of the coachee's goals that have a rating, divided by how many such goals there are. Equal weights.
- **Share at or above 0:** coachees with GAS of 0 or more, divided by coachees that have a GAS. Compared on the integer sum, so there is no rounding error.
- **Coach flags** (one rule each):

| Flag | Threshold |
|---|---|
| No session in 28 days | more than 28 days between the coachee's latest session on or before the as-of date and the as-of date, or no session |
| No rating change | the last 3 valid ratings of a goal are equal; any such goal flags the coachee |
| Commitments kept below 50% | kept divided by made, over all valid sessions to the as-of date, is below 0.5 |
| Escalation | any included session with the escalation flag Y (`yes` is treated as Y) |
| Over caseload | active coachees assigned to a coach exceed that coach's maximum |

- **Active coachee:** the as-of date lies within the engagement start and end dates.

## 6. Decisions

See [docs/DECISIONS.md](docs/DECISIONS.md). Open questions and the defaults used are listed there and in `spec/requirements.md` section 5.

## 7. Data checks

The tool will list every bad row on a Data Checks screen with how it affects the results, instead of using it silently. The source files in `data/toolA_coaching/` are never edited. The full list, with line numbers, evidence and handling, is in [logs/DATA_ISSUES.md](logs/DATA_ISSUES.md). Handling types are: quarantined (row removed), excluded (row or field not used), corrected (value fixed with a note) and flagged (used, with a warning).

The API serves them at `GET /api/data-checks` (coach and partner only): 14 records in the data, 12 of them visible to the partner (escalation-related records are shown only to the assigned coach). TODO after build: link the screen.

## 8. AI

Specified. TODO after build: confirm each point with the AI tests.

- Off by default (`AI_ENABLED=false`). The tool works fully without it.
- Every AI call goes through `app/ai_client.py`, so the model can be changed in one place. A model hosted in the UAE or Saudi Arabia can be configured.
- Output is labelled **Draft** and shows the approver and the approval timestamp.
- Input is limited to the goal statement and the competency. The AI never receives the private note or any session data.
- AI drafting is blocked for the goals of a coachee with an escalation.
- Planned AI use: drafting the five GAS levels for a coach to edit and approve. The pre-session brief does not use AI.

## 9. What I cut and why

TODO after build: confirm the final list. Planned cuts: AI coaching chat, video, booking, payments, a real login, any HR connection, editing the CSV data, saving data across restarts, and a right-to-left Arabic layout (the brief lists these as out of scope or as optional extras).

## 10. Known limitations

TODO after build: confirm and extend. Known now:

- The role switch is not authentication (section 4).
- Data lives in memory and is rebuilt at each start. AI drafts and approvals are lost on restart.
- The share at or above 0 is 100% on this data whether or not the bad rows are included, so it cannot separate good coaching from poor coaching.
- Consent for AI use has no field in the data.
- The Python and package versions have only been checked on one machine (Python 3.15.2), outside the supported range of 3.11 and later.
