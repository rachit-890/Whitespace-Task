"""Helpers for API tests: headers, JSON walking, SQL tracing, and the fixture canary app."""
import json
import re
from contextlib import contextmanager
from typing import Iterable, Iterator, List, Set

from fastapi.testclient import TestClient

import helpers
from app.config import get_config
from app.main import create_app

ALERT = "Refer under the wellbeing protocol"
NOTE_TEXT = "wellbeing concern raised"  # the planted text inside S0190's private note


def hdr(role, subject):
    headers = {}
    if role is not None:
        headers["X-Role"] = role
    if subject is not None:
        headers["X-Subject"] = subject
    return headers


def all_keys(obj) -> Set[str]:
    keys: Set[str] = set()
    if isinstance(obj, dict):
        for k, v in obj.items():
            keys.add(k)
            keys |= all_keys(v)
    elif isinstance(obj, list):
        for v in obj:
            keys |= all_keys(v)
    return keys


def schema_property_names(model) -> Set[str]:
    """Every field name declared anywhere in a pydantic model's schema (including nested models)."""
    names: Set[str] = set()

    def walk(node):
        if isinstance(node, dict):
            for k, v in node.items():
                if k == "properties" and isinstance(v, dict):
                    names.update(v.keys())
                walk(v)
        elif isinstance(node, list):
            for v in node:
                walk(v)

    walk(model.model_json_schema())
    return names


@contextmanager
def sql_trace(client: TestClient) -> Iterator[List[str]]:
    """Record every SQL statement the app executes while the block runs."""
    store = client.app.state.ctx.store
    statements: List[str] = []
    store.set_trace_callback(statements.append)
    try:
        yield statements
    finally:
        store.set_trace_callback(None)


def coachees_in(text: str) -> Set[str]:
    return set(re.findall(r"CE\d{2}", text))


def fixture_client(tmp_path, notes, escalate=("S1",)):
    """Two coaches, two coachees. `notes` maps session_id -> private note text."""
    S = helpers.session_row
    sessions = [
        S(session_id="S1", goal_id="G001", coachee_id="CE01", private_note=notes["S1"],
          escalation_flag="Y" if "S1" in escalate else "N", commitments_made="4", commitments_kept="1"),
        S(session_id="S2", goal_id="G002", coachee_id="CE02", private_note=notes["S2"], gas_rating="1",
          escalation_flag="Y" if "S2" in escalate else "N"),
    ]
    folder = helpers.write_fixture(
        tmp_path / "fx",
        coaches=[helpers.coach_row(coach_id="C01"), helpers.coach_row(coach_id="C02", coach_name="Coach B")],
        coachees=[helpers.coachee_row(coachee_id="CE01", coach_id="C01", bank="Bank A", sponsor_role="Line manager"),
                  helpers.coachee_row(coachee_id="CE02", coach_id="C02", bank="Bank B", sponsor_role="Head of function",
                                      display_name="Coachee 02")],
        goals=[helpers.goal_row(goal_id="G001", coachee_id="CE01"),
               helpers.goal_row(goal_id="G002", coachee_id="CE02")],
        sessions=sessions,
    )
    config = get_config({"DATA_DIR": str(folder)})
    return TestClient(create_app(config))  # exceptions propagate unless the app handles them
