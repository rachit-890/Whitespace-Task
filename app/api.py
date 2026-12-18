"""HTTP routes. Thin: guard -> view builder. No access decision is made in a handler,
except the coach_id query parameter check, which uses the same FORBIDDEN response.

Every /api route either uses guard(<resource>) or public(<resource>); a test enforces it.
"""
from __future__ import annotations

from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Request

from app import views
from app.access import (
    FORBIDDEN, PARTNER_SUBJECT, ROLES, Principal, guard, public, sponsor_pairs, sponsor_subject,
)
from app.config import VERSION
from app.context import RuleContext

router = APIRouter(prefix="/api")


def _ctx(request: Request) -> RuleContext:
    return request.app.state.ctx


# --------------------------------------------------------------------------- public
@router.get("/meta", dependencies=[Depends(public("meta"))])
def meta(request: Request) -> dict:
    ctx = _ctx(request)
    return {
        "as_of": ctx.as_of.isoformat(),
        "ai_enabled": request.app.state.config.ai_enabled,
        "version": VERSION,
        "ai_drafting_built": False,  # AI drafting is not built; the tool runs fully without AI
        "gas_formula": views.GAS_FORMULA,
        "trend_rule": views.TREND_RULE,
        "roles": list(ROLES),
    }


@router.get("/subjects", dependencies=[Depends(public("subjects"))])
def subjects(request: Request, role: Optional[str] = Query(None)) -> dict:
    """Ids and display names for the role switch only. No scores, flags or notes."""
    ctx = _ctx(request)
    if role is not None and role not in ROLES:
        raise HTTPException(status_code=400, detail="unknown role")
    pools = {
        "coachee": [{"id": c.coachee_id, "name": c.display_name} for c in ctx.store.coachees()],
        "coach": [{"id": c.coach_id, "name": c.coach_name} for c in ctx.store.coaches()],
        "sponsor": [{"id": sponsor_subject(b, r), "name": f"{b} / {r}"} for b, r in sponsor_pairs(ctx)],
        "partner": [{"id": PARTNER_SUBJECT, "name": "White Spaces partner"}],
    }
    return {"subjects": pools} if role is None else {"subjects": {role: pools[role]}}


# ------------------------------------------------------------------------ guarded
@router.get("/coachees/{coachee_id}/pathway")
def pathway(coachee_id: str, request: Request,
            principal: Principal = Depends(guard("pathway", coachee_param="coachee_id"))):
    return views.pathway_view(_ctx(request), principal.role, coachee_id)


@router.get("/coach/caseload")
def caseload(request: Request, coach_id: Optional[str] = Query(None),
             principal: Principal = Depends(guard("caseload"))):
    ctx = _ctx(request)
    known = [c.coach_id for c in ctx.store.coaches()]
    if principal.role == "coach":
        if coach_id is not None and coach_id != principal.subject:
            raise FORBIDDEN  # a coach cannot open another coach's caseload
        return views.coach_caseload_view(ctx, principal.subject)
    # partner
    if coach_id is None:
        return views.partner_caseloads_view(ctx, known)
    if coach_id not in known:
        raise HTTPException(status_code=404, detail="not found")
    return views.partner_caseloads_view(ctx, [coach_id])


@router.get("/coachees/{coachee_id}/notes")
def notes(coachee_id: str, request: Request,
          principal: Principal = Depends(guard("notes", coachee_param="coachee_id"))):
    """The only route that reads note text (assigned coach only)."""
    return views.notes_view(_ctx(request), coachee_id)


@router.get("/sponsor/overview")
def sponsor_overview(request: Request, principal: Principal = Depends(guard("sponsor_overview"))):
    return views.sponsor_overview(_ctx(request), principal)


@router.get("/partner/overview")
def partner_overview(request: Request, principal: Principal = Depends(guard("partner_overview"))):
    return views.partner_overview(_ctx(request))


@router.get("/data-checks")
def data_checks(request: Request, principal: Principal = Depends(guard("data_checks"))):
    return views.data_checks_view(_ctx(request), principal.role, principal.scope)
