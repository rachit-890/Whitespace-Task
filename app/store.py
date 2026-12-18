"""In-memory SQLite store. This is the only module that contains SQL.

Privacy by construction:
- The `sessions` table has NO private_note column. Note text lives in `private_notes`.
- Note text is read by exactly one method, `private_notes_for_coachee()` (plus the single-row
  `private_note()` kept for tests). The API calls it only from the assigned coach's notes route.
- Application code reads sessions through narrow methods (`rating_rows`, `commitment_rows`,
  `session_dates`, `escalation_rows`) that select only the columns a caller needs, so a sponsor
  request never selects commitments, escalation flags or notes from the database.
  `sessions()` (all non-note columns) exists for tests and diagnostics only.
"""
from __future__ import annotations

import sqlite3
import threading
from datetime import date
from typing import Any, Dict, List, Optional, Sequence

from app.models import (
    CleanData, Coach, Coachee, CommitmentRow, EscalationRow, FileStats, Goal, Issue, NoteRow,
    RatingRow, Session, SponsorCheckinRow,
)

TABLES = {"coachees", "coaches", "goals", "sessions", "private_notes", "issues"}

SCHEMA = """
CREATE TABLE coachees (
    coachee_id TEXT PRIMARY KEY, display_name TEXT, bank TEXT, sub_sector TEXT, location TEXT,
    function TEXT, role_type TEXT, nationalisation_track TEXT, coach_id TEXT, sponsor_role TEXT,
    engagement_start TEXT, engagement_end TEXT, source_line INTEGER
);
CREATE TABLE coaches (
    coach_id TEXT PRIMARY KEY, coach_name TEXT, languages TEXT, max_active_coachees INTEGER, source_line INTEGER
);
CREATE TABLE goals (
    goal_id TEXT PRIMARY KEY, coachee_id TEXT, goal_statement TEXT, competency TEXT,
    level_m2 TEXT, level_m1 TEXT, level_0 TEXT, level_p1 TEXT, level_p2 TEXT,
    baseline_rating INTEGER, source_line INTEGER
);
CREATE TABLE sessions (
    session_id TEXT PRIMARY KEY, goal_id TEXT, coachee_id TEXT, session_date TEXT,
    gas_rating INTEGER, rating_valid INTEGER, commitments_made INTEGER, commitments_kept INTEGER,
    commitments_valid INTEGER, sponsor_checkin TEXT, escalation TEXT, source_line INTEGER
);
CREATE TABLE private_notes (session_id TEXT PRIMARY KEY, note TEXT);
CREATE TABLE issues (
    seq INTEGER PRIMARY KEY, issue_id TEXT, code TEXT, severity TEXT, file TEXT, line INTEGER,
    row_key TEXT, field TEXT, message TEXT, handling TEXT, effect TEXT, coachee_id TEXT,
    summary TEXT, coach_only INTEGER
);
"""


class Store:
    def __init__(self, clean: CleanData) -> None:
        # Routes run in a thread pool, so the connection must be usable from other threads.
        # All access goes through _all()/_one(), which hold a lock.
        self._conn = sqlite3.connect(":memory:", check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        self._lock = threading.Lock()
        self._conn.executescript(SCHEMA)
        self.stats: Dict[str, FileStats] = clean.stats
        self._load(clean)

    # ------------------------------------------------------------- query helpers
    def _all(self, sql: str, args: Sequence[Any] = ()) -> List[sqlite3.Row]:
        with self._lock:
            return self._conn.execute(sql, tuple(args)).fetchall()

    def _one(self, sql: str, args: Sequence[Any] = ()) -> Optional[sqlite3.Row]:
        with self._lock:
            return self._conn.execute(sql, tuple(args)).fetchone()

    # ---------------------------------------------------------------- loading
    def _load(self, clean: CleanData) -> None:
        c = self._conn
        c.executemany(
            "INSERT INTO coachees VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)",
            [(x.coachee_id, x.display_name, x.bank, x.sub_sector, x.location, x.function, x.role_type,
              x.nationalisation_track, x.coach_id, x.sponsor_role, x.engagement_start.isoformat(),
              x.engagement_end.isoformat(), x.source_line) for x in clean.coachees])
        c.executemany(
            "INSERT INTO coaches VALUES (?,?,?,?,?)",
            [(x.coach_id, x.coach_name, x.languages, x.max_active_coachees, x.source_line) for x in clean.coaches])
        c.executemany(
            "INSERT INTO goals VALUES (?,?,?,?,?,?,?,?,?,?,?)",
            [(x.goal_id, x.coachee_id, x.goal_statement, x.competency, x.level_m2, x.level_m1, x.level_0,
              x.level_p1, x.level_p2, x.baseline_rating, x.source_line) for x in clean.goals])
        c.executemany(
            "INSERT INTO sessions VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
            [(x.session_id, x.goal_id, x.coachee_id, x.session_date.isoformat(), x.gas_rating,
              int(x.rating_valid), x.commitments_made, x.commitments_kept, int(x.commitments_valid),
              x.sponsor_checkin, x.escalation, x.source_line) for x in clean.sessions])
        c.executemany(
            "INSERT INTO private_notes VALUES (?,?)", list(clean.private_notes.items()))
        c.executemany(
            "INSERT INTO issues (seq, issue_id, code, severity, file, line, row_key, field, message, handling,"
            " effect, coachee_id, summary, coach_only) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
            [(n, i.issue_id, i.code, i.severity, i.file, i.line, i.row_key, i.field, i.message,
              i.handling, i.effect, i.coachee_id, i.summary, int(i.coach_only))
             for n, i in enumerate(clean.issues)])
        c.commit()

    # ------------------------------------------------------------ people and goals
    @staticmethod
    def _coachee(r: sqlite3.Row) -> Coachee:
        return Coachee(
            r["coachee_id"], r["display_name"], r["bank"], r["sub_sector"], r["location"], r["function"],
            r["role_type"], r["nationalisation_track"], r["coach_id"], r["sponsor_role"],
            date.fromisoformat(r["engagement_start"]), date.fromisoformat(r["engagement_end"]), r["source_line"])

    def coachees(self) -> List[Coachee]:
        return [self._coachee(r) for r in self._all("SELECT * FROM coachees ORDER BY coachee_id")]

    def coachee(self, coachee_id: str) -> Optional[Coachee]:
        r = self._one("SELECT * FROM coachees WHERE coachee_id=?", (coachee_id,))
        return self._coachee(r) if r else None

    def coaches(self) -> List[Coach]:
        return [Coach(r["coach_id"], r["coach_name"], r["languages"], r["max_active_coachees"], r["source_line"])
                for r in self._all("SELECT * FROM coaches ORDER BY coach_id")]

    @staticmethod
    def _goal(r: sqlite3.Row) -> Goal:
        return Goal(r["goal_id"], r["coachee_id"], r["goal_statement"], r["competency"], r["level_m2"],
                    r["level_m1"], r["level_0"], r["level_p1"], r["level_p2"], r["baseline_rating"],
                    r["source_line"])

    def goals(self, coachee_id: Optional[str] = None) -> List[Goal]:
        if coachee_id is None:
            rows = self._all("SELECT * FROM goals ORDER BY goal_id")
        else:
            rows = self._all("SELECT * FROM goals WHERE coachee_id=? ORDER BY goal_id", (coachee_id,))
        return [self._goal(r) for r in rows]

    def goal(self, goal_id: str) -> Optional[Goal]:
        r = self._one("SELECT * FROM goals WHERE goal_id=?", (goal_id,))
        return self._goal(r) if r else None

    # ------------------------------------------------- narrow session reads (app paths)
    def rating_rows(self, goal_id: Optional[str] = None, coachee_id: Optional[str] = None) -> List[RatingRow]:
        """Rating columns only. This is all a sponsor request ever reads from `sessions`."""
        where, args = [], []
        if goal_id is not None:
            where.append("goal_id=?")
            args.append(goal_id)
        if coachee_id is not None:
            where.append("coachee_id=?")
            args.append(coachee_id)
        sql = ("SELECT session_id, goal_id, coachee_id, session_date, gas_rating, rating_valid FROM sessions"
               + (" WHERE " + " AND ".join(where) if where else "") + " ORDER BY session_date, session_id")
        return [RatingRow(r["session_id"], r["goal_id"], r["coachee_id"], date.fromisoformat(r["session_date"]),
                          r["gas_rating"], bool(r["rating_valid"])) for r in self._all(sql, args)]

    def commitment_rows(self, coachee_id: str) -> List[CommitmentRow]:
        rows = self._all(
            "SELECT session_date, commitments_made, commitments_kept, commitments_valid FROM sessions"
            " WHERE coachee_id=? ORDER BY session_date, session_id", (coachee_id,))
        return [CommitmentRow(date.fromisoformat(r["session_date"]), r["commitments_made"],
                              r["commitments_kept"], bool(r["commitments_valid"])) for r in rows]

    def session_dates(self, coachee_id: str) -> List[date]:
        rows = self._all("SELECT session_date FROM sessions WHERE coachee_id=? ORDER BY session_date", (coachee_id,))
        return [date.fromisoformat(r["session_date"]) for r in rows]

    def escalation_rows(self, coachee_id: str) -> List[EscalationRow]:
        rows = self._all(
            "SELECT session_id, session_date, escalation FROM sessions WHERE coachee_id=?"
            " ORDER BY session_date, session_id", (coachee_id,))
        return [EscalationRow(r["session_id"], date.fromisoformat(r["session_date"]), r["escalation"]) for r in rows]

    def sponsor_checkin_rows(self, coachee_id: str) -> List[SponsorCheckinRow]:
        """Date and check-in flag only (used by the pre-session brief)."""
        rows = self._all(
            "SELECT session_date, sponsor_checkin FROM sessions WHERE coachee_id=? ORDER BY session_date, session_id",
            (coachee_id,))
        return [SponsorCheckinRow(date.fromisoformat(r["session_date"]), r["sponsor_checkin"]) for r in rows]

    # ------------------------------------------------ full session read (tests, diagnostics)
    def sessions(self, goal_id: Optional[str] = None, coachee_id: Optional[str] = None) -> List[Session]:
        where, args = [], []
        if goal_id is not None:
            where.append("goal_id=?")
            args.append(goal_id)
        if coachee_id is not None:
            where.append("coachee_id=?")
            args.append(coachee_id)
        sql = "SELECT * FROM sessions" + (" WHERE " + " AND ".join(where) if where else "")
        sql += " ORDER BY session_date, session_id"
        return [Session(
            r["session_id"], r["goal_id"], r["coachee_id"], date.fromisoformat(r["session_date"]),
            r["gas_rating"], bool(r["rating_valid"]), r["commitments_made"], r["commitments_kept"],
            bool(r["commitments_valid"]), r["sponsor_checkin"], r["escalation"], r["source_line"])
            for r in self._all(sql, args)]

    # ------------------------------------------------------------------- the notes
    def private_note(self, session_id: str) -> Optional[str]:
        """Single-row note read (tests). The API does not call this."""
        r = self._one("SELECT note FROM private_notes WHERE session_id=?", (session_id,))
        return r["note"] if r else None

    def private_notes_for_coachee(self, coachee_id: str) -> List[NoteRow]:
        """The ONLY note read used by the API. Called only from the assigned coach's notes route."""
        rows = self._all(
            "SELECT s.session_id AS session_id, s.session_date AS session_date, s.escalation AS escalation,"
            " n.note AS note FROM sessions s JOIN private_notes n ON n.session_id = s.session_id"
            " WHERE s.coachee_id=? ORDER BY s.session_date, s.session_id", (coachee_id,))
        return [NoteRow(r["session_id"], date.fromisoformat(r["session_date"]), r["escalation"], r["note"])
                for r in rows]

    # ----------------------------------------------------------------------- issues
    def issues(self) -> List[Issue]:
        return [Issue(r["issue_id"], r["code"], r["severity"], r["file"], r["line"], r["row_key"], r["field"],
                      r["message"], r["handling"], r["effect"], r["coachee_id"], r["summary"] or "",
                      bool(r["coach_only"]))
                for r in self._all("SELECT * FROM issues ORDER BY seq")]

    # ------------------------------------------------------------- test diagnostics
    def table_columns(self, table: str) -> List[str]:
        """Column names of a known table (used by tests to prove sessions has no note column)."""
        if table not in TABLES:
            raise ValueError(f"unknown table {table!r}")
        return [r["name"] for r in self._all(f"PRAGMA table_info({table})")]

    def value_type(self, coachee_id: str) -> str:
        """SQLite storage type of nationalisation_track for one coachee ('text', 'null', ...)."""
        r = self._one("SELECT typeof(nationalisation_track) AS t FROM coachees WHERE coachee_id=?", (coachee_id,))
        return r["t"]

    def set_trace_callback(self, callback) -> None:
        """Tests use this to record every SQL statement the app executes."""
        with self._lock:
            self._conn.set_trace_callback(callback)
