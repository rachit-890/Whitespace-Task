# AI log

## Entry format (the brief requires 3 to 5 formal entries, at least one where the AI was wrong)

Each formal entry has five parts:

prompt | AI output | what was wrong | how caught | test that now prevents it

Formal entries (TODO after build; curate from the working notes below, do not exceed 5):

- E1 TODO
- E2 TODO
- E3 TODO

Candidate for the "AI was wrong" entry, from Phase 1: a profiler read the text `None` as null | `nationalisation_track` showed 11 nulls | the value counts printed beside it showed the string None | caught by reading the output | `test_none_*` regression tests (design section 9.2). Replace it with a real build-phase error if one occurs.

## Working notes (kept as written; not the formal entries)

Tool: Kiro CLI (model chosen automatically by the service; exact model name not shown to me). Phase 1 = analysis only, no application code.

## Steps taken (Phase 1)

1. Listed the workspace; read the three briefs in `briefs/*.md` in full. Output: notes on must-haves, scoring, ambiguities.
2. Read the three `README.txt` files and the first rows of all 19 CSVs. Finding: pandas is not installed, so all analysis uses the Python standard library (`csv`).
3. Wrote `analysis/profile.py` (generic profile: rows, columns, nulls, duplicates, whitespace, numeric range, categorical values). Output: `analysis/profile_output.txt`.
4. Wrote `analysis/checks_A.py`, `checks_B.py`, `checks_C.py` (targeted checks: broken references, out-of-range values, date formats, as-of logic, weekends, calendar exceptions, capacity, RAG inputs). Ran each and read the output.
5. Hand-verified key rows by grep (line numbers for the issues log, S0023/S0058/S0125/S0161, P015, P022, P027, P047, P052, etc.).
6. Wrote `analysis/ANALYSIS.md` (one section per tool, comparison table, recommendation).
7. Wrote `logs/DATA_ISSUES.md` (49 issues: A1–A16, B1–B16, C1–C17).
8. Wrote this log.

## Where the AI was wrong, and how it was caught (Phase 1)

- **"None" read as null.** My first profiler treated the text `None` as a null marker. It reported `nationalisation_track` nulls = 11 for coachees.csv. Caught by reading the value counts printed beside it (`'None': 11`), which showed a literal string. Handling: logged as A15 (read as "No track"). Prevention for the build: load CSVs with an explicit null list, and add a test that a `None` track is not null.
- **Wrong count in my own draft.** In the first draft of ANALYSIS.md I wrote that `hours_booked` exceeded `hours_requested` in "14 of 21" rows and that "18 of 20" blank-attendance sessions were future-dated, with a vague "see C-list" line. I checked both with a script before finalising: the real figures are 20 of 21 and 20 of 20. Both were corrected. Lesson: every number in a document must come from a script run, not from reading the table by eye.
- **Script crash on a date.** `checks_A.py` first crashed on `22/09/2026` (S0212). The crash exposed the non-ISO date, so I added explicit date-format detection to all three checkers. This is not an AI error, but it shows the checker had assumed ISO dates.

## Judgement calls the human should confirm

- Tool recommendation (A, with C as runner-up) is my weighting of the rubric, not a fact.
- AED→USD at 3.6725, the additive reading of "requested + booked", and the working-day treatment of Eid are assumptions, listed in ANALYSIS.md and DATA_ISSUES.md.

## Phase 2: specification (no application code)

9. Checked the environment: Python 3.15.2, FastAPI 0.141.1 and pydantic 2.13.5 import; pytest and Flask are not installed. Recorded as a design risk and a T0 task.
10. Wrote `analysis/oracle_A.py`, a throwaway script that applies the owner's decisions (latest rating, active, date parsing, dedupe, orphans, "None") independently of any future app code. It produced the golden values used in the tests: 243 of 245 sessions kept, 21 of 21 coachees at or above 0, mean GAS 1.1667, and exactly these flags: NO_SESSION_28D {CE05, CE12}, NO_RATING_CHANGE_3 {CE08}, LOW_COMMITMENTS {CE14}, ESCALATION {CE02, CE17}, OVER_CASELOAD {C04}.
11. Recorded SHA-256 of the four source CSVs so a test can prove `/data` is never modified.
12. Wrote `spec/requirements.md`, `spec/design.md`, `spec/tasks.md`. Decisions I added beyond the owner's list are marked Q1 to Q16 in requirements.md §5 for review (notably Q1 sponsor scoping, Q5 partner cannot see escalation, Q7 S0161 excluded, Q9 AI blocked for escalated coachees).
13. Self-check: corrected one spec line before finishing. R5.4 first stated a G012 baseline I had not verified; I looked it up (baseline −2) and rewrote the criterion with the verified values.

## Phase 2b: spec correction and scaffold

14. Corrected the spec for CE21 (stays in GAS, flagged, no coach access), G050 (excluded, listed), S0092 (excluded from the commitments ratio and totals, listed) and added the trend rule (latest minus previous valid rating, n/a under 2). Saved copies of the three spec files before editing and diffed after.
15. Found and fixed two table cells in design.md where a literal pipe character inside a table row would have split the column.
16. Created the repo scaffold (README, requirements.txt, .gitignore, .env.example, app/, tests/, docs/). No application logic.
17. Moved the Tool B and C issue lists out of logs/DATA_ISSUES.md into analysis/DATA_ISSUES_toolB_toolC.md (verbatim) and rewrote the Tool A list in the requested five-column format.
