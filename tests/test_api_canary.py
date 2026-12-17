"""T3: a sentinel placed in a private note must never leave the assigned coach's notes route.

Two coaches, two coachees, a distinct canary in each note. Every role and subject calls every
endpoint (plus error cases); we search response bodies, headers, log records and captured output.
"""
import logging

import pytest

import helpers
from api_helpers import fixture_client, hdr

CANARY_A = "ZZ-CANARY-A-7f3c91d2"  # note of CE01, assigned coach C01
CANARY_B = "ZZ-CANARY-B-52ab08e7"  # note of CE02, assigned coach C02
NOTES = {"S1": f"Private coach note (placeholder) {CANARY_A}", "S2": f"Private coach note (placeholder) {CANARY_B}"}

PRINCIPALS = [
    ("coachee", "CE01"), ("coachee", "CE02"), ("coach", "C01"), ("coach", "C02"),
    ("sponsor", "Bank A|Line manager"), ("sponsor", "Bank B|Head of function"), ("partner", "partner"),
    # invalid identities
    ("coachee", "CE99"), ("coach", "C99"), ("sponsor", "x|y"), ("partner", "nope"), ("admin", "C01"), (None, None),
]
PATHS = [
    "/api/meta", "/api/subjects", "/api/subjects?role=coach", "/api/coachees/CE01/pathway", "/api/coachees/CE02/pathway",
    "/api/coachees/CE01/notes", "/api/coachees/CE02/notes", "/api/coachees/CE99/notes", "/api/coach/caseload",
    "/api/coach/caseload?coach_id=C01", "/api/coach/caseload?coach_id=C02", "/api/sponsor/overview",
    "/api/partner/overview", "/api/data-checks", "/api/nope", "/api/subjects?role=bad", "/api/coachees/CE01/pathway/x",
]


@pytest.fixture
def canary_client(tmp_path):
    return fixture_client(tmp_path, NOTES)


def sweep(client, principals=PRINCIPALS, paths=PATHS):
    out = []
    for role, subject in principals:
        for path in paths:
            r = client.get(path, headers=hdr(role, subject))
            out.append((role, subject, path, r.status_code, r.text + " " + str(dict(r.headers))))
    return out


def test_canary_only_in_the_assigned_coachs_notes_route(canary_client):
    seen = []
    for role, subject, path, status, blob in sweep(canary_client):
        for canary, owner, target in ((CANARY_A, "C01", "CE01"), (CANARY_B, "C02", "CE02")):
            if canary in blob:
                seen.append((role, subject, path, canary))
                assert (role, subject, path, status) == ("coach", owner, f"/api/coachees/{target}/notes", 200)
    # positive control: both canaries do reach their own coach
    assert {(s[1], s[3]) for s in seen} == {("C01", CANARY_A), ("C02", CANARY_B)}


def test_canary_not_in_any_non_coach_body_header_or_error(canary_client):
    for role, subject, path, status, blob in sweep(canary_client):
        if role != "coach":
            assert CANARY_A not in blob and CANARY_B not in blob, (role, subject, path)
            assert "ZZ-CANARY" not in blob


def test_other_coach_never_sees_the_canary(canary_client):
    for role, subject, path, status, blob in sweep(canary_client, principals=[("coach", "C01")]):
        assert CANARY_B not in blob, path
    for role, subject, path, status, blob in sweep(canary_client, principals=[("coach", "C02")]):
        assert CANARY_A not in blob, path


def test_canary_not_in_the_coachs_non_notes_responses_either(canary_client):
    """Even the assigned coach gets the note only on /notes (pathway and caseload carry no note)."""
    for role, subject, path, status, blob in sweep(canary_client, principals=[("coach", "C01"), ("coach", "C02")]):
        if not path.endswith("/notes"):
            assert "ZZ-CANARY" not in blob, (subject, path)


def test_canary_not_in_log_lines_or_output(canary_client, caplog, capfd):
    caplog.set_level(logging.DEBUG)
    sweep(canary_client)
    out, err = capfd.readouterr()
    assert "ZZ-CANARY" not in caplog.text
    assert "ZZ-CANARY" not in out and "ZZ-CANARY" not in err
    assert "coaching.access" in caplog.text  # sanity: the app did log requests
    for record in caplog.records:
        assert "ZZ-CANARY" not in record.getMessage()


def test_log_lines_hold_only_method_path_status_and_a_validated_role(canary_client, caplog):
    caplog.set_level(logging.INFO, logger="coaching.access")
    canary_client.get("/api/coachees/CE01/pathway", headers=hdr("coach", "C01"))
    canary_client.get("/api/coachees/CE01/pathway", headers=hdr("<script>x</script>", "ZZ-ECHO-1"))
    lines = [r.getMessage() for r in caplog.records if r.name == "coaching.access"]
    assert lines[0] == "GET /api/coachees/CE01/pathway -> 200 role=coach"
    assert lines[1] == "GET /api/coachees/CE01/pathway -> 401 role=-"
    assert all("ZZ-ECHO" not in line and "script" not in line for line in lines)


def test_an_error_whose_message_contains_the_canary_is_not_returned_or_logged(canary_client, monkeypatch, caplog, capfd):
    """Simulate a database failure whose message contains note text, on the one route that reads notes."""
    from app.store import Store

    def boom(self, coachee_id):
        raise RuntimeError(f"database failure near note: {CANARY_A}")

    monkeypatch.setattr(Store, "private_notes_for_coachee", boom)
    caplog.set_level(logging.DEBUG)
    r = canary_client.get("/api/coachees/CE01/notes", headers=hdr("coach", "C01"))  # not re-raised by the app
    assert r.status_code == 500 and r.json() == {"detail": "server error"}
    assert CANARY_A not in r.text and CANARY_A not in str(dict(r.headers))
    out, err = capfd.readouterr()
    assert CANARY_A not in caplog.text and CANARY_A not in out and CANARY_A not in err
    assert "unhandled RuntimeError on GET /api/coachees/CE01/notes" in caplog.text  # type only


def test_canary_not_reflected_through_headers_or_parameters(canary_client):
    r = canary_client.get("/api/coachees/CE01/pathway", headers=hdr("coach", CANARY_A))
    assert r.status_code == 403 and CANARY_A not in r.text
    r = canary_client.get("/api/subjects", params={"role": CANARY_B})
    assert r.status_code == 400 and CANARY_B not in r.text
    r = canary_client.get("/api/coach/caseload", headers=hdr("partner", "partner"), params={"coach_id": CANARY_A})
    assert r.status_code == 404 and CANARY_A not in r.text


def test_data_checks_never_carry_note_text(canary_client):
    for role, subject in (("coach", "C01"), ("coach", "C02"), ("partner", "partner")):
        r = canary_client.get("/api/data-checks", headers=hdr(role, subject))
        assert r.status_code == 200 and "ZZ-CANARY" not in r.text
    # the planted notes DO create an A13 record for the owning coach (text withheld)
    ids = lambda who: [i["issue_id"] for i in canary_client.get("/api/data-checks", headers=who).json()["issues"]]  # noqa: E731
    assert ids(hdr("coach", "C01")) == ["A13"]  # CE01's coach, escalation-related, coach-only
    assert ids(hdr("coach", "C02")) == ["A13"]  # CE02's own note beyond the placeholder
    assert ids(hdr("partner", "partner")) == []  # the partner never sees escalation-related records


def test_canary_not_in_validation_issues_or_flags_internals(tmp_path):
    ctx, clean = helpers.context_from(helpers.write_fixture(
        tmp_path / "fx2",
        sessions=[helpers.session_row(private_note=NOTES["S1"], escalation_flag="Y")]))
    for issue in clean.issues:
        assert "ZZ-CANARY" not in repr(issue)
    from app.rules.flags import evaluate_all
    assert "ZZ-CANARY" not in repr(evaluate_all(ctx))
