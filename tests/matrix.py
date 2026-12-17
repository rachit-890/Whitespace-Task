"""The permission matrix as an independent oracle: expected status for every (principal, request).

Scopes are recomputed here from the validated coachee list, not taken from the app.
"""
from dataclasses import dataclass
from typing import Dict, List, Optional, Set, Tuple

from api_helpers import hdr

MISSING = None


@dataclass
class Result:
    role: Optional[str]
    subject: Optional[str]
    resource: str
    path: str
    target: Optional[str]
    status: int
    expected: int
    text: str
    json: object


def principals(clean) -> List[Tuple[str, str]]:
    """Valid principals plus invalid ones (unknown subject for a real role)."""
    out = [("coachee", c.coachee_id) for c in clean.coachees]
    out += [("coach", c.coach_id) for c in clean.coaches]
    out += [("sponsor", f"{b}|{r}") for b, r in sorted({(c.bank, c.sponsor_role) for c in clean.coachees})]
    out += [("partner", "partner")]
    # unknown subjects: must be 403, never data
    out += [("coachee", "CE99"), ("coach", "C05"), ("coach", "C99"), ("sponsor", "Nope|Nope"),
            ("sponsor", "Bank Alpha"), ("partner", "partner2")]
    return out


def scope(clean, role: str, subject: str) -> Optional[Set[str]]:
    """None = the subject is not valid for the role (403 everywhere)."""
    ids = {c.coachee_id for c in clean.coachees}
    if role == "coachee":
        return {subject} if subject in ids else None
    if role == "coach":
        if subject not in {c.coach_id for c in clean.coaches}:
            return None
        return {c.coachee_id for c in clean.coachees if c.coach_id == subject}
    if role == "sponsor":
        s = {c.coachee_id for c in clean.coachees if f"{c.bank}|{c.sponsor_role}" == subject}
        return s or None
    if role == "partner":
        return ids if subject == "partner" else None
    return None


def expected_status(clean, role, subject, resource, target=None, coach_param=None) -> int:
    sc = scope(clean, role, subject)
    if sc is None:
        return 403
    allowed = {
        "pathway": {"coachee", "coach", "sponsor", "partner"},
        "notes": {"coach"},
        "caseload": {"coach", "partner"},
        "sponsor_overview": {"sponsor"},
        "partner_overview": {"partner"},
        "data_checks": {"coach", "partner"},
    }[resource]
    if role not in allowed:
        return 403
    if resource in ("pathway", "notes"):
        if target in sc:
            return 200
        return 404 if role == "partner" else 403
    if resource == "caseload":
        coach_ids = {c.coach_id for c in clean.coaches}
        if coach_param is None:
            return 200
        if role == "coach":
            return 200 if coach_param == subject else 403
        return 200 if coach_param in coach_ids else 404
    return 200


def run_matrix(client, clean) -> List[Result]:
    results: List[Result] = []
    ids = [c.coachee_id for c in clean.coachees] + ["CE99"]
    requests = []
    for t in ids:
        requests.append(("pathway", f"/api/coachees/{t}/pathway", t, None))
        requests.append(("notes", f"/api/coachees/{t}/notes", t, None))
    requests += [("caseload", "/api/coach/caseload", None, None)]
    requests += [("caseload", f"/api/coach/caseload?coach_id={cid}", None, cid) for cid in ("C01", "C04", "C05", "C99")]
    requests += [("sponsor_overview", "/api/sponsor/overview", None, None),
                 ("partner_overview", "/api/partner/overview", None, None),
                 ("data_checks", "/api/data-checks", None, None)]
    for role, subject in principals(clean):
        for resource, path, target, coach_param in requests:
            r = client.get(path, headers=hdr(role, subject))
            try:
                body = r.json()
            except ValueError:
                body = None
            results.append(Result(role, subject, resource, path, target, r.status_code,
                                  expected_status(clean, role, subject, resource, target, coach_param),
                                  r.text, body))
    return results
