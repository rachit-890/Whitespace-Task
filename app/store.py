"""In-memory SQLite store. This is the only module that contains SQL.

The `sessions` table has NO private_note column. Note text lives in `private_notes`
and is read by exactly one method, `private_note()`.
"""
from __future__ import annotations

import sqlite3
from datetime import date
from typing import Dict, List, Optional

from app.models import (
    CleanData, Coach, Coachee, FileStats, Goal, Issue, Session,
)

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
    row_key TEXT, field TEXT, message TEXT, handling TEXT, effect TEXT, coachee_id TEXT
);
"""


TABLES = {"coachees", "coaches", "goals", "sessions", "private_notes", "issues"}


class Store:
    def __init__(self, clean: CleanData) -> None:
        self._conn = sqlite3.connect(":memory:")
        self._conn.row_factory = sqlite3.Row
        self._conn.executescript(SCHEMA)
        self.stats: Dict[str, FileStats] = clean.stats
        self._load(clean)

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
            "INSERT INTO issues (seq, issue_id, code, severity, file, line, row_key, field, message, handling, effect, coachee_id)"
            " VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
            [(n, i.issue_id, i.code, i.severity, i.file, i.line, i.row_key, i.field, i.message,
              i.handling, i.effect, i.coachee_id) for n, i in enumerate(clean.issues)])
        c.commit()

    # ------------------------------------------------------------------ reads
    @staticmethod
    def _coachee(r: sqlite3.Row) -> Coachee:
        return Coachee(
            r["coachee_id"], r["display_name"], r["bank"], r["sub_sector"], r["location"], r["function"],
            r["role_type"], r["nationalisation_track"], r["coach_id"], r["sponsor_role"],
            date.fromisoformat(r["engagement_start"]), date.fromisoformat(r["engagement_end"]), r["source_line"])

    def coachees(self) -> List[Coachee]:
        return [self._coachee(r) for r in self._conn.execute("SELECT * FROM coachees ORDER BY coachee_id")]

    def coachee(self, coachee_id: str) -> Optional[Coachee]:
        r = self._conn.execute("SELECT * FROM coachees WHERE coachee_id=?", (coachee_id,)).fetchone()
        return self._coachee(r) if r else None

    def coaches(self) -> List[Coach]:
        return [Coach(r["coach_id"], r["coach_name"], r["languages"], r["max_active_coachees"], r["source_line"])
                for r in self._conn.execute("SELECT * FROM coaches ORDER BY coach_id")]

    def goals(self, coachee_id: Optional[str] = None) -> List[Goal]:
        sql, args = "SELECT * FROM goals", ()
        if coachee_id is not None:
            sql, args = sql + " WHERE coachee_id=?", (coachee_id,)
        return [Goal(r["goal_id"], r["coachee_id"], r["goal_statement"], r["competency"], r["level_m2"],
                     r["level_m1"], r["level_0"], r["level_p1"], r["level_p2"], r["baseline_rating"],
                     r["source_line"])
                for r in self._conn.execute(sql + " ORDER BY goal_id", args)]

    def goal(self, goal_id: str) -> Optional[Goal]:
        r = self._conn.execute("SELECT * FROM goals WHERE goal_id=?", (goal_id,)).fetchone()
        if not r:
            return None
        return Goal(r["goal_id"], r["coachee_id"], r["goal_statement"], r["competency"], r["level_m2"],
                    r["level_m1"], r["level_0"], r["level_p1"], r["level_p2"], r["baseline_rating"],
                    r["source_line"])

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
            for r in self._conn.execute(sql, args)]

    def private_note(self, session_id: str) -> Optional[str]:
        """The only read of note text. Callers must be the assigned coach's route (Phase 3 API)."""
        r = self._conn.execute("SELECT note FROM private_notes WHERE session_id=?", (session_id,)).fetchone()
        return r["note"] if r else None

    def issues(self) -> List[Issue]:
        return [Issue(r["issue_id"], r["code"], r["severity"], r["file"], r["line"], r["row_key"], r["field"],
                      r["message"], r["handling"], r["effect"], r["coachee_id"])
                for r in self._conn.execute("SELECT * FROM issues ORDER BY seq")]

    def table_columns(self, table: str) -> List[str]:
        """Column names of a known table (used by tests to prove sessions has no note column)."""
        if table not in TABLES:
            raise ValueError(f"unknown table {table!r}")
        return [r["name"] for r in self._conn.execute(f"PRAGMA table_info({table})")]

    def value_type(self, coachee_id: str) -> str:
        """SQLite storage type of nationalisation_track for one coachee ('text', 'null', ...)."""
        r = self._conn.execute(
            "SELECT typeof(nationalisation_track) AS t FROM coachees WHERE coachee_id=?", (coachee_id,)).fetchone()
        return r["t"]
