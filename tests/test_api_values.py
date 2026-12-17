"""T3: the numbers served by the API equal the golden values (and so the oracle)."""
import golden
from api_helpers import hdr


def get(client, path, role, subject):
    r = client.get(path, headers=hdr(role, subject))
    assert r.status_code == 200, (path, role, subject, r.status_code)
    return r.json()


def test_meta(client):
    m = client.get("/api/meta").json()
    assert m["as_of"] == "2026-12-10" and m["ai_enabled"] is False and m["version"]
    assert "sum of the latest rating" in m["gas_formula"] and "latest valid rating minus the previous" in m["trend_rule"]
    assert m["roles"] == ["coachee", "coach", "sponsor", "partner"]


def test_subjects(client, clean):
    s = client.get("/api/subjects").json()["subjects"]
    assert len(s["coachee"]) == 21 and [c["id"] for c in s["coach"]] == ["C01", "C02", "C03", "C04"]
    assert len(s["sponsor"]) == 12 and s["partner"] == [{"id": "partner", "name": "White Spaces partner"}]
    assert set(client.get("/api/subjects", params={"role": "coach"}).json()["subjects"]) == {"coach"}
    assert client.get("/api/subjects", params={"role": "boss"}).status_code == 400
    assert "score" not in str(s).lower() and "note" not in str(s).lower()


def test_pathway_values_match_golden_for_every_coachee(client, clean):
    for c in clean.coachees:
        body = get(client, f"/api/coachees/{c.coachee_id}/pathway", "partner", "partner")
        assert body["gas"]["mean_display"] == f"{golden.COACHEE_GAS_2DP[c.coachee_id]:.2f}", c.coachee_id


def test_pathway_goal_values(client):
    ce03 = get(client, "/api/coachees/CE03/pathway", "partner", "partner")
    assert (ce03["gas"]["total"], ce03["gas"]["n_goals"], ce03["gas"]["mean_display"]) == (5, 3, "1.67")
    g005 = next(g for g in ce03["goals"] if g["goal_id"] == "G005")
    assert (g005["latest"], g005["baseline"], g005["baseline_missing"]) == (2, None, True)
    assert g005["trend"]["label"] == "+1" and g005["trend"]["direction"] == "up"
    assert [p["rating"] for p in g005["trend"]["history"]] == golden.GOAL_HISTORY["G005"]
    assert [lv["rating"] for lv in g005["levels"]] == [-2, -1, 0, 1, 2] and all(lv["text"] for lv in g005["levels"])
    ce06 = get(client, "/api/coachees/CE06/pathway", "partner", "partner")
    g012 = next(g for g in ce06["goals"] if g["goal_id"] == "G012")
    assert (g012["latest"], g012["baseline"], g012["trend"]["label"]) == (0, -2, "0")
    ce11 = get(client, "/api/coachees/CE11/pathway", "partner", "partner")
    g025 = next(g for g in ce11["goals"] if g["goal_id"] == "G025")
    assert (g025["latest"], g025["trend"]["label"]) == (1, "0")
    assert ce11["gas"]["mean_display"] == "0.50"


def test_commitments_exclude_the_inconsistent_row(client, clean):
    coach_of = {c.coachee_id: c.coach_id for c in clean.coachees}
    ce09 = get(client, "/api/coachees/CE09/pathway", "coach", coach_of["CE09"])
    assert (ce09["commitments"]["kept"], ce09["commitments"]["made"], ce09["commitments"]["ratio"]) == (42, 50, 0.84)
    ce14 = get(client, "/api/coachees/CE14/pathway", "coachee", "CE14")
    assert (ce14["commitments"]["kept"], ce14["commitments"]["made"]) == (5, 35)
    low = get(client, "/api/coachees/CE14/pathway", "partner", "partner")
    assert [f["code"] for f in low["flags"]] == ["LOW_COMMITMENTS"]


def test_partner_overview_matches_golden(client):
    o = get(client, "/api/partner/overview", "partner", "partner")
    assert (o["share_at_or_above_zero"]["numerator"], o["share_at_or_above_zero"]["denominator"]) == golden.SHARE_AT_OR_ABOVE_ZERO
    assert o["share_at_or_above_zero"]["pct"] == 100.0
    assert o["mean_of_coachee_gas"] == golden.MEAN_OF_COACHEE_GAS_4DP and o["coachees_with_gas"] == 21
    assert {c["coach_id"]: c["active_coachees"] for c in o["coaches"]} == {k: v for k, v in golden.CASELOADS.items() if k != "C05"}
    assert [c["coach_id"] for c in o["coaches"] if c["over_caseload"]] == ["C04"]
    assert o["coachees_with_unknown_coach"] == [{"coachee_id": "CE21", "coach_id": "C05"}]
    assert "sum of the latest rating" in o["gas_formula"]


def test_sponsor_overview_matches_golden(client, clean):
    o = get(client, "/api/sponsor/overview", "sponsor", "Bank Alpha|Head of function")
    ids = [r["coachee_id"] for r in o["coachees"]]
    assert "CE21" in ids and ids == sorted(c.coachee_id for c in clean.coachees if (c.bank, c.sponsor_role) == ("Bank Alpha", "Head of function"))
    for r in o["coachees"]:
        assert r["gas"]["mean_display"] == f"{golden.COACHEE_GAS_2DP[r['coachee_id']]:.2f}"
    assert o["share_at_or_above_zero"]["denominator"] == len(ids) and o["share_at_or_above_zero"]["pct"] == 100.0
    assert (o["scope_bank"], o["scope_sponsor_role"]) == ("Bank Alpha", "Head of function")


def test_coach_caseload_c04(client):
    o = get(client, "/api/coach/caseload", "coach", "C04")
    assert o["coach"]["over_caseload"] is True and (o["coach"]["active_coachees"], o["coach"]["max_active_coachees"]) == (6, 4)
    assert [f["code"] for f in o["coach"]["flags"]] == ["OVER_CASELOAD"]
    assert len(o["coachees"]) == 6 and all(r["active"] for r in o["coachees"])


def test_caseload_flags_match_golden_per_coach(client, clean):
    found = {}
    for coach in clean.coaches:
        for row in get(client, "/api/coach/caseload", "coach", coach.coach_id)["coachees"]:
            for f in row["flags"]:
                found.setdefault(f["code"], set()).add(row["coachee_id"])
    assert found == {k: v for k, v in golden.FLAGS.items() if k not in ("OVER_CASELOAD",)}
    ce05 = next(r for r in get(client, "/api/coach/caseload", "coach",
                               next(c.coach_id for c in clean.coachees if c.coachee_id == "CE05"))["coachees"]
                if r["coachee_id"] == "CE05")
    assert (ce05["last_session"], ce05["days_since_last_session"]) == ("2026-10-31", 40)


def test_notes_for_the_assigned_coach(client):
    n = get(client, "/api/coachees/CE17/notes", "coach", "C04")
    assert n["alert"] == {"text": "Refer under the wellbeing protocol"}
    assert len(n["notes"]) == 10
    s0190 = next(x for x in n["notes"] if x["session_id"] == "S0190")
    assert "wellbeing concern raised" in s0190["note"] and s0190["escalation"] == "Y"
    plain = get(client, "/api/coachees/CE01/notes", "coach", next(
        c for c in ("C01", "C02", "C03", "C04") if client.get("/api/coachees/CE01/notes", headers=hdr("coach", c)).status_code == 200))
    assert plain["alert"] is None
