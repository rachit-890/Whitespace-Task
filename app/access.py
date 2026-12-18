"""Roles, subjects, scopes and the permission matrix. All access decisions are made here.

The role switch is a demo device, NOT authentication: anyone can send any X-Role / X-Subject.
The server still checks the pair on every call, so the rules can be tested.

Status codes (no response ever echoes the caller's input):
  401  missing or unrecognised role, or missing subject      {"detail": "unauthenticated"}
  403  subject unknown for the role, resource not allowed for the role, or coachee outside scope
                                                             {"detail": "forbidden"}
  404  only for the partner asking for a coachee/coach that does not exist
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Callable, Dict, FrozenSet, List, Optional, Tuple

from fastapi import Header, HTTPException, Request

from app.context import RuleContext

ROLES: Tuple[str, ...] = ("coachee", "coach", "sponsor", "partner")
SPONSOR_SEP = "|"
PARTNER_SUBJECT = "partner"

# Public resources need no role (they carry no personal data).
PUBLIC_RESOURCES = {"meta", "subjects"}

# (role, resource) -> scope rule. A pair that is not here is forbidden (403).
#   own          the coachee whose id is the subject
#   caseload     coachees assigned to the coach subject
#   scope        coachees whose bank and sponsor role match the sponsor subject
#   all          every coachee
#   own_coach    the coach subject only
#   coach_scoped issues for the coach's own coachees plus file-level issues
PERMISSIONS: Dict[Tuple[str, str], str] = {
    ("coachee", "pathway"): "own",
    ("coach", "pathway"): "caseload",
    ("sponsor", "pathway"): "scope",
    ("partner", "pathway"): "all",
    ("coach", "caseload"): "own_coach",
    ("partner", "caseload"): "all",
    ("coach", "notes"): "caseload",
    ("sponsor", "sponsor_overview"): "scope",
    ("partner", "partner_overview"): "all",
    ("coach", "data_checks"): "coach_scoped",
    ("partner", "data_checks"): "all",
}

# Rules for features added after the T3 route table. Kept apart so the T3 table stays exactly as tested;
# authorize() and guard() read both. "brief" is the pre-session brief: the assigned coach only.
FEATURE_PERMISSIONS: Dict[Tuple[str, str], str] = {
    ("coach", "brief"): "caseload",
}


def all_permissions() -> Dict[Tuple[str, str], str]:
    return {**PERMISSIONS, **FEATURE_PERMISSIONS}


UNAUTHENTICATED = HTTPException(status_code=401, detail="unauthenticated")
FORBIDDEN = HTTPException(status_code=403, detail="forbidden")


@dataclass(frozen=True)
class Principal:
    role: str
    subject: str
    scope: FrozenSet[str]  # coachee ids this principal may open


def sponsor_subject(bank: str, sponsor_role: str) -> str:
    return f"{bank}{SPONSOR_SEP}{sponsor_role}"


def sponsor_pairs(ctx: RuleContext) -> List[Tuple[str, str]]:
    return sorted({(c.bank, c.sponsor_role) for c in ctx.store.coachees()})


def resolve_principal(ctx: RuleContext, role_header: Optional[str], subject_header: Optional[str]) -> Principal:
    """Validate the (role, subject) pair against the data and compute the coachee scope."""
    role = (role_header or "").strip().lower()
    subject = (subject_header or "").strip()
    if role not in ROLES or not subject:
        raise UNAUTHENTICATED
    coachees = ctx.store.coachees()
    if role == "coachee":
        if subject not in {c.coachee_id for c in coachees}:
            raise FORBIDDEN
        scope = {subject}
    elif role == "coach":
        if subject not in {c.coach_id for c in ctx.store.coaches()}:
            raise FORBIDDEN  # includes C05, which is not in coaches.csv
        scope = {c.coachee_id for c in coachees if c.coach_id == subject}
    elif role == "sponsor":
        scope = {c.coachee_id for c in coachees if sponsor_subject(c.bank, c.sponsor_role) == subject}
        if not scope:
            raise FORBIDDEN
    else:  # partner
        if subject != PARTNER_SUBJECT:
            raise FORBIDDEN
        scope = {c.coachee_id for c in coachees}
    return Principal(role=role, subject=subject, scope=frozenset(scope))


def authorize(ctx: RuleContext, principal: Principal, resource: str, coachee_id: Optional[str] = None) -> None:
    """Raise 403 (or 404 for the partner) unless the principal may use the resource on that coachee."""
    if (principal.role, resource) not in all_permissions():
        raise FORBIDDEN
    if coachee_id is not None and coachee_id not in principal.scope:
        if principal.role == "partner":
            raise HTTPException(status_code=404, detail="not found")
        raise FORBIDDEN


def guard(resource: str, coachee_param: Optional[str] = None) -> Callable[..., Principal]:
    """FastAPI dependency factory. Every non-public route must use it (a test enforces this)."""
    if resource not in PUBLIC_RESOURCES and not any(r == resource for _, r in all_permissions()):
        raise ValueError(f"resource {resource!r} has no rule in PERMISSIONS")

    def dependency(
        request: Request,
        x_role: Optional[str] = Header(None, alias="X-Role"),
        x_subject: Optional[str] = Header(None, alias="X-Subject"),
    ) -> Principal:
        ctx: RuleContext = request.app.state.ctx
        principal = resolve_principal(ctx, x_role, x_subject)
        request.state.role = principal.role  # only a validated role is ever logged
        target = request.path_params.get(coachee_param) if coachee_param else None
        authorize(ctx, principal, resource, target)
        return principal

    dependency.__resource__ = resource  # type: ignore[attr-defined]
    return dependency


def public(resource: str) -> Callable[..., None]:
    """Marker dependency for routes that carry no personal data."""
    if resource not in PUBLIC_RESOURCES:
        raise ValueError(f"{resource!r} is not a public resource")

    def dependency() -> None:
        return None

    dependency.__resource__ = resource  # type: ignore[attr-defined]
    return dependency
