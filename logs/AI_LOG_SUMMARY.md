# AI log summary: five entries

Tool: Kiro CLI (the model was chosen automatically by the service; its name is not shown).

Format of each entry: prompt | AI output | what was wrong | how caught | test that now prevents it.

Source: every entry below is an event recorded in `logs/AI_LOG.md`; the entry or section it comes from is named in the first column. The "prompt" column paraphrases the task that log entry describes, because the log does not store prompts word for word.

**Who caught each error:** Four were caught by the AI and one (entry 4, the "None" in Flags) was caught by the owner.

| # | prompt | AI output | what was wrong | how caught (and by whom) | test that now prevents it |
|---|---|---|---|---|---|
| 1 | Phase 1: profile every dataset with scripts and report nulls, duplicates and bad values (AI_LOG: "Where the AI was wrong", first bullet) | A profiler that counted the text `None` as a missing value, and reported 11 nulls in `coachees.csv` `nationalisation_track` | `None` is a real value ("no nationalisation track"), not a null. The report would have treated 11 coachees as missing data | **Caught by the AI**, reading the value counts printed beside the null count (`'None': 11`), which showed a literal string | `tests/test_none_regression.py`: `test_none_string_is_not_null`, `test_is_missing_only_empty`, `test_none_survives_sqlite_roundtrip`, `test_no_pandas_na_defaults` |
| 2 | Phase 3: build the loader and validation, and list every removed row with an issue (AI_LOG entry 19) | A start-up check meant to prove that every removed row has an issue record | The check compared against `data.issues` before it was assigned, so it saw an empty list and rejected every removed row: `ValidationInvariantError: rows removed without an issue record: [('coachees.csv', 23), ('goals.csv', 51), ('sessions.csv', 126), ('sessions.csv', 162)]` | **Caught by the AI**: the start-up check itself failed loudly on the first run of `python -m app.loader --report`, and the AI diagnosed it from the error (the check was right to fail; the code feeding it was wrong) | The start-up invariant (it fails the app rather than hide rows) and `test_issue_count_and_invariants` |
| 3 | Phase 4: add the API and role rules; "the partner sees no escalation flag or alert" (AI_LOG entry 26) | Phase 3 Data Checks wording for two records: "session S0190 has note text beyond the placeholder and is escalated" and "'yes' normalised to 'Y' ... escalation is treated as set" | Under the spec's "partner sees all issues", the partner would learn which coachees are escalated through the Data Checks page, breaking the privacy rule | **Caught by the AI** while planning the tests, before any test ran | `test_the_partner_gets_no_trace_of_escalation_in_data_checks`, `test_partner_sees_every_issue_except_escalation_related`, `test_partner_responses_have_no_escalation_flag_alert_or_wellbeing_text` |
| 4 | Phase 5/6: build the coach caseload screen (AI_LOG entry 50) | A coach caseload table with a Flags column | Coachees with no flags showed the literal text "None", the same string as the `nationalisation_track` data trap, so it reads as a null. All 203 tests passed | **Caught by the owner (Rachit)**, by looking at the coach screen | A static test that fails if the UI scripts use "None" as display text, and a browser check that reads every Flags cell |
| 5 | Phase 5: serve the UI at "/" and check it (AI_LOG entries 36, 37 and 46) | A web page whose first 46 browser checks passed | Defects the checks could not see: the alert read "Coachee 17 Refer under the wellbeing protocol" with no separator; the "Who needs attention" table was sorted by name; note dates wrapped mid-date on a phone; chart labels collided with the axis and each other | **Caught by the AI**, by looking at its own screenshots after the checks were green (the checks alone would not have caught them) | Browser checks added later (entry 46): "alert banner separates the name from the alert text", "caseload opens with the flagged coachee first", "note dates never wrap mid-date", plus the mobile no-overflow checks. **Gap:** the chart label collisions still have no automated check; they were fixed and re-captured by eye only |

## How I verified AI output(run from the repo root)

- Grepped the planted errors in the raw CSVs and compared them with the analysis.
- Ran an independent script, `tools/tools/verify_A.py (run from the repo root)`, using only the `csv` module, which matched the oracle on GAS, mean, share, CE09 commitments, G025 and S0161.
- Ran the pushed repo from a fresh `git clone` and its 225 tests.
- Checked each role by hand in the browser, including the sponsor response in the network tab.
- Spotted the literal "None" in the Flags column by looking at the screen (entry 4).
