"""Validation: raw rows -> clean records plus a list of issues.

Pipeline (design section 3). Every removed, excluded, corrected or flagged item
produces an Issue. Source files are never changed. Issue messages never contain
private note text.

Issue IDs A1..A15 match logs/DATA_ISSUES.md. X1.. are defensive checks for data
shapes that do not occur in the sample files.
"""
from __future__ import annotations

import re
from collections import defaultdict
from datetime import date
from typing import Dict, List, Optional, Set, Tuple

from app.loader import (
    COLUMNS, FILES, RawData, RawRow, is_missing, parse_date, parse_int,
)
from app.models import (
    CleanData, Coach, Coachee, FileStats, Goal, Issue, Session,
)

PLACEHOLDER_NOTE = "Private coach note (placeholder)"
BASELINE_NOTE_TEXT = "no change"  # level -1 wording that conflicts with a -2 baseline
VALID_RATINGS = {-2, -1, 0, 1, 2}
# Issues that reveal an escalation. Only the assigned coach may see them (Q5).
COACH_ONLY_CODES = {"ESCALATION_FLAG_NONCANONICAL", "ESCALATION_NOTE_SENSITIVE", "ESCALATION_FLAG_INVALID"}

KEYS = {
    "coachees": "coachee_id",
    "coaches": "coach_id",
    "goals": "goal_id",
    "sessions": "session_id",
}

# code -> (issue_id, severity, handling, effect on results)
CATALOG: Dict[str, Tuple[str, str, str, str]] = {
    "DUPLICATE_ROW": ("A1", "warning", "DEDUPED", "Row counted once; the duplicate is not used."),
    "UNKNOWN_COACH": ("A2", "warning", "FLAGGED",
                      "Coachee stays in GAS and the share at or above 0. No coach can open this coachee. "
                      "Not counted in any caseload check."),
    "ORPHAN_GOAL": ("A4", "error", "QUARANTINED",
                    "Goal excluded from GAS and from every pathway."),
    "BASELINE_MISSING": ("A5", "warning", "FLAGGED",
                         "Baseline shown as missing and not imputed. Latest rating and trend do not use the baseline."),
    "RATING_OUT_OF_RANGE": ("A6", "warning", "EXCLUDED_FIELD",
                            "Rating not used in latest rating, trend or flags. The session still counts for its date and commitments."),
    "RATING_BLANK": ("A7", "warning", "EXCLUDED_FIELD",
                     "Rating not used in latest rating, trend or flags. The session still counts for its date and commitments."),
    "COMMITMENTS_INCONSISTENT": ("A8", "warning", "EXCLUDED_FIELD",
                                 "Commitments left out of the commitments ratio and displayed totals. The rating is still used."),
    "DATE_FORMAT_DDMMYYYY": ("A9", "info", "CORRECTED",
                             "Date parsed as DD/MM/YYYY. The row is used with the corrected date."),
    "SESSION_AFTER_AS_OF": ("A10", "warning", "EXCLUDED_ROW",
                            "Session not used anywhere (it is dated after the as-of date)."),
    "SESSION_OUTSIDE_ENGAGEMENT": ("A11", "warning", "EXCLUDED_ROW",
                                   "Session not used for latest rating, trend or flags (outside the engagement dates)."),
    "ESCALATION_FLAG_NONCANONICAL": ("A12", "warning", "CORRECTED",
                                     "Flag normalised (yes -> Y). The escalation is treated as set."),
    "ESCALATION_NOTE_SENSITIVE": ("A13", "info", "FLAGGED",
                                  "Note text is withheld here. Only the assigned coach may read it; it is never sent to the AI."),
    "BASELINE_LEVEL_WORDING": ("A14", "info", "FLAGGED",
                               "Baseline is shown as given. No effect on GAS."),
    "NONE_STRING_TRACK": ("A15", "info", "FLAGGED",
                          "Kept as the text None (no nationalisation track). No effect on figures."),
    # defensive checks (not present in the sample data)
    "KEY_CONFLICT": ("X1", "error", "QUARANTINED", "Rows with the same ID but different content are all left out."),
    "ORPHAN_SESSION": ("X2", "error", "QUARANTINED", "Session refers to a goal that does not exist; not used."),
    "SESSION_COACHEE_MISMATCH": ("X3", "error", "QUARANTINED", "Session coachee differs from its goal's coachee; not used."),
    "DATE_INVALID": ("X4", "error", "EXCLUDED_ROW", "Date could not be read; row not used."),
    "ESCALATION_FLAG_INVALID": ("X5", "warning", "FLAGGED", "Value not recognised; treated as not escalated."),
    "MALFORMED_ROW": ("X6", "error", "QUARANTINED", "Row has the wrong number of fields or no ID; not used."),
    "BASELINE_INVALID": ("X7", "warning", "EXCLUDED_FIELD", "Baseline not used."),
    "VALUE_INVALID": ("X8", "error", "QUARANTINED", "Row has an unusable value; not used."),
}


class ValidationInvariantError(AssertionError):
    """The row accounting does not add up. Start-up must fail rather than hide rows."""


def _issue_sort_key(issue: Issue) -> Tuple[int, int, str, int]:
    match = re.match(r"^([AX])(\d+)$", issue.issue_id)
    prefix = 0 if match and match.group(1) == "A" else 1
    number = int(match.group(2)) if match else 0
    return (prefix, number, issue.file, issue.line or 0)


class _Validator:
    def __init__(self, as_of: date) -> None:
        self.as_of = as_of
        self.issues: List[Issue] = []
        self.stats: Dict[str, FileStats] = {name: FileStats() for name in FILES}
        self.removed_lines: Set[Tuple[str, int]] = set()

    # ------------------------------------------------------------------ helpers
    def add(self, code: str, table: str, line: Optional[int], row_key: str, field_name: str,
            message: str, coachee_id: Optional[str] = None, summary: str = "") -> None:
        issue_id, severity, handling, effect = CATALOG[code]
        self.issues.append(Issue(
            issue_id=issue_id, code=code, severity=severity, file=FILES[table], line=line,
            row_key=row_key, field=field_name, message=message, handling=handling,
            effect=effect, coachee_id=coachee_id, summary=summary,
            coach_only=code in COACH_ONLY_CODES,
        ))

    def drop(self, table: str, line: int, kind: str) -> None:
        stats = self.stats[table]
        if kind == "deduped":
            stats.deduped += 1
        elif kind == "quarantined":
            stats.quarantined += 1
        elif kind == "excluded_rows":
            stats.excluded_rows += 1
        else:  # pragma: no cover
            raise ValueError(kind)
        self.removed_lines.add((FILES[table], line))

    # ------------------------------------------------- step 1 and 2: shape, dedupe
    def prepare(self, table: str, rows: List[RawRow]) -> List[RawRow]:
        """Malformed rows, exact duplicates (D4) and key conflicts. Returns usable rows."""
        key_field = KEYS[table]
        columns = COLUMNS[table]
        self.stats[table].raw = len(rows)

        usable: List[RawRow] = []
        for row in rows:
            if row.malformed or is_missing(row.values[key_field]):
                self.add("MALFORMED_ROW", table, row.line, row.values[key_field].strip() or f"line {row.line}",
                         key_field, "wrong number of fields or missing ID")
                self.drop(table, row.line, "quarantined")
            else:
                usable.append(row)

        seen: Dict[Tuple[str, ...], RawRow] = {}
        distinct: List[RawRow] = []
        for row in usable:
            signature = tuple(row.values[c] for c in columns)
            if signature in seen:
                first = seen[signature]
                self.add("DUPLICATE_ROW", table, row.line, row.values[key_field].strip(), "all columns",
                         f"identical to line {first.line}; kept line {first.line}, dropped line {row.line}",
                         coachee_id=self._coachee_of(table, row))
                self.drop(table, row.line, "deduped")
            else:
                seen[signature] = row
                distinct.append(row)

        by_key: Dict[str, List[RawRow]] = defaultdict(list)
        for row in distinct:
            by_key[row.values[key_field].strip()].append(row)
        result: List[RawRow] = []
        for row in distinct:
            key = row.values[key_field].strip()
            group = by_key[key]
            if len(group) > 1:
                lines = ", ".join(str(r.line) for r in group)
                self.add("KEY_CONFLICT", table, row.line, key, key_field,
                         f"same {key_field} on lines {lines} with different content")
                self.drop(table, row.line, "quarantined")
            else:
                result.append(row)
        return result

    @staticmethod
    def _coachee_of(table: str, row: RawRow) -> Optional[str]:
        if table == "coachees":
            return row.values["coachee_id"].strip()
        if table in ("goals", "sessions"):
            return row.values["coachee_id"].strip() or None
        return None

    # --------------------------------------------------------------------- tables
    def coaches(self, rows: List[RawRow]) -> List[Coach]:
        out: List[Coach] = []
        for row in rows:
            v = {k: x.strip() for k, x in row.values.items()}
            maximum = parse_int(v["max_active_coachees"])
            if maximum is None or maximum < 0:
                self.add("VALUE_INVALID", "coaches", row.line, v["coach_id"], "max_active_coachees",
                         f"not a whole number of 0 or more: {v['max_active_coachees']!r}")
                self.drop("coaches", row.line, "quarantined")
                continue
            out.append(Coach(v["coach_id"], v["coach_name"], v["languages"], maximum, row.line))
        return out

    def coachees(self, rows: List[RawRow], coach_ids: Set[str]) -> List[Coachee]:
        out: List[Coachee] = []
        for row in rows:
            v = {k: x.strip() for k, x in row.values.items()}
            cid = v["coachee_id"]
            start, start_fixed = parse_date(v["engagement_start"])
            end, end_fixed = parse_date(v["engagement_end"])
            if start is None or end is None or end < start:
                self.add("VALUE_INVALID", "coachees", row.line, cid, "engagement_start/engagement_end",
                         f"unusable engagement dates: {v['engagement_start']!r} to {v['engagement_end']!r}",
                         coachee_id=cid)
                self.drop("coachees", row.line, "quarantined")
                continue
            if start_fixed or end_fixed:
                self.add("DATE_FORMAT_DDMMYYYY", "coachees", row.line, cid, "engagement_start/engagement_end",
                         "date given as DD/MM/YYYY; parsed", coachee_id=cid)
            if v["coach_id"] not in coach_ids:
                shown = v["coach_id"] or "(blank)"
                self.add("UNKNOWN_COACH", "coachees", row.line, cid, "coach_id",
                         f"coach {shown} is not in coaches.csv", coachee_id=cid)
            out.append(Coachee(
                coachee_id=cid, display_name=v["display_name"], bank=v["bank"], sub_sector=v["sub_sector"],
                location=v["location"], function=v["function"], role_type=v["role_type"],
                nationalisation_track=v["nationalisation_track"], coach_id=v["coach_id"],
                sponsor_role=v["sponsor_role"], engagement_start=start, engagement_end=end,
                source_line=row.line,
            ))
        return out

    def goals(self, rows: List[RawRow], coachee_ids: Set[str]) -> List[Goal]:
        out: List[Goal] = []
        for row in rows:
            v = {k: x.strip() for k, x in row.values.items()}
            gid = v["goal_id"]
            if v["coachee_id"] not in coachee_ids:
                self.add("ORPHAN_GOAL", "goals", row.line, gid, "coachee_id",
                         f"coachee {v['coachee_id'] or '(blank)'} does not exist in coachees.csv "
                         f"(levels read: {v['level_minus2']!r}, {v['level_0']!r})")
                self.drop("goals", row.line, "quarantined")
                continue
            baseline: Optional[int] = None
            if is_missing(v["baseline_rating"]):
                self.add("BASELINE_MISSING", "goals", row.line, gid, "baseline_rating",
                         "baseline is blank", coachee_id=v["coachee_id"])
            else:
                parsed = parse_int(v["baseline_rating"])
                if parsed is None or parsed not in VALID_RATINGS:
                    self.add("BASELINE_INVALID", "goals", row.line, gid, "baseline_rating",
                             f"not a rating from -2 to 2: {v['baseline_rating']!r}", coachee_id=v["coachee_id"])
                else:
                    baseline = parsed
            out.append(Goal(
                goal_id=gid, coachee_id=v["coachee_id"], goal_statement=v["goal_statement"],
                competency=v["competency"], level_m2=v["level_minus2"], level_m1=v["level_minus1"],
                level_0=v["level_0"], level_p1=v["level_plus1"], level_p2=v["level_plus2"],
                baseline_rating=baseline, source_line=row.line,
            ))
        return out

    def sessions(self, rows: List[RawRow], goals: Dict[str, Goal],
                 coachees: Dict[str, Coachee], data: CleanData) -> None:
        for row in rows:
            raw = row.values
            v = {k: x.strip() for k, x in raw.items() if k != "private_note"}
            note = raw["private_note"]
            sid = v["session_id"]

            goal = goals.get(v["goal_id"])
            if goal is None:
                self.add("ORPHAN_SESSION", "sessions", row.line, sid, "goal_id",
                         f"goal {v['goal_id'] or '(blank)'} does not exist or was quarantined",
                         coachee_id=v["coachee_id"] or None)
                self.drop("sessions", row.line, "quarantined")
                continue
            if goal.coachee_id != v["coachee_id"]:
                self.add("SESSION_COACHEE_MISMATCH", "sessions", row.line, sid, "coachee_id",
                         f"session says {v['coachee_id']}, goal {goal.goal_id} belongs to {goal.coachee_id}",
                         coachee_id=goal.coachee_id)
                self.drop("sessions", row.line, "quarantined")
                continue
            cid = goal.coachee_id
            coachee = coachees[cid]

            when, fixed = parse_date(v["session_date"])
            if when is None:
                self.add("DATE_INVALID", "sessions", row.line, sid, "session_date",
                         f"cannot read date {v['session_date']!r}", coachee_id=cid)
                self.drop("sessions", row.line, "excluded_rows")
                continue
            if fixed:
                self.add("DATE_FORMAT_DDMMYYYY", "sessions", row.line, sid, "session_date",
                         f"{v['session_date']} parsed as DD/MM/YYYY = {when.isoformat()}", coachee_id=cid)
            if when > self.as_of:
                self.add("SESSION_AFTER_AS_OF", "sessions", row.line, sid, "session_date",
                         f"{when.isoformat()} is after the as-of date {self.as_of.isoformat()}", coachee_id=cid)
                self.drop("sessions", row.line, "excluded_rows")
                continue
            if when < coachee.engagement_start or when > coachee.engagement_end:
                self.add("SESSION_OUTSIDE_ENGAGEMENT", "sessions", row.line, sid, "session_date",
                         f"{when.isoformat()} is outside the engagement "
                         f"{coachee.engagement_start.isoformat()} to {coachee.engagement_end.isoformat()}",
                         coachee_id=cid)
                self.drop("sessions", row.line, "excluded_rows")
                continue

            # rating (field level)
            rating: Optional[int] = None
            rating_valid = False
            if is_missing(v["gas_rating"]):
                self.add("RATING_BLANK", "sessions", row.line, sid, "gas_rating", "rating is blank", coachee_id=cid)
            else:
                parsed = parse_int(v["gas_rating"])
                if parsed is None or parsed not in VALID_RATINGS:
                    self.add("RATING_OUT_OF_RANGE", "sessions", row.line, sid, "gas_rating",
                             f"rating {v['gas_rating']!r} is not a whole number from -2 to 2", coachee_id=cid)
                else:
                    rating, rating_valid = parsed, True

            # commitments (field level)
            made = parse_int(v["commitments_made"])
            kept = parse_int(v["commitments_kept"])
            commitments_valid = made is not None and kept is not None and 0 <= kept <= made
            if not commitments_valid:
                self.add("COMMITMENTS_INCONSISTENT", "sessions", row.line, sid, "commitments_kept",
                         f"kept {v['commitments_kept']!r} and made {v['commitments_made']!r} do not make sense "
                         "(kept must be a whole number from 0 up to made)", coachee_id=cid)
                made = kept = None

            # escalation flag (normalise)
            flag = v["escalation_flag"]
            lowered = flag.lower()
            if lowered in ("y", "yes"):
                escalation = "Y"
                if flag != "Y":
                    self.add("ESCALATION_FLAG_NONCANONICAL", "sessions", row.line, sid, "escalation_flag",
                             f"{flag!r} normalised to 'Y'", coachee_id=cid)
            elif lowered in ("n", "no"):
                escalation = "N"
                if flag != "N":
                    self.add("ESCALATION_FLAG_NONCANONICAL", "sessions", row.line, sid, "escalation_flag",
                             f"{flag!r} normalised to 'N'", coachee_id=cid)
            else:
                escalation = "N"
                self.add("ESCALATION_FLAG_INVALID", "sessions", row.line, sid, "escalation_flag",
                         f"value {flag!r} not recognised; treated as not escalated", coachee_id=cid)

            if not is_missing(note) and note.strip() != PLACEHOLDER_NOTE:
                self.add("ESCALATION_NOTE_SENSITIVE", "sessions", row.line, sid, "private_note",
                         f"session {sid} has note text beyond the placeholder; text withheld",
                         coachee_id=cid)

            data.sessions.append(Session(
                session_id=sid, goal_id=goal.goal_id, coachee_id=cid, session_date=when,
                gas_rating=rating, rating_valid=rating_valid,
                commitments_made=made, commitments_kept=kept, commitments_valid=commitments_valid,
                sponsor_checkin=v["sponsor_checkin"], escalation=escalation, source_line=row.line,
            ))
            data.private_notes[sid] = note

    # ------------------------------------------------------------------ aggregates
    def aggregates(self, data: CleanData) -> None:
        wording = [g.goal_id for g in data.goals
                   if g.baseline_rating == -2 and g.level_m1.strip().lower().startswith(BASELINE_NOTE_TEXT)]
        if wording:
            self.add("BASELINE_LEVEL_WORDING", "goals", None, f"{len(wording)} goals", "baseline_rating",
                     f"{len(wording)} goals have baseline -2 but level -1 reads 'No change from baseline': "
                     + ", ".join(wording),
                     summary=f"{len(wording)} goals have baseline -2 but level -1 reads 'No change from baseline'.")
        none_track = [c.coachee_id for c in data.coachees if c.nationalisation_track == "None"]
        if none_track:
            self.add("NONE_STRING_TRACK", "coachees", None, f"{len(none_track)} coachees", "nationalisation_track",
                     f"{len(none_track)} coachees have the text 'None' as track (a real value, not missing): "
                     + ", ".join(none_track),
                     summary=f"{len(none_track)} coachees have the text 'None' as track (a real value, not missing).")

    # ------------------------------------------------------------------ invariants
    def check_invariants(self, data: CleanData) -> None:
        kept = {
            "coachees": len(data.coachees), "coaches": len(data.coaches),
            "goals": len(data.goals), "sessions": len(data.sessions),
        }
        for name, stats in self.stats.items():
            stats.kept = kept[name]
            if stats.raw != stats.kept + stats.removed():
                raise ValidationInvariantError(
                    f"{FILES[name]}: raw {stats.raw} != kept {stats.kept} + removed {stats.removed()}"
                )
        issue_lines = {(i.file, i.line) for i in self.issues if i.line is not None}
        silent = sorted(self.removed_lines - issue_lines)
        if silent:
            raise ValidationInvariantError(f"rows removed without an issue record: {silent}")

    # ------------------------------------------------------------------------ run
    def run(self, raw: RawData) -> CleanData:
        data = CleanData()
        coaches = self.coaches(self.prepare("coaches", raw.tables["coaches"]))
        coachees = self.coachees(self.prepare("coachees", raw.tables["coachees"]), {c.coach_id for c in coaches})
        coachee_map = {c.coachee_id: c for c in coachees}
        goals = self.goals(self.prepare("goals", raw.tables["goals"]), set(coachee_map))
        goal_map = {g.goal_id: g for g in goals}
        data.coaches, data.coachees, data.goals = coaches, coachees, goals
        self.sessions(self.prepare("sessions", raw.tables["sessions"]), goal_map, coachee_map, data)
        self.aggregates(data)
        self.check_invariants(data)
        data.issues = sorted(self.issues, key=_issue_sort_key)
        data.stats = self.stats
        return data


def validate(raw: RawData, as_of: date) -> CleanData:
    """Validate raw rows against the as-of date and return clean data plus issues."""
    return _Validator(as_of).run(raw)
