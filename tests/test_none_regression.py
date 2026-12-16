"""Regression tests for the Phase 1 bug: the text "None" was read as null.

A profiler counted nationalisation_track = "None" as 11 nulls. "None" is a real value ("no track").
"""
from pathlib import Path

import golden
import helpers
from app.loader import is_missing, load_raw
from app.validation import validate


def test_none_string_is_not_null(clean, tmp_path):
    tracks = [c.nationalisation_track for c in clean.coachees]
    assert all(isinstance(t, str) for t in tracks)
    assert tracks.count("None") == 11
    counts = {}
    for t in tracks:
        counts[t] = counts.get(t, 0) + 1
    assert counts == golden.TRACK_COUNTS  # no null entry
    # other look-alike words also stay strings through the full pipeline
    rows = [helpers.coachee_row(coachee_id=f"CE0{i}", nationalisation_track=word)
            for i, word in enumerate(["None", "NA", "N/A", "null"], start=1)]
    folder = helpers.write_fixture(tmp_path / "fx", coachees=rows, goals=[])
    kept = validate(load_raw(folder), helpers.AS_OF).coachees
    assert [c.nationalisation_track for c in kept] == ["None", "NA", "N/A", "null"]


def test_is_missing_only_empty():
    assert is_missing("") and is_missing("   ") and is_missing(None)
    for word in ("None", "NA", "N/A", "null", "nan", "0", "-"):
        assert not is_missing(word), word


def test_none_survives_sqlite_roundtrip(clean, store):
    none_ids = [c.coachee_id for c in clean.coachees if c.nationalisation_track == "None"]
    assert len(none_ids) == 11
    for cid in none_ids:
        assert store.coachee(cid).nationalisation_track == "None"
        assert store.value_type(cid) == "text"  # stored as TEXT, never NULL
    assert all(store.value_type(c.coachee_id) == "text" for c in store.coachees())


def test_no_pandas_na_defaults():
    """Guard: no pandas, and no NA-conversion options anywhere in the app code."""
    root = Path(__file__).resolve().parent.parent / "app"
    forbidden = ("pandas", "na_values", "keep_default_na")
    for path in root.rglob("*.py"):
        text = path.read_text()
        for word in forbidden:
            assert word not in text, f"{word} found in {path}"
