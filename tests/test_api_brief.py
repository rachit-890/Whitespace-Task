"""T5 (brief only): the pre-session brief. Coach-only for the assigned coach, computed from the data,
never contains private note text, and does not depend on any AI setting."""
import json
import logging
import re

import pytest

import golden
import helpers
import matrix as matrix_module
from api_helpers import ALERT, NOTE_TEXT, all_keys, fixture_client, hdr, schema_property_names, sql_trace
from app import access, api as api_module, brief as brief_module
from app.config import get_config
from app.main import create_app
from fastapi.testclient import TestClient

BRIEF = "/api/coachees/{}/brief"
ESCALATED = {"CE02": "C01", "CE17": "C04"}


def coach_of(clean):
    return {c.coachee_id: c.coach_id for c in clean.coachees}


def get(client, coachee, role, subject):
    return client.get(BRIEF.format(coachee), headers=hdr(role, subject))


def item(body, topic):
    return next(i for i in body["items"] if i["topic"] == topic)


# ------------------------------------------------------------------ permission
def test_brief_permission_matrix(client, clean):
    """Every principal x every coachee (plus one that does not exist): 200 only for the assigned coach."""
    ids = [c.coachee_id for c in clean.coachees] + ["CE99"]
    wrong, twohundreds = [], 0
    for role, subject in matrix_module.principals(clean):
        sc = matrix_module.scope(clean, role, subject)
        for target in ids:
            expected = 200 if (role == "coach" and sc is not None and target in sc) else 403
            r = get(client, target, role, subject)
            twohundreds += r.status_code == 200
            if r.status_code != expected:
                wrong.append((role, subject, target, r.status_code, expected))
            if r.status_code == 403:
                assert r.json() == {"detail": "forbidden"}
    assert wrong == []
    assert twohundreds == 20  # 21 coachees, minus CE21 whose coach is not in the coaches file


def test_nobody_can_open_the_brief_for_CE21_and_every_other_coachee_has_exactly_one_reader(client, clean):
    owners = coach_of(clean)
    for c in clean.coaches:
        assert get(client, "CE21", "coach", c.coach_id).status_code == 403
    assert get(client, "CE21", "partner", "partner").status_code == 403
    assert get(client, "CE21", "sponsor", "Bank Alpha|Head of function").status_code == 403
    assert get(client, "CE21", "coach", "C05").status_code == 403
    readable = [cid for cid in owners if cid != "CE21"]
    assert len(readable) == 20
    for cid in readable:
        readers = [c.coach_id for c in clean.coaches if get(client, cid, "coach", c.coach_id).status_code == 200]
        assert readers == [owners[cid]], cid


def test_brief_without_or_with_bad_identity_is_401_or_403(client):
    assert client.get(BRIEF.format("CE17")).status_code == 401
    assert client.get(BRIEF.format("CE17"), headers=hdr("admin", "C04")).status_code == 401
    assert client.get(BRIEF.format("CE17"), headers=hdr("coach", "")).status_code == 401
    assert get(client, "CE17", "coach", "nobody").status_code == 403


def test_sponsor_partner_and_coachee_never_get_a_brief(client, clean):
    for c in clean.coachees:
        assert get(client, c.coachee_id, "coachee", c.coachee_id).status_code == 403
        assert get(client, c.coachee_id, "partner", "partner").status_code == 403
        assert get(client, c.coachee_id, "sponsor", f"{c.bank}|{c.sponsor_role}").status_code == 403


def test_every_api_route_in_both_routers_is_guarded_and_has_a_rule():
    from fastapi.routing import APIRoute

    seen = {}
    for router in (api_module.router, brief_module.router):
        for route in router.routes:
            if isinstance(route, APIRoute) and route.path.startswith("/api"):
                res = {getattr(d.call, "__resource__", None) for d in route.dependant.dependencies}
                res |= {getattr(d.dependency, "__resource__", None) for d in route.dependencies}
                res.discard(None)
                assert len(res) == 1, route.path
                seen[route.path] = res.pop()
    assert "/api/coachees/{coachee_id}/brief" in seen and len(seen) == 9
    guarded = {r for r in seen.values() if r not in access.PUBLIC_RESOURCES}
    assert guarded == {res for _, res in access.all_permissions()}
    assert access.all_permissions()[("coach", "brief")] == "caseload"
    assert {r for r, res in access.all_permissions() if res == "brief"} == {"coach"}


# --------------------------------------------------------------------- content
def test_brief_gas_matches_golden_for_every_readable_coachee(client, clean):
    owners = coach_of(clean)
    for cid, coach in owners.items():
        if cid == "CE21":
            continue
        body = get(client, cid, "coach", coach).json()
        gas = item(body, "GAS score")
        assert f"{gas['facts']['mean']:.2f}" == f"{golden.COACHEE_GAS_2DP[cid]:.2f}", cid
        assert gas["rule"] == "rules.rating.coachee_gas" and gas["source"] == "From the latest rating of each goal"
        assert body["built_from"] == "Computed from the data with fixed rules. No AI is used."


def test_every_brief_number_matches_the_pathway_and_caseload_the_coach_already_sees(client, clean):
    owners = coach_of(clean)
    for cid, coach in owners.items():
        if cid == "CE21":
            continue
        b = get(client, cid, "coach", coach).json()
        p = client.get(f"/api/coachees/{cid}/pathway", headers=hdr("coach", coach)).json()
        assert item(b, "GAS score")["facts"]["total"] == p["gas"]["total"]
        assert item(b, "GAS score")["facts"]["n_goals"] == p["gas"]["n_goals"]
        c = item(b, "Commitments")["facts"]
        assert (c["kept"], c["made"]) == (p["commitments"]["kept"], p["commitments"]["made"])
        for g in p["goals"]:
            f = item(b, f"Goal {g['goal_id']}")["facts"]
            assert (f["latest"], f["baseline"], f["trend"]) == (g["latest"], g["baseline"], g["trend"]["delta"])
        rows = {r["coachee_id"]: r for r in client.get("/api/coach/caseload", headers=hdr("coach", coach)).json()["coachees"]}
        assert item(b, "Last session")["facts"]["last_session"] == rows[cid]["last_session"]
        brief_flags = {i["rule"] for i in b["items"] if i["rule"].startswith("flag ") and i["rule"] != "flag ESCALATION"}
        assert brief_flags == {f"flag {f['code']}" for f in rows[cid]["flags"] if f["code"] != "ESCALATION"}


def test_brief_spot_values(client, clean):
    owners = coach_of(clean)
    ce09 = get(client, "CE09", "coach", owners["CE09"]).json()
    assert "Kept 42 of 50 commitments (84%)." in item(ce09, "Commitments")["text"]
    assert "1 session with inconsistent counts left out" in item(ce09, "Commitments")["text"]
    ce14 = get(client, "CE14", "coach", owners["CE14"]).json()
    assert "Kept 5 of 35 commitments (14%), below 50%" in item(ce14, "Under 50% of commitments kept")["text"]
    ce05 = get(client, "CE05", "coach", owners["CE05"]).json()
    assert "40 days" in item(ce05, "No session in 28 days")["text"]
    ce08 = get(client, "CE08", "coach", owners["CE08"]).json()
    assert "G017, G018" in item(ce08, "No rating change in the last 3 sessions")["text"]
    ce03 = get(client, "CE03", "coach", owners["CE03"]).json()
    assert "baseline not recorded" in item(ce03, "Goal G005")["text"] and "trend +1 (up)" in item(ce03, "Goal G005")["text"]
    ce11 = get(client, "CE11", "coach", owners["CE11"]).json()
    assert "0.50 is the mean of the latest ratings across 2 goals" in item(ce11, "GAS score")["text"]
    assert get(client, "CE01", "coach", owners["CE01"]).json()["summary"].endswith("no flags.")
    ce17 = get(client, "CE17", "coach", owners["CE17"]).json()["summary"]
    assert ce17.startswith(f"{ALERT}. Coachee 17:") and "no other flags" in ce17 and "no flags." not in ce17


def test_the_wellbeing_line_appears_only_for_the_two_escalated_coachees_and_only_to_their_coach(client, clean):
    owners = coach_of(clean)
    for cid, coach in owners.items():
        if cid == "CE21":
            continue
        body = get(client, cid, "coach", coach).json()
        has = any(i["topic"] == "Wellbeing" for i in body["items"])
        assert has == (cid in ESCALATED), cid
        assert (ALERT in body["summary"]) == (cid in ESCALATED)
    assert ESCALATED == {k: owners[k] for k in ESCALATED}


# -------------------------------------------------------------- no private note
def test_brief_never_contains_private_note_text_for_any_coachee(client, clean):
    owners = coach_of(clean)
    for cid, coach in owners.items():
        if cid == "CE21":
            continue
        text = get(client, cid, "coach", coach).text.lower()
        assert "private coach note" not in text and "placeholder" not in text
        assert NOTE_TEXT not in text and "wellbeing concern" not in text


def test_brief_model_has_no_note_field():
    names = {n.lower() for n in schema_property_names(brief_module.BriefView)}
    assert not [n for n in names if "note" in n or "private" in n], names


def test_brief_never_causes_a_note_read_or_a_select_star(client, clean):
    owners = coach_of(clean)
    with sql_trace(client) as statements:
        for cid, coach in owners.items():
            if cid != "CE21":
                assert get(client, cid, "coach", coach).status_code == 200
    joined = "\n".join(statements).lower()
    assert "from sessions" in joined  # sanity: it did read sessions
    assert "private_note" not in joined
    for s in statements:
        if "from sessions" in s.lower():
            assert "*" not in s, s


def test_the_brief_code_is_not_a_note_reader_and_makes_no_network_calls():
    source = (api_module.__file__).replace("api.py", "brief.py")
    text = open(source).read()
    assert "private_note" not in text.replace("private note text", "").replace("private note", "")
    for word in ("httpx", "requests", "urllib", "socket", "openai", "anthropic"):
        assert word not in text, word


# ------------------------------------------------------------ AI is not involved
def test_the_brief_is_identical_with_the_ai_switch_on_and_off(config):
    base = {"DATA_DIR": str(config.data_dir)}
    off = TestClient(create_app(get_config({**base, "AI_ENABLED": "false"})))
    on = TestClient(create_app(get_config({**base, "AI_ENABLED": "true", "AI_API_KEY": "x"})))
    for cid, coach in (("CE17", "C04"), ("CE09", None)):
        if coach is None:
            coach = next(c.coach_id for c in helpers_clean(config) if c.coachee_id == cid)
        a = off.get(BRIEF.format(cid), headers=hdr("coach", coach)).json()
        b = on.get(BRIEF.format(cid), headers=hdr("coach", coach)).json()
        assert a == b and a["items"]


def helpers_clean(config):
    from app.loader import load_raw
    from app.validation import validate
    return validate(load_raw(config.data_dir), config.as_of).coachees


def test_meta_says_ai_drafting_is_not_built(client):
    m = client.get("/api/meta").json()
    assert m["ai_drafting_built"] is False and m["ai_enabled"] is False


# ------------------------------------------------------------------- canary
CANARY_A = "ZZ-CANARY-A-7f3c91d2"
CANARY_B = "ZZ-CANARY-B-52ab08e7"
NOTES = {"S1": f"Private coach note (placeholder) {CANARY_A}", "S2": f"Private coach note (placeholder) {CANARY_B}"}
PRINCIPALS = [("coachee", "CE01"), ("coachee", "CE02"), ("coach", "C01"), ("coach", "C02"),
              ("sponsor", "Bank A|Line manager"), ("sponsor", "Bank B|Head of function"), ("partner", "partner"),
              ("coachee", "CE99"), ("coach", "C99"), ("admin", "C01"), (None, None)]


@pytest.fixture
def canary_client(tmp_path):
    return fixture_client(tmp_path, NOTES)


def test_canary_never_appears_in_any_brief_response_header_or_error(canary_client):
    owner_ok = []
    for role, subject in PRINCIPALS:
        for cid in ("CE01", "CE02", "CE99"):
            r = canary_client.get(BRIEF.format(cid), headers=hdr(role, subject))
            blob = r.text + str(dict(r.headers))
            assert "ZZ-CANARY" not in blob, (role, subject, cid)
            if r.status_code == 200:
                owner_ok.append((role, subject, cid))
    assert sorted(owner_ok) == [("coach", "C01", "CE01"), ("coach", "C02", "CE02")]


def test_brief_for_an_escalated_coachee_says_so_but_carries_no_note(canary_client):
    body = canary_client.get(BRIEF.format("CE01"), headers=hdr("coach", "C01")).json()
    assert any(i["topic"] == "Wellbeing" and i["text"] == f"{ALERT}." for i in body["items"])
    assert all(not i["source"].startswith(("rules.", "store.")) for i in body["items"])  # shown to people: plain words
    assert "ZZ-CANARY" not in json.dumps(body) and "placeholder" not in json.dumps(body).lower()
    # the note-related data check (A13) is deliberately not in the brief: it would point at the note
    assert not any(i["topic"] == "Data check A13" for i in body["items"])


def test_canary_not_in_logs_or_output_while_briefs_are_built(canary_client, caplog, capfd):
    caplog.set_level(logging.DEBUG)
    for role, subject in PRINCIPALS:
        for cid in ("CE01", "CE02"):
            canary_client.get(BRIEF.format(cid), headers=hdr(role, subject))
    out, err = capfd.readouterr()
    assert "ZZ-CANARY" not in caplog.text and "ZZ-CANARY" not in out and "ZZ-CANARY" not in err


def test_an_error_inside_the_brief_is_generic_and_leaks_nothing(canary_client, monkeypatch, caplog, capfd):
    from app.store import Store

    def boom(self, coachee_id):
        raise RuntimeError(f"database failure near note: {CANARY_A}")

    monkeypatch.setattr(Store, "sponsor_checkin_rows", boom)
    caplog.set_level(logging.DEBUG)
    r = canary_client.get(BRIEF.format("CE01"), headers=hdr("coach", "C01"))
    assert r.status_code == 500 and r.json() == {"detail": "server error"}
    out, err = capfd.readouterr()
    assert CANARY_A not in r.text and CANARY_A not in caplog.text and CANARY_A not in out + err
