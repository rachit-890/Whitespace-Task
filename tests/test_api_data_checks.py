"""T1.4 / R4: /api/data-checks lists every issue with its effect, with per-role visibility (R4.3)."""
import re

import golden
from api_helpers import hdr

PARTNER_IDS = [i for i in golden.ISSUE_IDS if i not in ("A12", "A13")]  # escalation-related are coach-only


def fetch(client, role, subject):
    return client.get("/api/data-checks", headers=hdr(role, subject))


def expected_for_coach(clean, coach_id):
    own = {c.coachee_id for c in clean.coachees if c.coach_id == coach_id}
    return [i.issue_id for i in clean.issues if i.coachee_id is None or i.coachee_id in own]


def test_coachee_and_sponsor_have_no_access(client, clean):
    for c in clean.coachees[:3]:
        assert fetch(client, "coachee", c.coachee_id).status_code == 403
    assert fetch(client, "sponsor", "Bank Alpha|Head of function").status_code == 403
    assert client.get("/api/data-checks").status_code == 401


def test_partner_sees_every_issue_except_escalation_related(client):
    body = fetch(client, "partner", "partner").json()
    assert [i["issue_id"] for i in body["issues"]] == PARTNER_IDS
    assert body["audience"] == "partner"


def test_each_issue_has_handling_and_a_plain_language_effect_on_results(client):
    for i in fetch(client, "partner", "partner").json()["issues"]:
        assert i["handling"] in {"DEDUPED", "QUARANTINED", "EXCLUDED_ROW", "EXCLUDED_FIELD", "CORRECTED", "FLAGGED"}
        assert len(i["effect"]) > 20 and i["message"] and i["file"] and i["code"]
        assert i["severity"] in {"error", "warning", "info"}


def test_the_effect_text_matches_the_handling_for_key_rows(client):
    by_id = {i["issue_id"]: i for i in fetch(client, "partner", "partner").json()["issues"]}
    assert by_id["A2"]["handling"] == "FLAGGED" and "stays in GAS" in by_id["A2"]["effect"]
    assert by_id["A4"]["handling"] == "QUARANTINED" and "excluded from GAS" in by_id["A4"]["effect"]
    assert by_id["A8"]["handling"] == "EXCLUDED_FIELD" and "commitments ratio" in by_id["A8"]["effect"]
    assert by_id["A10"]["handling"] == "EXCLUDED_ROW" and by_id["A10"]["row_key"] == "S0125"
    assert by_id["A11"]["handling"] == "EXCLUDED_ROW" and by_id["A11"]["row_key"] == "S0161"
    assert by_id["A9"]["handling"] == "CORRECTED" and by_id["A9"]["line"] == 213
    assert by_id["A1"]["line"] == 23 and "line 8" in by_id["A1"]["message"]


def test_partner_sees_the_CE21_record_and_no_coach_does(client, clean):
    partner = {i["issue_id"] for i in fetch(client, "partner", "partner").json()["issues"]}
    assert "A2" in partner
    for coach in clean.coaches:
        ids = {i["issue_id"] for i in fetch(client, "coach", coach.coach_id).json()["issues"]}
        assert "A2" not in ids, coach.coach_id


def test_each_coach_sees_own_coachees_issues_plus_file_level_issues(client, clean):
    for coach in clean.coaches:
        body = fetch(client, "coach", coach.coach_id).json()
        assert [i["issue_id"] for i in body["issues"]] == expected_for_coach(clean, coach.coach_id), coach.coach_id
        # file-level records are visible to every coach
        assert {"A4", "A14", "A15"} <= {i["issue_id"] for i in body["issues"]}


def test_a_coach_sees_escalation_related_issues_for_own_coachees_only(client):
    c01 = {i["issue_id"] for i in fetch(client, "coach", "C01").json()["issues"]}
    c04 = {i["issue_id"] for i in fetch(client, "coach", "C04").json()["issues"]}
    assert "A12" in c01 and "A13" not in c01  # CE02 (S0014 'yes') belongs to C01
    assert "A13" in c04 and "A12" not in c04  # CE17 (S0190) belongs to C04
    for coach in ("C02", "C03"):
        ids = {i["issue_id"] for i in fetch(client, "coach", coach).json()["issues"]}
        assert not ids & {"A12", "A13"}


def test_the_partner_gets_no_trace_of_escalation_in_data_checks(client):
    r = fetch(client, "partner", "partner")
    low = r.text.lower()
    assert "escalation_flag" not in low and "escalation_note" not in low
    assert "wellbeing" not in low and "S0014" not in r.text and "S0190" not in r.text


def test_aggregated_records_do_not_list_other_coaches_ids_to_a_coach(client):
    partner = {i["issue_id"]: i for i in fetch(client, "partner", "partner").json()["issues"]}
    assert len(set(re.findall(r"CE\d{2}", partner["A15"]["message"]))) == 11
    assert len(set(re.findall(r"G\d{3}", partner["A14"]["message"]))) == 12
    for coach in ("C01", "C02", "C03", "C04"):
        issues = {i["issue_id"]: i for i in fetch(client, "coach", coach).json()["issues"]}
        assert not re.findall(r"CE\d{2}", issues["A15"]["message"])
        assert not re.findall(r"G\d{3}", issues["A14"]["message"])
        assert "11 coachees" in issues["A15"]["message"] and "12 goals" in issues["A14"]["message"]


def test_counts_and_file_rows(client):
    body = fetch(client, "partner", "partner").json()
    assert sum(body["counts_by_handling"].values()) == len(body["issues"]) == 12
    files = {f["file"]: f for f in body["files"]}
    for name, raw in golden.RAW_COUNTS.items():
        f = files[f"{name}.csv"]
        assert (f["raw_rows"], f["kept_rows"]) == (raw, golden.KEPT_COUNTS[name])
        assert f["raw_rows"] == f["kept_rows"] + f["deduped"] + f["quarantined"] + f["excluded_rows"]


def test_every_issue_in_the_data_layer_is_visible_to_someone(client, clean):
    """Nothing is hidden from everyone: each issue is seen by the partner or by at least one coach."""
    seen = {i["issue_id"] for i in fetch(client, "partner", "partner").json()["issues"]}
    for coach in clean.coaches:
        seen |= {i["issue_id"] for i in fetch(client, "coach", coach.coach_id).json()["issues"]}
    assert sorted(seen, key=lambda x: int(x[1:])) == golden.ISSUE_IDS
