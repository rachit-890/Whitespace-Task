"""T3: role and subject enforcement on every endpoint (spec/design.md sections 4 and 6)."""
import re

import pytest

import golden
from api_helpers import ALERT, hdr
from app import access
from app import api as api_module


# ------------------------------------------------------------------- the matrix
def test_matrix_is_large_enough_to_mean_something(matrix):
    assert len(matrix) > 2000


def test_every_response_matches_the_permission_matrix(matrix):
    wrong = [(r.role, r.subject, r.path, r.status, r.expected) for r in matrix if r.status != r.expected]
    assert wrong == []


def test_matrix_covers_each_outcome(matrix):
    assert {r.status for r in matrix} == {200, 403, 404}
    assert {r.resource for r in matrix} == {"pathway", "notes", "caseload", "sponsor_overview", "partner_overview", "data_checks"}


def test_denied_responses_carry_no_data(matrix):
    for r in matrix:
        if r.status in (401, 403):
            assert r.json == {"detail": "unauthenticated" if r.status == 401 else "forbidden"}, (r.role, r.subject, r.path)
        if r.status == 404:
            assert r.json == {"detail": "not found"}


# ----------------------------------------------------- 401 / 403 on bad identities
@pytest.mark.parametrize("headers", [
    {}, {"X-Role": "coach"}, {"X-Subject": "C01"}, {"X-Role": "", "X-Subject": "C01"},
    {"X-Role": "coach", "X-Subject": ""}, {"X-Role": "coach", "X-Subject": "   "},
    {"X-Role": "admin", "X-Subject": "C01"}, {"X-Role": "root", "X-Subject": "partner"},
    {"X-Role": "COACH ", "X-Subject": "nobody"},
])
def test_missing_or_unknown_role_is_401_or_403_never_data(client, headers):
    for path in ("/api/coachees/CE01/pathway", "/api/coach/caseload", "/api/partner/overview",
                 "/api/sponsor/overview", "/api/data-checks", "/api/coachees/CE01/notes"):
        r = client.get(path, headers=headers)
        assert r.status_code in (401, 403), (headers, path, r.status_code)
        assert r.json() in ({"detail": "unauthenticated"}, {"detail": "forbidden"})


def test_unknown_subject_is_403_for_every_role(client):
    for role in ("coachee", "coach", "sponsor", "partner"):
        r = client.get("/api/coachees/CE01/pathway", headers=hdr(role, "no-such-subject"))
        assert r.status_code == 403 and r.json() == {"detail": "forbidden"}


def test_error_bodies_never_echo_the_request(client):
    for value in ("<script>alert(1)</script>", "../../etc/passwd", "ZZ-ECHO-9d41"):
        r = client.get("/api/coachees/CE01/pathway", headers=hdr("coach", value))
        assert value not in r.text
        r = client.get("/api/coachees/CE01/pathway", headers=hdr(value, "C01"))
        assert value not in r.text
        r = client.get("/api/subjects", params={"role": value})
        assert value not in r.text and r.status_code == 400
    assert client.get("/api/nope").status_code == 404


# ---------------------------------------------------------- coachee sees only self
def test_coachee_sees_only_their_own_data(client, clean):
    for c in clean.coachees:
        mine = client.get(f"/api/coachees/{c.coachee_id}/pathway", headers=hdr("coachee", c.coachee_id))
        assert mine.status_code == 200
        assert set(re.findall(r"CE\d{2}", mine.text)) == {c.coachee_id}
        for other in clean.coachees:
            if other.coachee_id != c.coachee_id:
                r = client.get(f"/api/coachees/{other.coachee_id}/pathway", headers=hdr("coachee", c.coachee_id))
                assert r.status_code == 403


def test_coachee_cannot_reach_any_other_resource(client):
    h = hdr("coachee", "CE01")
    for path in ("/api/coach/caseload", "/api/coachees/CE01/notes", "/api/sponsor/overview",
                 "/api/partner/overview", "/api/data-checks"):
        assert client.get(path, headers=h).status_code == 403, path


# ------------------------------------------------------------ coach boundaries
def test_a_coach_cannot_open_another_coachs_coachee(client, clean):
    for coach in clean.coaches:
        own = {c.coachee_id for c in clean.coachees if c.coach_id == coach.coach_id}
        assert own  # every coach has coachees
        for c in clean.coachees:
            h = hdr("coach", coach.coach_id)
            expected = 200 if c.coachee_id in own else 403
            assert client.get(f"/api/coachees/{c.coachee_id}/pathway", headers=h).status_code == expected
            assert client.get(f"/api/coachees/{c.coachee_id}/notes", headers=h).status_code == expected


def test_a_coach_cannot_open_another_coachs_caseload(client):
    assert client.get("/api/coach/caseload", headers=hdr("coach", "C01"), params={"coach_id": "C02"}).status_code == 403
    assert client.get("/api/coach/caseload", headers=hdr("coach", "C01"), params={"coach_id": "C01"}).status_code == 200


# ------------------------------------------------- A2 at API level: CE21 (coach C05)
def test_A2_api_nobody_in_the_coach_role_can_open_CE21(client, clean):
    assert next(c for c in clean.coachees if c.coachee_id == "CE21").coach_id == "C05"
    for coach_id in [c.coach_id for c in clean.coaches] + ["C05", "C99"]:
        for path in ("/api/coachees/CE21/pathway", "/api/coachees/CE21/notes"):
            r = client.get(path, headers=hdr("coach", coach_id))
            assert r.status_code == 403 and r.json() == {"detail": "forbidden"}, (coach_id, path)


def test_A2_api_ce21_is_in_no_coach_caseload(client, clean):
    for coach in clean.coaches:
        rows = client.get("/api/coach/caseload", headers=hdr("coach", coach.coach_id)).json()["coachees"]
        assert "CE21" not in [row["coachee_id"] for row in rows]
    assert client.get("/api/coach/caseload", headers=hdr("coach", "C05")).status_code == 403


def test_A2_api_the_matching_sponsor_and_the_partner_can_open_CE21(client, clean):
    ce21 = next(c for c in clean.coachees if c.coachee_id == "CE21")
    matching = f"{ce21.bank}|{ce21.sponsor_role}"
    assert matching == "Bank Alpha|Head of function"
    r = client.get("/api/coachees/CE21/pathway", headers=hdr("sponsor", matching))
    assert r.status_code == 200 and r.json()["coachee_id"] == "CE21"
    others = {f"{c.bank}|{c.sponsor_role}" for c in clean.coachees} - {matching}
    for subject in others:
        assert client.get("/api/coachees/CE21/pathway", headers=hdr("sponsor", subject)).status_code == 403
    p = client.get("/api/coachees/CE21/pathway", headers=hdr("partner", "partner"))
    assert p.status_code == 200
    assert p.json()["coach_id"] == "C05" and p.json()["coach_in_coaches_file"] is False
    own = client.get("/api/coachees/CE21/pathway", headers=hdr("coachee", "CE21"))
    assert own.status_code == 200
    # CE21 stays in GAS
    assert p.json()["gas"]["n_goals"] > 0
    assert client.get("/api/partner/overview", headers=hdr("partner", "partner")).json()["coachees_with_gas"] == 21


# ------------------------------------------------------------ route coverage guard
def test_every_api_route_is_guarded_and_has_a_permission_rule(client):
    from fastapi.routing import APIRoute

    seen = {}
    # FastAPI 0.168 wraps an included router lazily, so read the routes from the router itself.
    for route in api_module.router.routes:
        if isinstance(route, APIRoute) and route.path.startswith("/api"):
            resources = {getattr(d.call, "__resource__", None) for d in route.dependant.dependencies}
            resources |= {getattr(d.dependency, "__resource__", None) for d in route.dependencies}
            resources.discard(None)
            assert len(resources) == 1, f"{route.path} has no guard() or public() dependency"
            seen[route.path] = resources.pop()
    assert set(seen) == {"/api/meta", "/api/subjects", "/api/coachees/{coachee_id}/pathway", "/api/coach/caseload",
                         "/api/coachees/{coachee_id}/notes", "/api/sponsor/overview", "/api/partner/overview",
                         "/api/data-checks"}
    guarded = {res for res in seen.values() if res not in access.PUBLIC_RESOURCES}
    permitted = {res for _, res in access.PERMISSIONS}
    assert guarded == permitted  # no route without a rule, no rule without a route
    assert {res for res in seen.values() if res in access.PUBLIC_RESOURCES} == access.PUBLIC_RESOURCES


def test_permission_table_only_names_known_roles():
    assert {role for role, _ in access.PERMISSIONS} <= set(access.ROLES)


def test_guard_refuses_a_resource_without_a_rule():
    with pytest.raises(ValueError):
        access.guard("brand_new_resource")


def test_public_endpoints_need_no_headers_and_hold_no_personal_data(client):
    meta = client.get("/api/meta")
    assert meta.status_code == 200
    assert client.get("/api/subjects").status_code == 200
    assert ALERT not in meta.text and "Private" not in meta.text
