"""Plain data classes shared by the loader, validation, store and rules."""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from typing import Dict, List, Optional


@dataclass(frozen=True)
class Coachee:
    coachee_id: str
    display_name: str
    bank: str
    sub_sector: str
    location: str
    function: str
    role_type: str
    nationalisation_track: str  # the literal text "None" is a normal value
    coach_id: str
    sponsor_role: str
    engagement_start: date
    engagement_end: date
    source_line: int


@dataclass(frozen=True)
class Coach:
    coach_id: str
    coach_name: str
    languages: str
    max_active_coachees: int
    source_line: int


@dataclass(frozen=True)
class Goal:
    goal_id: str
    coachee_id: str
    goal_statement: str
    competency: str
    level_m2: str
    level_m1: str
    level_0: str
    level_p1: str
    level_p2: str
    baseline_rating: Optional[int]  # None when blank or invalid
    source_line: int


@dataclass(frozen=True)
class Session:
    """One goal in one session. There is deliberately no private_note field."""

    session_id: str
    goal_id: str
    coachee_id: str
    session_date: date
    gas_rating: Optional[int]  # None when the rating is not valid
    rating_valid: bool
    commitments_made: Optional[int]  # None when the commitments are not valid
    commitments_kept: Optional[int]
    commitments_valid: bool
    sponsor_checkin: str
    escalation: str  # normalised to "Y" or "N"
    source_line: int


@dataclass(frozen=True)
class RatingRow:
    """The only session columns the rating rules need (no commitments, escalation or notes)."""

    session_id: str
    goal_id: str
    coachee_id: str
    session_date: date
    gas_rating: Optional[int]
    rating_valid: bool


@dataclass(frozen=True)
class CommitmentRow:
    session_date: date
    commitments_made: Optional[int]
    commitments_kept: Optional[int]
    commitments_valid: bool


@dataclass(frozen=True)
class EscalationRow:
    session_id: str
    session_date: date
    escalation: str


@dataclass(frozen=True)
class SponsorCheckinRow:
    session_date: date
    sponsor_checkin: str  # "Y" or "N" as recorded


@dataclass(frozen=True)
class NoteRow:
    """Returned only to the assigned coach's notes route."""

    session_id: str
    session_date: date
    escalation: str
    note: str


@dataclass(frozen=True)
class Issue:
    issue_id: str  # A1..A15 for the planted errors; X1.. for defensive checks
    code: str
    severity: str  # error | warning | info
    file: str
    line: Optional[int]  # None for aggregated records
    row_key: str
    field: str
    message: str  # never contains private note text
    handling: str  # DEDUPED | QUARANTINED | EXCLUDED_ROW | EXCLUDED_FIELD | CORRECTED | FLAGGED
    effect: str  # plain-language effect on results
    coachee_id: Optional[str] = None  # None means file-level
    summary: str = ""  # count-only wording safe for coaches (aggregated records)
    coach_only: bool = False  # escalation-related: never shown to the partner


@dataclass
class FileStats:
    raw: int = 0
    kept: int = 0
    deduped: int = 0
    quarantined: int = 0
    excluded_rows: int = 0

    def removed(self) -> int:
        return self.deduped + self.quarantined + self.excluded_rows


@dataclass
class CleanData:
    coachees: List[Coachee] = field(default_factory=list)
    coaches: List[Coach] = field(default_factory=list)
    goals: List[Goal] = field(default_factory=list)
    sessions: List[Session] = field(default_factory=list)
    private_notes: Dict[str, str] = field(default_factory=dict)  # session_id -> note
    issues: List[Issue] = field(default_factory=list)
    stats: Dict[str, FileStats] = field(default_factory=dict)
