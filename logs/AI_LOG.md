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

## Phase 3: build T0 to T2 (loader, validation, store, rules, tests)

18. Created a clean venv (Python 3.15.2) and installed `requirements.txt`. Wrote `app/config.py`, `models.py`, `loader.py`, `validation.py`, `store.py`, `context.py`, `rules/rating.py`, `rules/flags.py`, `pytest.ini`, and the tests (`test_config.py`, `test_data_checks.py`, `test_none_regression.py`, `test_rules.py`, `test_validation_edge.py`).
19. **AI was wrong: invariant check read an empty list.** My first `check_invariants` compared removed rows against `data.issues`, but `data.issues` is only assigned after the check. The first run of `python -m app.loader --report` raised `ValidationInvariantError: rows removed without an issue record: [('coachees.csv', 23), ('goals.csv', 51), ('sessions.csv', 126), ('sessions.csv', 162)]`. The check was correct to fail; the bug was mine. Fix: read `self.issues`. Caught by: the loader's own start-up invariant (design section 3 step 8), which fails loudly instead of hiding rows. Prevented by: `test_issue_count_and_invariants` and the invariant itself.
20. **AI was wrong: test fixtures tripped the data check they were not testing.** The first full pytest run gave 31 failures (74 passed). Example: `assert codes(clean) == ["DUPLICATE_ROW"]` failed with `Left contains one more item: 'NONE_STRING_TRACK'`. My fixture builder defaulted `nationalisation_track` to `"None"`, so the validator correctly added the A15 info record to every fixture. The code was right; the fixture was wrong. Fix: default the fixture track to `"Emiratisation"`. The "None" tests still use `"None"` explicitly.
21. **AI was wrong: index typo in a test.** `test_share_compares_integer_sum_not_rounded_mean` failed with `assert (0 == -1)` and `Gas(... n_goals=0 ...)`. The test built `coachee_id=f"CE0{g[1]}"` from `"G011"`, which gives `CE00`, so the validator correctly quarantined those sessions as coachee mismatches. Fix: `g[2]`. Diagnosed from the empty `Gas` object plus the known mismatch rule; no expected value was changed.
22. **Do the tests have teeth?** I copied the code to a temp folder and applied 9 deliberate bugs (`>= 28` instead of `> 28`, keep future sessions, treat "None" as missing, use the baseline in the trend, accept kept > made, take the first rating as latest, drop the CE21 flag, add a private_note column, use a rounded mean for the share). Each was caught by at least one test.
23. **Oracle cross-check.** `analysis/compare_oracle.py` runs `analysis/oracle_A.py` unmodified and compares 21 values with the code. All 21 agree. Limit: I wrote both the oracle and the code from the same rules, so they share my reading of the rules. They do not share code.
24. Scope note: T0.3 (`main.py` and `/api/meta`) and T1.4 (`/api/data-checks`) were deferred because the Phase 3 instruction was "no API". The spec's `FlagResult`-returning signature was changed to `FlagHit` (the registry builds the `FlagResult`); `spec/design.md` section 5.2 and `docs/DECISIONS.md` (22) record it.
