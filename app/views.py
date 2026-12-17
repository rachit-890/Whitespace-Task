"""Per-role response models (allowlists) and the builders that fill them.

Every response is a pydantic model with extra="forbid": a field that is not declared on the
model cannot be emitted, and a builder that passes an undeclared field fails at once. Models are
separate per role, so a sponsor model has no commitments, flags, alert or note field at all.

Builders call only the data-layer methods that role is allowed to need (see store.py).
"""
from __future__ import annotations

from dataclasses import replace
from typing import Any, Dict, Iterable, List, Optional

from pydantic import BaseModel, ConfigDict

from app.access import Principal, SPONSOR_SEP
from app.context import RuleContext
from app.models import Goal, Issue
from app.rules.flags import (
    FlagResult, REGISTRY, caseload_counts, commitment_totals, is_active,
)
from app.rules.rating import (
    Gas, coachee_gas, goal_trend, latest_rating, share_at_or_above_zero, valid_ratings,
)

ALERT_TEXT = "Refer under the wellbeing protocol"
GAS_FORMULA = ("GAS = sum of the latest rating of each goal that has a rating, divided by the number of those goals "
               "(equal weights). Share at or above 0 = coachees with GAS of 0 or more, divided by coachees that have a GAS.")
TREND_RULE = ("Trend = latest valid rating minus the previous valid rating; 'n/a' with fewer than 2 valid ratings. "
              "The baseline is not used.")


class _Model(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


# ------------------------------------------------------------------ shared pieces
class LevelOut(_Model):
    rating: int
    text: str


class HistoryPoint(_Model):
    session_date: str
    rating: int


class TrendOut(_Model):
    label: str
    delta: Optional[int]
    direction: Optional[str]
    history: List[HistoryPoint]


class GoalOut(_Model):
    goal_id: str
    goal_statement: str
    competency: str
    levels: List[LevelOut]
    baseline: Optional[int]
    baseline_missing: bool
    latest: Optional[int]
    trend: TrendOut


class GasOut(_Model):
    total: int
    n_goals: int
    mean: Optional[float]
    mean_display: Optional[str]
    at_or_above_zero: Optional[bool]


class ShareOut(_Model):
    numerator: int
    denominator: int
    pct: Optional[float]


class CommitmentsOut(_Model):
    kept: int
    made: int
    ratio: Optional[float]


class FlagOut(_Model):
    code: str
    severity: str
    reason: str
    facts: Dict[str, Any]


class AlertOut(_Model):
    text: str


# ------------------------------------------------------------- pathway views, per role
class CoacheePathwayView(_Model):
    coachee_id: str
    display_name: str
    as_of: str
    goals: List[GoalOut]
    gas: GasOut
    commitments: CommitmentsOut


class SponsorPathwayView(_Model):
    """No commitments, flags, alert, coach or note field exists on this model."""

    coachee_id: str
    display_name: str
    as_of: str
    goals: List[GoalOut]
    gas: GasOut


class CoachPathwayView(_Model):
    coachee_id: str
    display_name: str
    as_of: str
    bank: str
    role_type: str
    nationalisation_track: str
    goals: List[GoalOut]
    gas: GasOut
    commitments: CommitmentsOut
    flags: List[FlagOut]
    alert: Optional[AlertOut]


class PartnerPathwayView(_Model):
    """Flags exclude ESCALATION because that flag is never evaluated for the partner."""

    coachee_id: str
    display_name: str
    as_of: str
    coach_id: str
    coach_in_coaches_file: bool
    role_type: str
    nationalisation_track: str
    goals: List[GoalOut]
    gas: GasOut
    commitments: CommitmentsOut
    flags: List[FlagOut]


# ------------------------------------------------------------------ caseload views
class CoachInfo(_Model):
    coach_id: str
    coach_name: str
    max_active_coachees: int
    active_coachees: int
    over_caseload: bool
    flags: List[FlagOut]


class CoachCaseloadRow(_Model):
    coachee_id: str
    display_name: str
    active: bool
    gas: GasOut
    last_session: Optional[str]
    days_since_last_session: Optional[int]
    flags: List[FlagOut]
    alert: Optional[AlertOut]


class CoachCaseloadView(_Model):
    as_of: str
    coach: CoachInfo
    coachees: List[CoachCaseloadRow]


class PartnerCaseloadRow(_Model):
    coachee_id: str
    display_name: str
    active: bool
    gas: GasOut
    last_session: Optional[str]
    days_since_last_session: Optional[int]
    flags: List[FlagOut]


class PartnerCaseload(_Model):
    coach: CoachInfo
    coachees: List[PartnerCaseloadRow]


class PartnerCaseloadsView(_Model):
    as_of: str
    coaches: List[PartnerCaseload]


# ----------------------------------------------------------------------- notes view
class NoteOut(_Model):
    session_id: str
    session_date: str
    escalation: str
    note: str


class NotesView(_Model):
    coachee_id: str
    alert: Optional[AlertOut]
    notes: List[NoteOut]


# --------------------------------------------------------------------- overviews
class SponsorRow(_Model):
    coachee_id: str
    display_name: str
    gas: GasOut


class SponsorOverview(_Model):
    as_of: str
    scope_bank: str
    scope_sponsor_role: str
    coachees: List[SponsorRow]
    share_at_or_above_zero: ShareOut
    gas_formula: str


class PartnerCoachRow(_Model):
    coach_id: str
    coach_name: str
    max_active_coachees: int
    active_coachees: int
    over_caseload: bool


class UnassignedCoachee(_Model):
    coachee_id: str
    coach_id: str


class PartnerFlagRow(_Model):
    subject_id: str
    level: str
    code: str
    severity: str
    reason: str
    facts: Dict[str, Any]


class PartnerOverview(_Model):
    as_of: str
    coaches: List[PartnerCoachRow]
    coachees_with_unknown_coach: List[UnassignedCoachee]
    coachees_with_gas: int
    share_at_or_above_zero: ShareOut
    mean_of_coachee_gas: Optional[float]
    flag_counts: Dict[str, int]
    flags: List[PartnerFlagRow]
    gas_formula: str


# ------------------------------------------------------------------ data checks view
class IssueOut(_Model):
    issue_id: str
    code: str
    severity: str
    file: str
    line: Optional[int]
    row_key: str
    field: str
    message: str
    handling: str
    effect: str
    coachee_id: Optional[str]


class FileCountsOut(_Model):
    file: str
    raw_rows: int
    kept_rows: int
    deduped: int
    quarantined: int
    excluded_rows: int


class DataChecksView(_Model):
    as_of: str
    audience: str
    counts_by_handling: Dict[str, int]
    files: List[FileCountsOut]
    issues: List[IssueOut]


# ============================================================================ builders
def _mean_display(gas: Gas) -> Optional[str]:
    return None if gas.mean is None else f"{float(gas.mean):.2f}"


def gas_out(ctx: RuleContext, coachee_id: str) -> GasOut:
    gas = coachee_gas(ctx, coachee_id)
    return GasOut(
        total=gas.total, n_goals=gas.n_goals,
        mean=None if gas.mean is None else round(float(gas.mean), 4),
        mean_display=_mean_display(gas), at_or_above_zero=gas.at_or_above_zero,
    )


def share_out(ctx: RuleContext, coachee_ids: Iterable[str]) -> ShareOut:
    share = share_at_or_above_zero(ctx, list(coachee_ids))
    return ShareOut(numerator=share.numerator, denominator=share.denominator,
                    pct=None if share.pct is None else round(share.pct, 1))


def _levels(goal: Goal) -> List[LevelOut]:
    return [LevelOut(rating=-2, text=goal.level_m2), LevelOut(rating=-1, text=goal.level_m1),
            LevelOut(rating=0, text=goal.level_0), LevelOut(rating=1, text=goal.level_p1),
            LevelOut(rating=2, text=goal.level_p2)]


def goal_views(ctx: RuleContext, coachee_id: str) -> List[GoalOut]:
    out: List[GoalOut] = []
    for goal in ctx.store.goals(coachee_id=coachee_id):
        trend = goal_trend(ctx, goal.goal_id)
        history = [HistoryPoint(session_date=p.session_date.isoformat(), rating=p.rating)
                   for p in valid_ratings(ctx, goal.goal_id)]
        out.append(GoalOut(
            goal_id=goal.goal_id, goal_statement=goal.goal_statement, competency=goal.competency,
            levels=_levels(goal), baseline=goal.baseline_rating, baseline_missing=goal.baseline_rating is None,
            latest=latest_rating(ctx, goal.goal_id),
            trend=TrendOut(label=trend.label, delta=trend.delta, direction=trend.direction, history=history),
        ))
    return out


def commitments_out(ctx: RuleContext, coachee_id: str) -> CommitmentsOut:
    kept, made = commitment_totals(ctx, coachee_id)
    return CommitmentsOut(kept=kept, made=made, ratio=round(kept / made, 4) if made else None)


def _flag_out(f: FlagResult) -> FlagOut:
    return FlagOut(code=f.code, severity=f.severity, reason=f.reason, facts=f.facts)


def _alert(flags: Iterable[FlagResult]) -> Optional[AlertOut]:
    return AlertOut(text=ALERT_TEXT) if any(f.code == "ESCALATION" for f in flags) else None


def pathway_view(ctx: RuleContext, role: str, coachee_id: str):
    c = ctx.store.coachee(coachee_id)
    assert c is not None  # the guard has already checked scope
    base: Dict[str, Any] = dict(
        coachee_id=c.coachee_id, display_name=c.display_name, as_of=ctx.as_of.isoformat(),
        goals=goal_views(ctx, coachee_id), gas=gas_out(ctx, coachee_id),
    )
    if role == "sponsor":
        return SponsorPathwayView(**base)
    if role == "coachee":
        return CoacheePathwayView(**base, commitments=commitments_out(ctx, coachee_id))
    if role == "coach":
        flags = REGISTRY.evaluate(ctx, role="coach", coachee_ids=[coachee_id], coach_ids=[])
        return CoachPathwayView(
            **base, bank=c.bank, role_type=c.role_type, nationalisation_track=c.nationalisation_track,
            commitments=commitments_out(ctx, coachee_id), flags=[_flag_out(f) for f in flags], alert=_alert(flags))
    if role == "partner":
        flags = REGISTRY.evaluate(ctx, role="partner", coachee_ids=[coachee_id], coach_ids=[])
        known = c.coach_id in {k.coach_id for k in ctx.store.coaches()}
        return PartnerPathwayView(
            **base, coach_id=c.coach_id, coach_in_coaches_file=known, role_type=c.role_type,
            nationalisation_track=c.nationalisation_track, commitments=commitments_out(ctx, coachee_id),
            flags=[_flag_out(f) for f in flags])
    raise ValueError(role)  # pragma: no cover


def _coach_info(ctx: RuleContext, coach_id: str, role: str) -> CoachInfo:
    coach = next(c for c in ctx.store.coaches() if c.coach_id == coach_id)
    active = caseload_counts(ctx).get(coach_id, 0)
    flags = REGISTRY.evaluate(ctx, role=role, coachee_ids=[], coach_ids=[coach_id])
    return CoachInfo(coach_id=coach.coach_id, coach_name=coach.coach_name,
                     max_active_coachees=coach.max_active_coachees, active_coachees=active,
                     over_caseload=active > coach.max_active_coachees, flags=[_flag_out(f) for f in flags])


def _last_session(ctx: RuleContext, coachee_id: str):
    dates = [d for d in ctx.store.session_dates(coachee_id) if d <= ctx.as_of]
    if not dates:
        return None, None
    last = max(dates)
    return last.isoformat(), (ctx.as_of - last).days


def _caseload_rows(ctx: RuleContext, coach_id: str, role: str):
    assigned = [c for c in ctx.store.coachees() if c.coach_id == coach_id]
    ids = [c.coachee_id for c in assigned]
    flags = REGISTRY.evaluate(ctx, role=role, coachee_ids=ids, coach_ids=[])
    by_subject: Dict[str, List[FlagResult]] = {}
    for f in flags:
        by_subject.setdefault(f.subject_id, []).append(f)
    rows = []
    for c in assigned:
        mine = by_subject.get(c.coachee_id, [])
        last, days = _last_session(ctx, c.coachee_id)
        common = dict(coachee_id=c.coachee_id, display_name=c.display_name,
                      active=is_active(c.engagement_start, c.engagement_end, ctx.as_of),
                      gas=gas_out(ctx, c.coachee_id), last_session=last, days_since_last_session=days,
                      flags=[_flag_out(f) for f in mine])
        rows.append(CoachCaseloadRow(**common, alert=_alert(mine)) if role == "coach" else PartnerCaseloadRow(**common))
    return rows


def coach_caseload_view(ctx: RuleContext, coach_id: str) -> CoachCaseloadView:
    return CoachCaseloadView(as_of=ctx.as_of.isoformat(), coach=_coach_info(ctx, coach_id, "coach"),
                             coachees=_caseload_rows(ctx, coach_id, "coach"))


def partner_caseloads_view(ctx: RuleContext, coach_ids: Iterable[str]) -> PartnerCaseloadsView:
    return PartnerCaseloadsView(
        as_of=ctx.as_of.isoformat(),
        coaches=[PartnerCaseload(coach=_coach_info(ctx, cid, "partner"),
                                 coachees=_caseload_rows(ctx, cid, "partner")) for cid in coach_ids])


def notes_view(ctx: RuleContext, coachee_id: str) -> NotesView:
    """Called only from the assigned coach's notes route."""
    flags = REGISTRY.evaluate(ctx, role="coach", coachee_ids=[coachee_id], coach_ids=[])
    rows = ctx.store.private_notes_for_coachee(coachee_id)
    return NotesView(
        coachee_id=coachee_id, alert=_alert(flags),
        notes=[NoteOut(session_id=r.session_id, session_date=r.session_date.isoformat(),
                       escalation=r.escalation, note=r.note) for r in rows])


def sponsor_overview(ctx: RuleContext, principal: Principal) -> SponsorOverview:
    bank, _, role = principal.subject.partition(SPONSOR_SEP)
    ids = sorted(principal.scope)
    rows = []
    for cid in ids:
        c = ctx.store.coachee(cid)
        rows.append(SponsorRow(coachee_id=cid, display_name=c.display_name, gas=gas_out(ctx, cid)))
    return SponsorOverview(as_of=ctx.as_of.isoformat(), scope_bank=bank, scope_sponsor_role=role, coachees=rows,
                           share_at_or_above_zero=share_out(ctx, ids), gas_formula=GAS_FORMULA)


def partner_overview(ctx: RuleContext) -> PartnerOverview:
    coaches = ctx.store.coaches()
    known = {c.coach_id for c in coaches}
    counts = caseload_counts(ctx)
    ids = [c.coachee_id for c in ctx.store.coachees()]
    gases = [coachee_gas(ctx, cid) for cid in ids]
    rated = [g for g in gases if g.mean is not None]
    flags = REGISTRY.evaluate(ctx, role="partner")  # ESCALATION is not evaluated for the partner
    flag_counts: Dict[str, int] = {}
    for f in flags:
        flag_counts[f.code] = flag_counts.get(f.code, 0) + 1
    return PartnerOverview(
        as_of=ctx.as_of.isoformat(),
        coaches=[PartnerCoachRow(coach_id=c.coach_id, coach_name=c.coach_name,
                                 max_active_coachees=c.max_active_coachees,
                                 active_coachees=counts.get(c.coach_id, 0),
                                 over_caseload=counts.get(c.coach_id, 0) > c.max_active_coachees) for c in coaches],
        coachees_with_unknown_coach=[UnassignedCoachee(coachee_id=c.coachee_id, coach_id=c.coach_id)
                                     for c in ctx.store.coachees() if c.coach_id not in known],
        coachees_with_gas=len(rated), share_at_or_above_zero=share_out(ctx, ids),
        mean_of_coachee_gas=round(float(sum(g.mean for g in rated) / len(rated)), 4) if rated else None,
        flag_counts=flag_counts,
        flags=[PartnerFlagRow(subject_id=f.subject_id, level=f.level, code=f.code, severity=f.severity,
                              reason=f.reason, facts=f.facts) for f in flags],
        gas_formula=GAS_FORMULA)


def _visible_issues(ctx: RuleContext, role: str, scope: Iterable[str]) -> List[Issue]:
    """R4.3. Partner: everything except escalation-related issues. Coach: own coachees' issues
    plus file-level issues (coachee_id None), including escalation-related ones for own coachees."""
    scope = set(scope)
    out: List[Issue] = []
    for issue in ctx.store.issues():
        if role == "partner":
            if not issue.coach_only:
                out.append(issue)
        elif role == "coach":
            if issue.coachee_id is None:
                # count-only wording for aggregated records so other coaches' ids are not listed
                out.append(issue if not issue.summary else replace(issue, message=issue.summary))
            elif issue.coachee_id in scope:
                out.append(issue)
    return out


def data_checks_view(ctx: RuleContext, role: str, scope: Iterable[str]) -> DataChecksView:
    issues = _visible_issues(ctx, role, scope)
    counts: Dict[str, int] = {}
    for i in issues:
        counts[i.handling] = counts.get(i.handling, 0) + 1
    files = [FileCountsOut(file=name + ".csv", raw_rows=s.raw, kept_rows=s.kept, deduped=s.deduped,
                           quarantined=s.quarantined, excluded_rows=s.excluded_rows)
             for name, s in ctx.store.stats.items()]
    return DataChecksView(
        as_of=ctx.as_of.isoformat(), audience=role, counts_by_handling=counts, files=files,
        issues=[IssueOut(issue_id=i.issue_id, code=i.code, severity=i.severity, file=i.file, line=i.line,
                         row_key=i.row_key, field=i.field, message=i.message, handling=i.handling,
                         effect=i.effect, coachee_id=i.coachee_id) for i in issues])
