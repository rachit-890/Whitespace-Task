"""Defensive validation paths, run through the real pipeline with fixture CSVs."""
from datetime import date

import pytest

import helpers
from helpers import coachee_row, coach_row, goal_row, session_row
from app.loader import COLUMNS, DataFormatError, FILES, load_raw
from app.validation import validate


def run(tmp_path, **tables):
    folder = helpers.write_fixture(tmp_path / "fx", **tables)
    return validate(load_raw(folder), helpers.AS_OF)


def codes(clean):
    return [i.code for i in clean.issues]


def test_clean_fixture_has_no_issues(tmp_path):
    clean = run(tmp_path, sessions=[session_row()])
    assert clean.issues == [] and len(clean.sessions) == 1


def test_same_id_different_content_is_quarantined(tmp_path):
    clean = run(tmp_path, goals=[goal_row(), goal_row(goal_statement="different")], sessions=[])
    assert clean.goals == [] and codes(clean) == ["KEY_CONFLICT", "KEY_CONFLICT"]
    assert clean.stats["goals"].quarantined == 2


def test_session_for_unknown_goal_is_quarantined(tmp_path):
    clean = run(tmp_path, sessions=[session_row(goal_id="G999")])
    assert clean.sessions == [] and codes(clean) == ["ORPHAN_SESSION"]


def test_session_whose_coachee_differs_from_goal_is_quarantined(tmp_path):
    clean = run(tmp_path, coachees=[coachee_row(), coachee_row(coachee_id="CE02")],
                sessions=[session_row(coachee_id="CE02")])
    assert clean.sessions == [] and codes(clean) == ["SESSION_COACHEE_MISMATCH"]


@pytest.mark.parametrize("bad", ["2026-13-45", "31/02/2026", "10-12-2026", "yesterday", ""])
def test_unreadable_session_date_is_excluded_not_crashed(tmp_path, bad):
    clean = run(tmp_path, sessions=[session_row(session_date=bad)])
    assert clean.sessions == [] and codes(clean) == ["DATE_INVALID"]


def test_session_after_engagement_end_is_excluded(tmp_path):
    clean = run(tmp_path, coachees=[coachee_row(engagement_end="2026-08-31")], sessions=[session_row(session_date="2026-09-01")])
    assert clean.sessions == [] and codes(clean) == ["SESSION_OUTSIDE_ENGAGEMENT"]


def test_session_on_as_of_date_is_included_and_next_day_is_not(tmp_path):
    clean = run(tmp_path, sessions=[session_row(session_id="S1", session_date="2026-12-10"),
                                    session_row(session_id="S2", session_date="2026-12-11")])
    assert [s.session_id for s in clean.sessions] == ["S1"] and codes(clean) == ["SESSION_AFTER_AS_OF"]


@pytest.mark.parametrize("raw,expected,issue", [
    ("Y", "Y", []), ("N", "N", []), ("yes", "Y", ["ESCALATION_FLAG_NONCANONICAL"]),
    ("YES", "Y", ["ESCALATION_FLAG_NONCANONICAL"]), ("no", "N", ["ESCALATION_FLAG_NONCANONICAL"]),
    ("maybe", "N", ["ESCALATION_FLAG_INVALID"]), ("", "N", ["ESCALATION_FLAG_INVALID"]),
])
def test_escalation_normalisation(tmp_path, raw, expected, issue):
    clean = run(tmp_path, sessions=[session_row(escalation_flag=raw)])
    assert clean.sessions[0].escalation == expected and codes(clean) == issue


@pytest.mark.parametrize("raw,code", [("abc", "RATING_OUT_OF_RANGE"), ("1.5", "RATING_OUT_OF_RANGE"),
                                       ("-3", "RATING_OUT_OF_RANGE"), ("  ", "RATING_BLANK")])
def test_bad_ratings_are_excluded_but_session_kept(tmp_path, raw, code):
    clean = run(tmp_path, sessions=[session_row(gas_rating=raw)])
    assert codes(clean) == [code]
    assert clean.sessions[0].rating_valid is False and clean.sessions[0].gas_rating is None


@pytest.mark.parametrize("made,kept", [("3", "4"), ("x", "1"), ("3", ""), ("-1", "0")])
def test_bad_commitments_are_excluded_from_ratio(tmp_path, made, kept):
    clean = run(tmp_path, sessions=[session_row(commitments_made=made, commitments_kept=kept)])
    s = clean.sessions[0]
    assert codes(clean) == ["COMMITMENTS_INCONSISTENT"]
    assert (s.commitments_made, s.commitments_kept, s.commitments_valid) == (None, None, False)


def test_invalid_baseline_is_excluded_and_blank_is_flagged(tmp_path):
    clean = run(tmp_path, goals=[goal_row(goal_id="G001", baseline_rating="7"), goal_row(goal_id="G002", baseline_rating="")])
    assert sorted(codes(clean)) == ["BASELINE_INVALID", "BASELINE_MISSING"]
    assert [g.baseline_rating for g in clean.goals] == [None, None]


def test_bad_coach_max_and_bad_engagement_dates_are_quarantined(tmp_path):
    clean = run(tmp_path, coaches=[coach_row(max_active_coachees="many")],
                coachees=[coachee_row(engagement_start="2027-03-01", engagement_end="2026-06-01")], goals=[])
    assert clean.coaches == [] and clean.coachees == []
    assert codes(clean).count("VALUE_INVALID") == 2


def test_dd_mm_engagement_date_is_corrected(tmp_path):
    clean = run(tmp_path, coachees=[coachee_row(engagement_start="01/06/2026")], goals=[])
    assert clean.coachees[0].engagement_start == date(2026, 6, 1) and codes(clean) == ["DATE_FORMAT_DDMMYYYY"]


def test_ragged_and_idless_rows_are_quarantined(tmp_path):
    folder = helpers.write_fixture(tmp_path / "fx", sessions=[])
    path = folder / FILES["goals"]
    with open(path, "a", newline="") as handle:
        handle.write("G777,CE01,only three fields\r\n,CE01,x,x,x,x,x,x,x,1\r\n")
    clean = validate(load_raw(folder), helpers.AS_OF)
    assert codes(clean) == ["MALFORMED_ROW", "MALFORMED_ROW"] and len(clean.goals) == 1


def test_exact_duplicate_in_any_file_is_deduped(tmp_path):
    clean = run(tmp_path, goals=[goal_row(), goal_row()])
    assert len(clean.goals) == 1 and codes(clean) == ["DUPLICATE_ROW"]


def test_wrong_header_or_missing_file_stops_with_a_clear_error(tmp_path):
    folder = helpers.write_fixture(tmp_path / "fx")
    (folder / FILES["goals"]).write_text("wrong,header\r\n1,2\r\n")
    with pytest.raises(DataFormatError):
        load_raw(folder)
    (folder / FILES["goals"]).unlink()
    with pytest.raises(DataFormatError):
        load_raw(folder)


def test_loader_opens_files_read_only(tmp_path):
    folder = helpers.write_fixture(tmp_path / "fx", sessions=[session_row()])
    before = helpers.source_hashes(folder)
    validate(load_raw(folder), helpers.AS_OF)
    assert helpers.source_hashes(folder) == before
