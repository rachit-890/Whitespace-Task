# 1:1 Coaching Pathway Tracker (Tool A)

Status: the data loader, validation, the scoring rules, the JSON API with server-side role enforcement, the web page and the pre-session brief are built and tested. **AI drafting is not built.** The tool runs fully without AI. Anything marked **Not verified** or **Not built** below has not been done.

Quick look (5 minutes): open the partner overview, then Data Checks; switch to Coach C04 (wellbeing alert on CE17, over-caseload flag, pre-session brief); switch to Sponsor (no notes, no alert).

## 1. What it is

A small web tool for White Spaces that turns each manager's coaching goals into a pathway (five written levels, baseline, latest rating, trend) that the coachee, coach, sponsor and White Spaces partner can see, without exposing private coach notes. It scores progress with Goal Attainment Scaling (GAS) as of 2026-12-10 and lists every bad row it found in the data.

## 2. Run it

Linux and macOS commands (run from this folder):

```
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/uvicorn app.main:app
```

If port 8000 is busy: `.venv/bin/uvicorn app.main:app --port 8001` and open http://localhost:8001.

Then open **http://localhost:8000**. The app is the page at `/`; the JSON API is under `/api` (for example `curl http://localhost:8000/api/meta`). The page opens as the White Spaces partner. Use **View as** on the left to switch role, and the second select (filled from `/api/subjects`) to choose who. No internet is needed after the install. The interactive `/docs` page is off because it loads files from a CDN.

**Verified:** from a real `git clone`, the three commands work and all 225 tests pass (Linux, Python 3.15). In an earlier copy the suite also passed on Python 3.11 and 3.12.
**Not verified:** Windows and macOS (the `.venv/bin/...` paths differ on Windows), Python 3.13 and 3.14.

Settings come from environment variables only (`AS_OF`, `DATA_DIR`, `AI_ENABLED`, `AI_API_KEY`). There is no `.env` reader: export them in your shell. `.env.example` lists the names. The defaults are the ones to use.

## 3. Run tests

```
.venv/bin/pytest -q
```

Covers configuration, data checks (A1 to A16), the "None" regression tests, the GAS, trend and flag rules, the API (permission matrix, privacy including SQL-level proof for the sponsor, a canary test for private notes, Data Checks visibility), the pre-session brief, and the page (served files and security headers, no external resources, no unsafe DOM calls, contrast, JavaScript unit tests, and a click-through of every role in headless Chrome). The JavaScript and browser tests need Node 22 or later and Chrome or Chromium; they are skipped when those are missing.

## 4. Roles and what each can see

Enforced on the server on every call (role and subject), not only in the page. Requests carry `X-Role` and `X-Subject` headers. A missing or unrecognised role is 401; an unknown subject, a resource the role may not use, or a coachee outside the role's scope is 403 with an empty body (`{"detail":"forbidden"}`).

| | Coachee | Coach | Sponsor | Partner |
|---|---|---|---|---|
| Pathway and GAS | own | own caseload | their bank + sponsor-role scope | all |
| Commitments made and kept | own | own caseload | no | all |
| Coach flags | no | own caseload (all five) | no | all except escalation |
| Escalation alert "Refer under the wellbeing protocol" | no | own coachees only | no | no |
| Private coach note | no | own coachees only | **never** | no |
| Pre-session brief | no | own coachees only | no | no |
| Data Checks | no | own coachees plus issues not tied to a coachee | no | all except escalation-related issues |

**The role switch is a demo device and is NOT authentication.** Anyone can send any role and subject. The server checks the pair on every call so the rules can be tested, but there is no login, no password and no identity proof. A real deployment needs real sign-in.

The sponsor never receives the private note, commitments or escalation data: they are not even selected from the database for a sponsor request (tests record the SQL), and the sponsor responses are built from models that have no such fields. CE21 (whose coach C05 is missing from the coaches file) cannot be opened by any coach; the partner and the matching sponsor (Bank Alpha, Head of function) can.

## 5. How the numbers are computed

All calculations use the as-of date 2026-12-10, never today's date. Each rule below has tests, and the results match the independent check in `analysis/oracle_A.py` (21 of 21 comparisons, run by `analysis/compare_oracle.py`).

- **Valid rating:** a whole number from -2 to +2. Blank or out-of-range values are not valid.
- **Latest rating (per goal):** the most recent session with a valid rating dated on or before the as-of date. Same-day ties go to the higher session ID.
- **Trend (per goal):** latest valid rating minus the previous valid rating. With fewer than 2 valid ratings the trend is "n/a", even if a baseline exists. The baseline is not used.
- **GAS (per coachee):** sum of the latest ratings of the coachee's goals that have a rating, divided by how many such goals there are. Equal weights.
- **Share at or above 0:** coachees with GAS of 0 or more, divided by coachees that have a GAS. Compared on the integer sum, so there is no rounding error. On the sample data this is 21 of 21, which cannot separate stronger from weaker coaching.
- **Coach flags** (one rule each):

| Flag | Threshold |
|---|---|
| No session in 28 days | more than 28 days between the coachee's latest session and the as-of date, or no session at all |
| No rating change | the last 3 valid ratings of a goal are equal; any such goal flags the coachee |
| Commitments kept below 50% | kept divided by made, over all valid sessions to the as-of date, is below 0.5 |
| Escalation | any session with the escalation flag Y (`yes` is treated as Y) |
| Over caseload | active coachees assigned to a coach exceed that coach's maximum |

- **Active coachee:** the as-of date lies within the engagement start and end dates.
- **Pre-session brief (coach only):** a list of sentences built from the numbers above (GAS with its arithmetic, each goal's baseline, latest and trend, last session, commitments, flags with reasons, the most recent session with a sponsor check-in, and Data Checks records that changed a number for this coachee). Each line names where its numbers come from. It never includes private note text and uses no AI.

## 6. Decisions

See [docs/DECISIONS.md](docs/DECISIONS.md). Open questions and the defaults used are listed there and in `spec/requirements.md` section 5.

## 7. Data checks

The tool lists every bad row on the **Data Checks** page (left menu; coach and partner only) with how it affects the results, instead of using it silently. The source files in `data/toolA_coaching/` are never edited. The full list, with line numbers, evidence and handling, is in [logs/DATA_ISSUES.md](logs/DATA_ISSUES.md). The sample data gives 14 records; the partner page shows 12 of them, and the escalation-related ones show only to the assigned coach. Handling types are: quarantined (row removed), excluded (row or field not used), corrected (value fixed with a note) and flagged (used, with a warning).

## 8. AI

**AI drafting is not built, and the tool runs fully without AI.** Nothing in the app calls a model. The settings `AI_ENABLED` and `AI_API_KEY` are read but nothing uses them yet, and the page always shows "AI: Off" because no AI feature exists. The pre-session brief uses no AI.

Planned, **not built** (the constraints the future AI module must meet): off by default; all calls in one module (`app/ai_client.py`, which does not exist yet); output labelled Draft with approver and time; input limited to a goal statement and competency; never the private note; blocked for coachees with a wellbeing referral.

## 9. What I cut and why

- **AI drafting of GAS levels** (the optional AI feature): not built, by decision. See section 8.
- **Real login:** the brief asks for a role switch, not a login. See section 4.
- **Arabic right-to-left layout:** not built. The CSS uses logical properties only, so it can be added.
- **Saving changes:** data is read from the CSV files each time the server starts and held in memory. Nothing is written back.
- **Splits by finance or non-finance role and by nationalisation track:** optional, not built.
- **AI coaching chat, video, booking, payments, any HR connection:** out of scope in the brief.

## 10. Known limitations

- The role switch is not authentication (section 4).
- Data is held in memory and rebuilt at each start.
- 21 of 21 coachees are at or above 0 on this data, so the share cannot separate stronger from weaker coaching.
- Consent for AI use has no field in the data (relevant once AI drafting exists).
- Tested on Linux only (Python 3.15 from a clean git clone; 3.11 and 3.12 in an earlier copy).
- Starlette warns that `httpx` with its test client is deprecated and suggests `httpx2`; `requirements.txt` still names `httpx`.
