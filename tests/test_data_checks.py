"""T1: one test per planted error A1..A16 (spec/design.md section 9.1) plus invariants.

API-level checks for A2 (a coach request for CE21 returns 403; partner and the Bank Alpha /
Head of function sponsor can open it) need the API and are deferred to Phase 3 T3.
"""
import json
import re
from datetime import date
from fractions import Fraction

import golden
import helpers
from app.rules.flags import caseload_counts, commitment_totals, evaluate_all
from app.rules.rating import coachee_gas, goal_trend, latest_rating, share_at_or_above_zero, valid_ratings


def flags_for(ctx, code):
    return [f for f in evaluate_all(ctx) if f.code == code]


def session(store, session_id):
    return next(s for s in store.sessions() if s.session_id == session_id)


# --------------------------------------------------------------------------- A1
def test_A1_duplicate_coachee_deduped(clean, issues_by_id, ctx):
    ids = [c.coachee_id for c in clean.coachees]
    assert ids.count("CE07") == 1
    assert len(ids) == 21
    (issue,) = issues_by_id["A1"]
    assert (issue.code, issue.handling, issue.file, issue.line) == ("DUPLICATE_ROW", "DEDUPED", "coachees.csv", 23)
    assert "line 8" in issue.message
    assert issue.coachee_id == "CE07"
    assert caseload_counts(ctx)["C02"] == 5  # not 6


# --------------------------------------------------------------------------- A2
def test_A2_unknown_coach_flagged(store, ctx, issues_by_id):
    ce21 = store.coachee("CE21")
    assert ce21 is not None and ce21.coach_id == "C05"
    (issue,) = issues_by_id["A2"]
    assert (issue.code, issue.handling, issue.row_key) == ("UNKNOWN_COACH", "FLAGGED", "CE21")
    # CE21 stays in GAS and in the share at or above 0
    assert coachee_gas(ctx, "CE21").n_goals > 0
    assert share_at_or_above_zero(ctx).denominator == 21
    # no coach owns CE21
    for coach in store.coaches():
        assert "CE21" not in [c.coachee_id for c in store.coachees() if c.coach_id == coach.coach_id]
    # not counted in any caseload check: C05 has no coaches.csv row, so no OVER_CASELOAD for it
    assert "C05" not in {f.subject_id for f in flags_for(ctx, "OVER_CASELOAD")}


# --------------------------------------------------------------------------- A3
def test_A3_c04_over_caseload(ctx):
    results = flags_for(ctx, "OVER_CASELOAD")
    assert [f.subject_id for f in results] == ["C04"]
    assert results[0].facts == {"active": 6, "max": 4}


# --------------------------------------------------------------------------- A4
def test_A4_orphan_goal_quarantined(store, ctx, clean, issues_by_id):
    assert "G050" not in [g.goal_id for g in store.goals()]
    assert len(store.goals()) == 49
    (issue,) = issues_by_id["A4"]
    assert (issue.code, issue.handling, issue.row_key, issue.coachee_id) == ("ORPHAN_GOAL", "QUARANTINED", "G050", None)
    assert all("G050" not in coachee_gas(ctx, c.coachee_id).goal_ids for c in store.coachees())
    assert share_at_or_above_zero(ctx) == share_at_or_above_zero(ctx, [c.coachee_id for c in store.coachees()])
    assert not any(s.goal_id == "G050" for s in store.sessions())


# --------------------------------------------------------------------------- A5
def test_A5_missing_baseline(store, ctx, issues_by_id):
    assert store.goal("G005").baseline_rating is None
    (issue,) = issues_by_id["A5"]
    assert (issue.code, issue.handling, issue.row_key) == ("BASELINE_MISSING", "FLAGGED", "G005")
    trend = goal_trend(ctx, "G005")
    assert trend.baseline is None and trend.delta == 1 and trend.label == "+1"


# --------------------------------------------------------------------------- A6
def test_A6_rating_out_of_range(store, ctx, issues_by_id):
    s = session(store, "S0023")
    assert s.gas_rating is None and s.rating_valid is False
    assert (s.commitments_made, s.commitments_kept, s.commitments_valid) == (4, 3, True)  # still counts
    assert [p.rating for p in valid_ratings(ctx, "G005")] == golden.GOAL_HISTORY["G005"]
    assert 3 not in [p.rating for p in valid_ratings(ctx, "G005")]
    assert latest_rating(ctx, "G005") == 2
    (issue,) = issues_by_id["A6"]
    assert (issue.code, issue.handling, issue.row_key) == ("RATING_OUT_OF_RANGE", "EXCLUDED_FIELD", "S0023")


# --------------------------------------------------------------------------- A7
def test_A7_blank_rating(store, ctx, issues_by_id):
    s = session(store, "S0058")
    assert s.gas_rating is None and s.rating_valid is False
    assert [p.rating for p in valid_ratings(ctx, "G012")] == golden.GOAL_HISTORY["G012"]
    assert latest_rating(ctx, "G012") == 0
    (issue,) = issues_by_id["A7"]
    assert (issue.code, issue.handling, issue.row_key) == ("RATING_BLANK", "EXCLUDED_FIELD", "S0058")


# --------------------------------------------------------------------------- A8
def test_A8_kept_exceeds_made(store, ctx, issues_by_id):
    s = session(store, "S0092")
    assert (s.commitments_made, s.commitments_kept, s.commitments_valid) == (None, None, False)
    assert s.rating_valid is True and s.gas_rating == 1  # the rating is still used
    assert "S0092" in [p.session_id for p in valid_ratings(ctx, "G019")]
    kept, made = commitment_totals(ctx, "CE09")
    assert (kept, made) == (42, 50)  # not 47 of 53
    assert round(kept / made, 2) == 0.84
    (issue,) = issues_by_id["A8"]
    assert (issue.code, issue.handling, issue.row_key) == ("COMMITMENTS_INCONSISTENT", "EXCLUDED_FIELD", "S0092")


# --------------------------------------------------------------------------- A9
def test_A9_ddmmyyyy_corrected(store, issues_by_id):
    s = session(store, "S0212")
    assert s.session_date == date(2026, 9, 22)
    (issue,) = issues_by_id["A9"]
    assert (issue.code, issue.handling, issue.row_key) == ("DATE_FORMAT_DDMMYYYY", "CORRECTED", "S0212")
    ordered = store.sessions(goal_id="G043")  # sorted by date
    assert [x.session_id for x in ordered] == sorted(x.session_id for x in ordered)
    assert [x.session_date for x in ordered] == sorted(x.session_date for x in ordered)


# -------------------------------------------------------------------------- A10
def test_A10_future_session_excluded(store, ctx, issues_by_id):
    assert "S0125" not in [s.session_id for s in store.sessions()]
    assert [p.rating for p in valid_ratings(ctx, "G025")] == golden.GOAL_HISTORY["G025"]
    assert latest_rating(ctx, "G025") == 1  # not 2
    assert coachee_gas(ctx, "CE11").mean == Fraction(1, 2)
    (issue,) = issues_by_id["A10"]
    assert (issue.code, issue.handling, issue.row_key) == ("SESSION_AFTER_AS_OF", "EXCLUDED_ROW", "S0125")


# -------------------------------------------------------------------------- A11
def test_A11_before_engagement_excluded(store, issues_by_id):
    assert "S0161" not in [s.session_id for s in store.sessions()]
    assert len(store.sessions(coachee_id="CE15")) == 14
    (issue,) = issues_by_id["A11"]
    assert (issue.code, issue.handling, issue.row_key) == ("SESSION_OUTSIDE_ENGAGEMENT", "EXCLUDED_ROW", "S0161")


# -------------------------------------------------------------------------- A12
def test_A12_escalation_yes_normalised(store, ctx, issues_by_id):
    assert session(store, "S0014").escalation == "Y"
    (issue,) = issues_by_id["A12"]
    assert (issue.code, issue.handling, issue.row_key) == ("ESCALATION_FLAG_NONCANONICAL", "CORRECTED", "S0014")
    ce02 = [f for f in flags_for(ctx, "ESCALATION") if f.subject_id == "CE02"]
    assert len(ce02) == 1 and ce02[0].facts["coach_id"] == "C01"
    assert ce02[0].reason == "Refer under the wellbeing protocol"
    assert ce02[0].visible_to == frozenset({"coach"})


# -------------------------------------------------------------------------- A13
def test_A13_note_text_never_in_issues(store, ctx, clean, issues_by_id):
    (issue,) = issues_by_id["A13"]
    assert (issue.code, issue.handling, issue.row_key) == ("ESCALATION_NOTE_SENSITIVE", "FLAGGED", "S0190")
    dump = json.dumps([i.__dict__ for i in store.issues()])
    assert "wellbeing concern" not in dump.lower() and "private coach note" not in dump.lower()
    assert "wellbeing" not in issue.message.lower()
    # the text exists only in private_notes, read by one method
    assert "wellbeing concern raised" in store.private_note("S0190")
    assert "private_note" not in store.table_columns("sessions")
    assert "note" not in " ".join(store.table_columns("sessions")).lower()
    ce17 = [f for f in flags_for(ctx, "ESCALATION") if f.subject_id == "CE17"]
    assert ce17 and ce17[0].facts["coach_id"] == "C04"
    assert "wellbeing concern" not in json.dumps(ce17[0].facts)


# -------------------------------------------------------------------------- A14
def test_A14_baseline_wording_info(issues_by_id):
    (issue,) = issues_by_id["A14"]
    assert (issue.code, issue.handling, issue.severity, issue.line) == ("BASELINE_LEVEL_WORDING", "FLAGGED", "info", None)
    assert len(set(re.findall(r"G\d{3}", issue.message))) == 12


# -------------------------------------------------------------------------- A15
def test_A15_none_track_info(issues_by_id):
    (issue,) = issues_by_id["A15"]
    assert (issue.code, issue.handling, issue.severity, issue.line) == ("NONE_STRING_TRACK", "FLAGGED", "info", None)
    assert len(set(re.findall(r"CE\d{2}", issue.message))) == 11


# -------------------------------------------------------------------------- A16
def test_A16_business_signals(ctx):
    sessions_flags = {f.subject_id: f for f in flags_for(ctx, "NO_SESSION_28D")}
    assert set(sessions_flags) == {"CE05", "CE12"}
    assert sessions_flags["CE05"].facts["days_since"] == 40 and sessions_flags["CE12"].facts["days_since"] == 40
    assert sessions_flags["CE05"].facts["last_session"] == "2026-10-31"
    (low,) = flags_for(ctx, "LOW_COMMITMENTS")
    assert low.subject_id == "CE14" and (low.facts["kept"], low.facts["made"]) == (5, 35)
    (flat,) = flags_for(ctx, "NO_RATING_CHANGE_3")
    assert flat.subject_id == "CE08" and flat.facts["goal_ids"] == ["G017", "G018"]


# ---------------------------------------------------------- counts and invariants
def test_issue_count_and_invariants(clean):
    assert [i.issue_id for i in clean.issues] == golden.ISSUE_IDS
    assert len(clean.issues) == 14
    for name, stats in clean.stats.items():
        assert stats.raw == golden.RAW_COUNTS[name]
        assert stats.kept == golden.KEPT_COUNTS[name]
        assert stats.raw == stats.kept + stats.deduped + stats.quarantined + stats.excluded_rows
    removed_lines = {("coachees.csv", 23), ("goals.csv", 51), ("sessions.csv", 126), ("sessions.csv", 162)}
    issue_lines = {(i.file, i.line) for i in clean.issues}
    assert removed_lines <= issue_lines
    assert len(clean.sessions) == 243


def test_every_issue_has_handling_effect_and_no_note_text(clean):
    for i in clean.issues:
        assert i.handling in {"DEDUPED", "QUARANTINED", "EXCLUDED_ROW", "EXCLUDED_FIELD", "CORRECTED", "FLAGGED"}
        assert i.effect.strip() and i.message.strip()
        assert "wellbeing" not in (i.message + i.effect).lower()


def test_source_files_unchanged(config):
    assert helpers.source_hashes(config.data_dir) == golden.SOURCE_SHA256
