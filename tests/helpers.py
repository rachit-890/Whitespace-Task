"""Builders for small fixture CSV folders, so edge cases run through the real pipeline."""
import csv
import hashlib
from datetime import date
from pathlib import Path

from app.context import RuleContext
from app.loader import COLUMNS, FILES, load_raw
from app.store import Store
from app.validation import validate

AS_OF = date(2026, 12, 10)


def coach_row(**kw):
    row = {"coach_id": "C01", "coach_name": "Coach A", "languages": "English", "max_active_coachees": "5"}
    row.update(kw)
    return row


def coachee_row(**kw):
    row = {
        "coachee_id": "CE01", "display_name": "Coachee 01", "bank": "Bank A", "sub_sector": "Retail banking",
        "location": "Dubai", "function": "Treasury", "role_type": "Finance", "nationalisation_track": "Emiratisation",
        "coach_id": "C01", "sponsor_role": "Line manager", "engagement_start": "2026-06-01",
        "engagement_end": "2027-03-01",
    }
    row.update(kw)
    return row


def goal_row(**kw):
    row = {
        "goal_id": "G001", "coachee_id": "CE01", "goal_statement": "Improve X", "competency": "X",
        "level_minus2": "worse", "level_minus1": "No change from baseline", "level_0": "expected",
        "level_plus1": "better", "level_plus2": "best", "baseline_rating": "-1",
    }
    row.update(kw)
    return row


def session_row(**kw):
    row = {
        "session_id": "S0001", "goal_id": "G001", "coachee_id": "CE01", "session_date": "2026-09-01",
        "gas_rating": "0", "commitments_made": "3", "commitments_kept": "3", "sponsor_checkin": "Y",
        "private_note": "Private coach note (placeholder)", "escalation_flag": "N",
    }
    row.update(kw)
    return row


def write_fixture(folder: Path, coaches=None, coachees=None, goals=None, sessions=None) -> Path:
    data = {
        "coaches": coaches if coaches is not None else [coach_row()],
        "coachees": coachees if coachees is not None else [coachee_row()],
        "goals": goals if goals is not None else [goal_row()],
        "sessions": sessions if sessions is not None else [],
    }
    folder.mkdir(parents=True, exist_ok=True)
    for name, rows in data.items():
        with open(folder / FILES[name], "w", newline="", encoding="utf-8") as handle:
            writer = csv.DictWriter(handle, fieldnames=COLUMNS[name])
            writer.writeheader()
            writer.writerows(rows)
    return folder


def context_from(folder: Path, as_of: date = AS_OF):
    clean = validate(load_raw(folder), as_of)
    return RuleContext(store=Store(clean), as_of=as_of), clean


def sha256_of(path: Path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def source_hashes(folder: Path) -> dict:
    return {name: sha256_of(Path(folder) / name) for name in FILES.values()}
