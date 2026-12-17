"""T3: privacy requirements, proved against responses AND against the SQL the app runs."""
import ast
import re
from pathlib import Path

import pytest
from pydantic import ValidationError

from api_helpers import ALERT, NOTE_TEXT, all_keys, coachees_in, hdr, schema_property_names, sql_trace
from app import views

APP_DIR = Path(__file__).resolve().parent.parent / "app"

SPONSOR_FORBIDDEN_FIELDS = ("note", "commit", "escal", "flag", "alert", "kept", "made", "sponsor_checkin")
# NOTE: goal statements legitimately contain the lowercase word "escalation" (for example
# "team closes reconciliations without escalation"), so escalation is detected by its flag code
# (case-sensitive), by key names, by the alert text and by "wellbeing", not by a lowercase scan.
SPONSOR_FORBIDDEN_TEXT = ("private", "wellbeing", "commitment", "alert", "refer under")
PARTNER_FORBIDDEN_TEXT = ("alert", "wellbeing", "refer under", "private coach note")


def ok(matrix, role):
    return [r for r in matrix if r.role == role and r.status == 200]


# --------------------------------------------------------------------- sponsor
def test_sponsor_models_have_no_note_commitment_flag_or_escalation_field():
    for model in (views.SponsorPathwayView, views.SponsorOverview):
        names = {n.lower() for n in schema_property_names(model)}
        for forbidden in SPONSOR_FORBIDDEN_FIELDS:
            assert not [n for n in names if forbidden in n], (model.__name__, forbidden)


def test_sponsor_cannot_be_given_an_undeclared_field():
    with pytest.raises(ValidationError):
        views.SponsorPathwayView(coachee_id="CE01", display_name="x", as_of="2026-12-10", goals=[],
                                 gas=views.GasOut(total=0, n_goals=0, mean=None, mean_display=None, at_or_above_zero=None),
                                 private_note="secret")


def test_sponsor_responses_never_contain_note_commitments_or_escalation(matrix):
    sponsor_ok = ok(matrix, "sponsor")
    assert len(sponsor_ok) == 21 + 12  # 21 pathways (one pair each) + 12 overviews
    for r in sponsor_ok:
        keys = {k.lower() for k in all_keys(r.json)}
        for forbidden in SPONSOR_FORBIDDEN_FIELDS:
            assert not [k for k in keys if forbidden in k], (r.subject, r.path, forbidden)
        low = r.text.lower()
        for token in SPONSOR_FORBIDDEN_TEXT:
            assert token not in low, (r.subject, r.path, token)
        assert "ESCALATION" not in r.text, (r.subject, r.path)


def test_sponsor_never_gets_note_or_escalation_from_the_data_layer(client, clean):
    """Not selected, not merely filtered: record every SQL statement a sponsor causes."""
    pairs = sorted({f"{c.bank}|{c.sponsor_role}" for c in clean.coachees})
    with sql_trace(client) as statements:
        for subject in pairs:
            assert client.get("/api/sponsor/overview", headers=hdr("sponsor", subject)).status_code == 200
            for c in clean.coachees:
                if f"{c.bank}|{c.sponsor_role}" == subject:
                    assert client.get(f"/api/coachees/{c.coachee_id}/pathway",
                                      headers=hdr("sponsor", subject)).status_code == 200
    joined = "\n".join(statements).lower()
    assert any("from sessions" in s.lower() for s in statements), "sanity: sessions were read"
    for forbidden in ("private_note", "commitments_", "escalation", "sponsor_checkin"):
        assert forbidden not in joined, forbidden
    for s in statements:
        if "from sessions" in s.lower():
            assert "*" not in s, s  # no SELECT * on sessions anywhere in the app path
    # and the notes table is never touched by anything the sponsor did


def test_no_role_but_the_assigned_coach_ever_causes_a_note_read(client, clean):
    with sql_trace(client) as statements:
        for role, subject in [("coachee", "CE17"), ("sponsor", "Gamma Islamic Bank|Head of function"),
                              ("partner", "partner")]:
            for path in ("/api/coachees/CE17/pathway", "/api/coach/caseload", "/api/partner/overview",
                         "/api/sponsor/overview", "/api/data-checks", "/api/coachees/CE17/notes"):
                client.get(path, headers=hdr(role, subject))
        for coach in ("C01", "C02", "C03", "C04"):
            for path in ("/api/coachees/CE17/pathway", "/api/coach/caseload", "/api/data-checks"):
                client.get(path, headers=hdr("coach", coach))
    assert "private_notes" not in "\n".join(statements).lower()
    # positive control: the assigned coach's notes route does read them
    with sql_trace(client) as statements:
        assert client.get("/api/coachees/CE17/notes", headers=hdr("coach", "C04")).status_code == 200
    assert "private_notes" in "\n".join(statements).lower()


def test_note_text_is_read_from_exactly_one_function():
    """Only views.notes_view calls a note reader, and only api.notes calls notes_view."""
    readers = {"private_notes_for_coachee", "private_note"}
    callers, view_users = set(), set()
    for path in APP_DIR.rglob("*.py"):
        tree = ast.parse(path.read_text())
        for fn in [n for n in ast.walk(tree) if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))]:
            for node in ast.walk(fn):
                if isinstance(node, ast.Attribute) and node.attr in readers:
                    callers.add((path.name, fn.name))
                if isinstance(node, ast.Attribute) and node.attr == "notes_view":
                    view_users.add((path.name, fn.name))
    assert callers == {("views.py", "notes_view")}
    assert view_users == {("api.py", "notes")}


# --------------------------------------------------------------------- partner
def test_partner_responses_have_no_escalation_flag_alert_or_wellbeing_text(matrix):
    partner_ok = ok(matrix, "partner")
    assert len(partner_ok) > 20
    for r in partner_ok:
        low = r.text.lower()
        for token in PARTNER_FORBIDDEN_TEXT:
            assert token not in low, (r.path, token)
        keys = {k.lower() for k in all_keys(r.json)}
        assert "alert" not in keys and not [k for k in keys if "escal" in k]
        assert "ESCALATION" not in r.text


def test_partner_never_causes_escalation_to_be_read_or_evaluated(client, monkeypatch):
    from app.rules import flags as flags_module

    calls = []
    spec = flags_module.REGISTRY._specs["ESCALATION"]
    patched = type(spec)(spec.code, spec.level, spec.visible_to, spec.severity,
                         lambda ctx, cid: calls.append(cid) or spec.fn(ctx, cid))
    monkeypatch.setitem(flags_module.REGISTRY._specs, "ESCALATION", patched)
    with sql_trace(client) as statements:
        for path in ("/api/partner/overview", "/api/coach/caseload", "/api/coachees/CE17/pathway",
                     "/api/coachees/CE02/pathway"):
            assert client.get(path, headers=hdr("partner", "partner")).status_code == 200
    assert calls == []  # the rule never ran
    assert "escalation" not in "\n".join(statements).lower()  # and its column was never selected
    # positive control: it does run for the assigned coach
    assert client.get("/api/coachees/CE17/pathway", headers=hdr("coach", "C04")).status_code == 200
    assert calls == ["CE17"]


def test_partner_flags_are_the_oracle_flags_without_escalation(client):
    import golden

    body = client.get("/api/partner/overview", headers=hdr("partner", "partner")).json()
    got = {}
    for f in body["flags"]:
        got.setdefault(f["code"], set()).add(f["subject_id"])
    expected = {k: v for k, v in golden.FLAGS.items() if k != "ESCALATION"}
    assert got == expected
    assert body["flag_counts"] == {k: len(v) for k, v in expected.items()}


# --------------------------------------------------------------- alert and notes
def test_alert_text_appears_only_for_the_assigned_coach(matrix, clean):
    owner = {c.coachee_id: c.coach_id for c in clean.coachees}
    escalated = {"CE02": "C01", "CE17": "C04"}
    assert all(owner[k] == v for k, v in escalated.items())
    for r in matrix:
        if r.status != 200 or ALERT not in r.text:
            continue
        assert r.role == "coach", (r.role, r.subject, r.path)
        if r.target is not None:  # pathway or notes
            assert escalated.get(r.target) == r.subject, (r.subject, r.path)
        else:  # caseload
            assert r.subject in escalated.values(), (r.subject, r.path)
    # and it IS shown to the assigned coach on both screens
    hits = {(r.subject, r.target) for r in matrix if r.status == 200 and ALERT in r.text and r.target}
    assert hits == {("C01", "CE02"), ("C04", "CE17")}


def test_note_text_reaches_only_the_assigned_coachs_notes_route(matrix):
    for r in matrix:
        if r.status == 200 and ("private coach note" in r.text.lower() or NOTE_TEXT in r.text):
            assert (r.role, r.resource) == ("coach", "notes"), (r.role, r.subject, r.path)
    hit = [r for r in matrix if r.status == 200 and NOTE_TEXT in r.text]
    assert [(r.subject, r.target) for r in hit] == [("C04", "CE17")]


def test_caseload_alert_rows_for_each_coach(client):
    expected = {"C01": ["CE02"], "C02": [], "C03": [], "C04": ["CE17"]}
    for coach, ids in expected.items():
        rows = client.get("/api/coach/caseload", headers=hdr("coach", coach)).json()["coachees"]
        assert sorted(r["coachee_id"] for r in rows if r["alert"]) == ids
        for r in rows:
            if r["alert"]:
                assert r["alert"] == {"text": ALERT}


def test_partner_caseload_rows_have_no_alert_field_at_all(client):
    body = client.get("/api/coach/caseload", headers=hdr("partner", "partner")).json()
    for coach in body["coaches"]:
        for row in coach["coachees"]:
            assert "alert" not in row
            assert all(f["code"] != "ESCALATION" for f in row["flags"])


def test_coachee_responses_have_no_flags_alert_or_escalation(matrix):
    for r in ok(matrix, "coachee"):
        keys = {k.lower() for k in all_keys(r.json)}
        assert not [k for k in keys if "flag" in k or "alert" in k or "escal" in k or "note" in k]
        assert "wellbeing" not in r.text.lower()


def test_cache_control_is_no_store(client):
    r = client.get("/api/coachees/CE01/pathway", headers=hdr("coachee", "CE01"))
    assert r.headers["cache-control"] == "no-store"
    assert client.get("/api/meta").headers["cache-control"] == "no-store"
