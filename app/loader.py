"""CSV loading (read-only) and the small parsing helpers.

Rules (requirements R2):
- The only missing value is an empty or whitespace-only field.
- The text "None", "NA", "N/A", "null" is an ordinary string.
- No NA conversion of any kind. The csv module is used on purpose.
- Source files are opened for reading only.

Debug command: python -m app.loader --report
"""
from __future__ import annotations

import csv
import re
import sys
from dataclasses import dataclass, field
from datetime import date, datetime
from pathlib import Path
from typing import Dict, List, Optional, Tuple

FILES: Dict[str, str] = {
    "coachees": "coachees.csv",
    "coaches": "coaches.csv",
    "goals": "goals.csv",
    "sessions": "sessions.csv",
}

COLUMNS: Dict[str, List[str]] = {
    "coachees": [
        "coachee_id", "display_name", "bank", "sub_sector", "location", "function",
        "role_type", "nationalisation_track", "coach_id", "sponsor_role",
        "engagement_start", "engagement_end",
    ],
    "coaches": ["coach_id", "coach_name", "languages", "max_active_coachees"],
    "goals": [
        "goal_id", "coachee_id", "goal_statement", "competency", "level_minus2",
        "level_minus1", "level_0", "level_plus1", "level_plus2", "baseline_rating",
    ],
    "sessions": [
        "session_id", "goal_id", "coachee_id", "session_date", "gas_rating",
        "commitments_made", "commitments_kept", "sponsor_checkin", "private_note",
        "escalation_flag",
    ],
}

_ISO_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
_DMY_RE = re.compile(r"^\d{2}/\d{2}/\d{4}$")
_INT_RE = re.compile(r"^-?\d+$")


class DataFormatError(Exception):
    """A source file cannot be read at all (missing file or wrong header)."""


@dataclass
class RawRow:
    line: int  # line number in the CSV file (header is line 1)
    values: Dict[str, str]
    malformed: bool = False  # wrong number of fields


@dataclass
class RawData:
    data_dir: Path
    tables: Dict[str, List[RawRow]] = field(default_factory=dict)


def is_missing(value: Optional[str]) -> bool:
    """True only for None, an empty string or whitespace. "None" is NOT missing."""
    return value is None or value.strip() == ""


def parse_int(value: Optional[str]) -> Optional[int]:
    if value is None:
        return None
    s = value.strip()
    return int(s) if _INT_RE.match(s) else None


def parse_date(value: Optional[str]) -> Tuple[Optional[date], bool]:
    """Parse ISO first, then DD/MM/YYYY (decision D3).

    Returns (date or None, was_corrected). was_corrected is True for DD/MM/YYYY.
    """
    if value is None:
        return None, False
    s = value.strip()
    if _ISO_RE.match(s):
        try:
            return date.fromisoformat(s), False
        except ValueError:
            return None, False
    if _DMY_RE.match(s):
        try:
            return datetime.strptime(s, "%d/%m/%Y").date(), True
        except ValueError:
            return None, False
    return None, False


def read_table(path: Path, expected_columns: List[str]) -> List[RawRow]:
    """Read one CSV into raw rows, without interpreting any value."""
    if not path.is_file():
        raise DataFormatError(f"missing file: {path}")
    rows: List[RawRow] = []
    with open(path, "r", newline="", encoding="utf-8-sig") as handle:  # read-only
        reader = csv.DictReader(handle, restkey="__extra__", restval=None)
        if reader.fieldnames != expected_columns:
            raise DataFormatError(
                f"{path.name}: expected columns {expected_columns}, got {reader.fieldnames}"
            )
        for record in reader:
            malformed = "__extra__" in record or any(v is None for v in record.values())
            values = {c: (record.get(c) or "") for c in expected_columns}
            rows.append(RawRow(line=reader.line_num, values=values, malformed=malformed))
    return rows


def load_raw(data_dir: Path) -> RawData:
    data_dir = Path(data_dir)
    raw = RawData(data_dir=data_dir)
    for name, filename in FILES.items():
        raw.tables[name] = read_table(data_dir / filename, COLUMNS[name])
    return raw


def main(argv: Optional[List[str]] = None) -> int:
    args = sys.argv[1:] if argv is None else argv
    if "--report" not in args:
        print("usage: python -m app.loader --report")
        return 2
    from app.config import get_config
    from app.validation import validate

    config = get_config()
    raw = load_raw(config.data_dir)
    clean = validate(raw, config.as_of)
    print(f"data dir : {config.data_dir}")
    print(f"as-of    : {config.as_of.isoformat()}")
    print(f"{'file':10} {'raw':>5} {'kept':>5} {'deduped':>8} {'quarantined':>12} {'excluded':>9}")
    for name in FILES:
        s = clean.stats[name]
        print(f"{name:10} {s.raw:>5} {s.kept:>5} {s.deduped:>8} {s.quarantined:>12} {s.excluded_rows:>9}")
    print(f"issues   : {len(clean.issues)}")
    for issue in clean.issues:
        where = f"{issue.file}:{issue.line}" if issue.line else issue.file
        print(f"  {issue.issue_id:4} {issue.code:30} {issue.handling:15} {where:20} {issue.row_key}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
