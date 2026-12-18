"""Pre-session brief for the assigned coach.

Built only from numbers the rule functions already compute, plus fixed sentence templates.
No AI is used, and nothing here reads private note text: the data it touches is ratings, dates,
commitment counts, sponsor check-in flags, flags and Data Checks records (whose messages never
contain note text). Every item names the rule that produced it and carries the numbers behind it,
so each figure can be traced.

Access: coach role, assigned coachee only (resource "brief" in access.FEATURE_PERMISSIONS).
"""
from __future__ import annotations

from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel, ConfigDict

from app.access import Principal, guard
from app.context import RuleContext
from app.rules.flags import REGISTRY, commitment_totals
from app.rules.rating import coachee_gas, goal_trend, latest_rating
from app.views import ALERT_TEXT

MINUS = "\u2212"
BUILT_FROM = "Computed from the data with fixed rules. No AI is used."

FLAG_TITLES = {
    "NO_SESSION_28D": "No session in 28 days",
    "NO_RATING_CHANGE_3": "No rating change in the last 3 sessions",
    "LOW_COMMITMENTS": "Under 50% of commitments kept",
    "ESCALATION": "Wellbeing",
}

router = APIRouter(prefix="/api")


class _Model(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class BriefItem(_Model):
    topic: str
    text: str
    facts: Dict[str, Any]  # the numbers behind the sentence
    source: str  # where the numbers come from, in plain words (shown on the page)
    rule: str  # the code that produced them, for tracing


class BriefView(_Model):
    coachee_id: str
    display_name: str
    as_of: str
    built_from: str
    summary: str
    items: List[BriefItem]


def _signed(n: Optional[int]) -> str:
    if n is None:
        return "n/a"
    if n == 0:
        return "0"
    return f"+{n}" if n > 0 else f"{MINUS}{abs(n)}"


def _num(value: float) -> str:
    text = f"{value:.2f}"
    return MINUS + text[1:] if text.startswith("-") else text


def _plural(n: int, one: str, many: Optional[str] = None) -> str:
    return f"{n} {one if n == 1 else (many or one + 's')}"


def build_brief(ctx: RuleContext, coachee_id: str) -> BriefView:
    store = ctx.store
    coachee = store.coachee(coachee_id)
    assert coachee is not None  # the guard has already checked scope
    items: List[BriefItem] = []
    flags = REGISTRY.evaluate(ctx, role="coach", coachee_ids=[coachee_id], coach_ids=[])
    escalated = any(f.code == "ESCALATION" for f in flags)

    if escalated:
        items.append(BriefItem(topic="Wellbeing", text=f"{ALERT_TEXT}.", facts={},
                               source="From the escalation flag on a session", rule="flag ESCALATION"))

    gas = coachee_gas(ctx, coachee_id)
    goals = store.goals(coachee_id=coachee_id)
    latest = [r for r in (latest_rating(ctx, g.goal_id) for g in goals) if r is not None]
    if gas.n_goals == 0:
        gas_text = "No goal has a valid rating yet, so there is no GAS score."
        summary_gas = "no GAS score yet"
    else:
        terms = " + ".join(_signed(v).lstrip("+") for v in latest)
        gas_text = (f"{_num(float(gas.mean))} is the mean of the latest ratings across {_plural(gas.n_goals, 'goal')}: "
                    f"({terms}) \u00f7 {gas.n_goals} = {_num(float(gas.mean))}.")
        summary_gas = f"GAS {_num(float(gas.mean))} (n = {_plural(gas.n_goals, 'goal')})"
    items.append(BriefItem(
        topic="GAS score", text=gas_text, source="From the latest rating of each goal", rule="rules.rating.coachee_gas",
        facts={"total": gas.total, "n_goals": gas.n_goals, "mean": None if gas.mean is None else round(float(gas.mean), 4)}))

    for goal in goals:
        trend = goal_trend(ctx, goal.goal_id)
        latest_value = latest_rating(ctx, goal.goal_id)
        baseline = "not recorded" if goal.baseline_rating is None else _signed(goal.baseline_rating)
        trend_text = "n/a (fewer than 2 valid ratings)" if trend.delta is None else f"{trend.label} ({trend.direction})"
        items.append(BriefItem(
            topic=f"Goal {goal.goal_id}",
            text=f"{goal.competency}: baseline {baseline}, latest {_signed(latest_value) if latest_value is not None else 'none yet'}, trend {trend_text}.",
            source="From the ratings, session by session", rule="rules.rating.goal_trend",
            facts={"goal_id": goal.goal_id, "baseline": goal.baseline_rating, "latest": latest_value,
                   "trend": trend.delta, "ratings": list(trend.history)}))

    dates = [d for d in store.session_dates(coachee_id) if d <= ctx.as_of]
    if dates:
        last = max(dates)
        days = (ctx.as_of - last).days
        last_text = f"Last session {last.isoformat()}, {days} days before the as-of date."
        summary_last = f"last session {days} days ago"
        last_facts: Dict[str, Any] = {"last_session": last.isoformat(), "days_since": days}
    else:
        last_text, summary_last = "No session on record.", "no session on record"
        last_facts = {"last_session": None, "days_since": None}
    items.append(BriefItem(topic="Last session", text=last_text, facts=last_facts,
                           source="From the session dates", rule="store.session_dates"))

    kept, made = commitment_totals(ctx, coachee_id)
    left_out = sum(1 for r in store.commitment_rows(coachee_id) if not r.commitments_valid and r.session_date <= ctx.as_of)
    if made == 0:
        commit_text = "No commitments recorded."
    else:
        commit_text = f"Kept {kept} of {made} commitments ({round(100 * kept / made)}%)."
    if left_out:
        commit_text += f" {_plural(left_out, 'session')} with inconsistent counts left out (see Data Checks)."
    items.append(BriefItem(topic="Commitments", text=commit_text, source="From the commitment counts",
                           rule="rules.flags.commitment_totals",
                           facts={"kept": kept, "made": made, "ratio": round(kept / made, 4) if made else None,
                                  "sessions_left_out": left_out}))

    attention = [f for f in flags if f.code != "ESCALATION"]
    for f in attention:
        title = FLAG_TITLES.get(f.code, f.code)
        items.append(BriefItem(topic=title, text=f.reason, facts=dict(f.facts),
                               source=f"From the flag rule: {title.lower()}", rule=f"flag {f.code}"))

    checkins = [r for r in store.sponsor_checkin_rows(coachee_id) if r.sponsor_checkin == "Y" and r.session_date <= ctx.as_of]
    if checkins:
        when = max(r.session_date for r in checkins).isoformat()
        items.append(BriefItem(topic="Sponsor check-in", text=f"Most recent session with a sponsor check-in: {when}.",
                               facts={"last_checkin": when}, source="From the sponsor check-in column",
                               rule="store.sponsor_checkin_rows"))
    else:
        items.append(BriefItem(topic="Sponsor check-in", text="No sponsor check-in on record.",
                               facts={"last_checkin": None}, source="From the sponsor check-in column",
                               rule="store.sponsor_checkin_rows"))

    for issue in store.issues():
        # The note-related record (A13) is about the note, not about a figure in this brief, so it stays out:
        # the brief never points at the note. Everything else that changes a number for this coachee is listed.
        if issue.coachee_id == coachee_id and issue.code != "ESCALATION_NOTE_SENSITIVE":
            items.append(BriefItem(topic=f"Data check {issue.issue_id}", text=f"{issue.message}. Effect: {issue.effect}",
                                   facts={"issue_id": issue.issue_id, "handling": issue.handling},
                                   source="From Data Checks", rule="data checks"))

    if attention:
        flag_text = f"{_plural(len(attention), 'flag')} to look at"
    else:
        flag_text = "no other flags" if escalated else "no flags"
    summary = f"{coachee.display_name}: {summary_gas}; {summary_last}; {flag_text}."
    if escalated:
        summary = f"{ALERT_TEXT}. {summary}"
    return BriefView(coachee_id=coachee_id, display_name=coachee.display_name, as_of=ctx.as_of.isoformat(),
                     built_from=BUILT_FROM, summary=summary, items=items)


@router.get("/coachees/{coachee_id}/brief")
def brief(coachee_id: str, request: Request,
          principal: Principal = Depends(guard("brief", coachee_param="coachee_id"))):
    return build_brief(request.app.state.ctx, coachee_id)
