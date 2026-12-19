# Data issues log: Tool A (1:1 Coaching Pathway Tracker)

As-of date: 2026-12-10. Source files in `data/toolA_coaching/` are never edited; every handling below is applied in the load layer.
Format: issue | file/column | evidence | handling | effect on results
Line numbers are file lines (header = line 1). Handling types: DEDUPED, QUARANTINED, EXCLUDED_ROW, EXCLUDED_FIELD, CORRECTED, FLAGGED. Handling is the implemented behaviour. Confirmed against the running tool: 14 records (A1, A2, A4 to A15); the partner screen shows 12.
Tools B and C issues were moved to `analysis/DATA_ISSUES_toolB_toolC.md` (not part of this submission).

A1 Exact duplicate coachee | coachees.csv, all columns | CE07 on lines 8 and 23, identical | DEDUPED, logged | 21 coachees, not 22. C02 caseload counts 5, not 6
A2 Coach not in coaches file | coachees.csv coach_id vs coaches.csv | CE21 (line 22) has coach C05; coaches.csv lists C01 to C04 | FLAGGED on Data Checks (partner view). CE21 kept | CE21 stays in GAS and in the share at or above 0. No coach can open CE21. Partner and sponsor scope (Bank Alpha, Head of function) still see CE21. Not counted in any caseload check
A3 Coach over maximum caseload (business flag, not a data error) | coaches.csv max_active_coachees vs coachees.csv coach_id | C04 maximum 4; 6 active coachees after dedupe | FLAGGED as OVER_CASELOAD, not a Data Checks row | Flag shown to coach C04 and the partner
A4 Orphan goal with truncated levels | goals.csv, G050 (line 51) | coachee_id CE99 is not in coachees.csv; levels read "Worse / No change / Expected / Better / Best"; no sessions | QUARANTINED, listed on Data Checks | Excluded from GAS and every pathway. 49 goals remain
A5 Missing baseline | goals.csv, baseline_rating | G005 (line 6, CE03) is blank | FLAGGED | Baseline shown as "missing", not imputed. Latest rating (2) and trend (+1) are unaffected because the baseline is not used in either
A6 Rating out of range | sessions.csv, gas_rating | S0023 (G005, CE03) = 3; valid range is -2 to +2 | EXCLUDED_FIELD (rating only) | Rating not used in latest, trend or flags. Session still counts for date and commitments (4 made, 3 kept). G005 latest = 2 (S0025)
A7 Missing rating | sessions.csv, gas_rating | S0058 (G012, CE06) is blank | EXCLUDED_FIELD (rating only) | As A6. G012 latest = 0 (S0060), trend 0
A8 Commitments kept greater than made | sessions.csv, commitments_kept | S0092 (CE09, G019): kept 5, made 3 | EXCLUDED_FIELD (commitments), listed on Data Checks | Row left out of the commitments ratio and displayed totals. CE09 ratio is 42 of 50 (84%), not 47 of 53. The rating (1) is still used
A9 Date not ISO | sessions.csv, session_date | S0212 (line 213, CE19) = 22/09/2026 | CORRECTED: parsed as DD/MM/YYYY (22 cannot be a month) | Date becomes 2026-09-22; session sits in the right order for G043
A10 Session dated after as-of | sessions.csv, session_date | S0125 (CE11, G025) = 2026-12-18; as-of is 2026-12-10 | EXCLUDED_ROW | Not used anywhere. G025 latest = 1, not 2. CE11 GAS = 0.50
A11 Session before engagement start | sessions.csv vs coachees.csv | S0161 (CE15) = 2026-06-26; engagement starts 2026-07-06 (needs a join) | EXCLUDED_ROW, listed | CE15 uses 14 of its 15 sessions. No latest rating or flag changes
A12 Non-standard escalation flag | sessions.csv, escalation_flag | S0014 (CE02) = "yes"; all other rows are Y or N | CORRECTED: normalised to Y | Coach C01 gets the alert for CE02
A13 Sensitive text in a private note | sessions.csv, private_note | S0190 (CE17) has flag Y and the note ends "wellbeing concern raised" | FLAGGED; note text never shown on Data Checks | Visible only to the assigned coach (C04). Never in sponsor, coachee or partner responses, and never sent to the AI
A14 Baseline conflicts with level wording | goals.csv, baseline_rating vs level_minus1 | 12 goals have baseline -2, but level -1 reads "No change from baseline" for all 50 goals | FLAGGED (info, one aggregated record) | Baseline shown as given. No effect on GAS
A15 Literal text "None" | coachees.csv, nationalisation_track | 11 rows contain the string None (not blank). A Phase 1 profiler treated it as null | FLAGGED (info, one aggregated record). Kept as a string | No effect on figures. Regression tests pin it
A16 Genuine signals (not errors) | sessions.csv | CE14 kept 5 of 35 commitments; CE05 and CE12 last had a session on 2026-10-31 (40 days before as-of); CE08 goals G017 and G018 have the same rating in their last 3 | Shown as coach flags (LOW_COMMITMENTS, NO_SESSION_28D, NO_RATING_CHANGE_3), not as Data Checks rows | Intended flags
