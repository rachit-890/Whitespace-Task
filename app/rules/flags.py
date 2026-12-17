"""Coach flags: one rule function per flag, registered with a decorator (R7.3).

To add a flag: write one function and decorate it. Nothing else changes.
A rule function receives (ctx, subject_id) and returns a FlagHit or None.
The registry adds the code, level, visibility and subject id to make a FlagResult.
Rules never look at roles; `visible_to` is applied when responses are built (Phase 3 API).
"""
from __future__ import annotations

from collections import Counter
from dataclasses import dataclass, field
from datetime import date
from typing import Any, Callable, Dict, FrozenSet, Iterable, List, Optional, Tuple

from app.context import RuleContext
from app.rules.rating import valid_ratings

NO_SESSION_DAYS = 28
LOW_COMMITMENT_RATIO_NUM, LOW_COMMITMENT_RATIO_DEN = 1, 2  # kept/made < 1/2


@dataclass(frozen=True)
class FlagHit:
    reason: str  # plain language
    facts: Dict[str, Any] = field(default_factory=dict)  # the numbers behind it


@dataclass(frozen=True)
class FlagResult:
    code: str
    level: str  # "coachee" or "coach"
    subject_id: str
    severity: str
    reason: str
    facts: Dict[str, Any]
    visible_to: FrozenSet[str]


@dataclass(frozen=True)
class FlagSpec:
    code: str
    level: str
    visible_to: FrozenSet[str]
    severity: str
    fn: Callable[[RuleContext, str], Optional[FlagHit]]


class FlagRegistry:
    def __init__(self) -> None:
        self._specs: Dict[str, FlagSpec] = {}

    def flag(self, code: str, level: str, visible_to: Iterable[str], severity: str = "warning"):
        if level not in ("coachee", "coach"):
            raise ValueError(f"level must be 'coachee' or 'coach', got {level!r}")

        def decorator(fn: Callable[[RuleContext, str], Optional[FlagHit]]):
            if code in self._specs:
                raise ValueError(f"flag {code} already registered")
            self._specs[code] = FlagSpec(code, level, frozenset(visible_to), severity, fn)
            return fn

        return decorator

    def specs(self) -> List[FlagSpec]:
        return list(self._specs.values())

    def copy(self) -> "FlagRegistry":
        other = FlagRegistry()
        other._specs = dict(self._specs)
        return other

    def evaluate(
        self,
        ctx: RuleContext,
        role: Optional[str] = None,
        coachee_ids: Optional[Iterable[str]] = None,
        coach_ids: Optional[Iterable[str]] = None,
    ) -> List[FlagResult]:
        """Evaluate flags. With `role`, flags that role may not see are NOT evaluated at all
        (so the partner path never even computes ESCALATION). With ids, only those subjects run."""
        results: List[FlagResult] = []
        all_coachees = [c.coachee_id for c in ctx.store.coachees()]
        all_coaches = [c.coach_id for c in ctx.store.coaches()]
        coachee_ids = all_coachees if coachee_ids is None else sorted(set(coachee_ids) & set(all_coachees))
        coach_ids = all_coaches if coach_ids is None else sorted(set(coach_ids) & set(all_coaches))
        for spec in self._specs.values():
            if role is not None and role not in spec.visible_to:
                continue
            subjects = coachee_ids if spec.level == "coachee" else coach_ids
            for subject in subjects:
                hit = spec.fn(ctx, subject)
                if hit is not None:
                    results.append(FlagResult(spec.code, spec.level, subject, spec.severity,
                                              hit.reason, dict(hit.facts), spec.visible_to))
        return results


REGISTRY = FlagRegistry()
flag = REGISTRY.flag


# ------------------------------------------------------------------ shared helpers
def is_active(engagement_start: date, engagement_end: date, as_of: date) -> bool:
    """D2: active when as-of lies within the engagement dates, inclusive."""
    return engagement_start <= as_of <= engagement_end


def caseload_counts(ctx: RuleContext) -> Dict[str, int]:
    """Active coachees per coach_id as written on the coachee (includes ids not in coaches.csv)."""
    counts: Counter = Counter()
    for c in ctx.store.coachees():
        if is_active(c.engagement_start, c.engagement_end, ctx.as_of):
            counts[c.coach_id] += 1
    return dict(counts)


def commitment_totals(ctx: RuleContext, coachee_id: str) -> Tuple[int, int]:
    """(kept, made) over included sessions with valid commitments, up to as-of (R3 A8)."""
    kept = made = 0
    for s in ctx.store.commitment_rows(coachee_id):
        if s.commitments_valid and s.session_date <= ctx.as_of:
            kept += s.commitments_kept or 0
            made += s.commitments_made or 0
    return kept, made


# ------------------------------------------------------------------------- flags
@flag(code="NO_SESSION_28D", level="coachee", visible_to={"coach", "partner"})
def no_session_28d(ctx: RuleContext, coachee_id: str) -> Optional[FlagHit]:
    dates = [d for d in ctx.store.session_dates(coachee_id) if d <= ctx.as_of]
    if not dates:
        return FlagHit("No session on record", {"last_session": None, "days_since": None})
    last = max(dates)
    days = (ctx.as_of - last).days
    if days > NO_SESSION_DAYS:
        return FlagHit(
            f"Last session {last.isoformat()}, {days} days before {ctx.as_of.isoformat()} (limit {NO_SESSION_DAYS})",
            {"last_session": last.isoformat(), "days_since": days, "limit_days": NO_SESSION_DAYS})
    return None


@flag(code="NO_RATING_CHANGE_3", level="coachee", visible_to={"coach", "partner"})
def no_rating_change_3(ctx: RuleContext, coachee_id: str) -> Optional[FlagHit]:
    flat: Dict[str, List[int]] = {}
    for goal in ctx.store.goals(coachee_id=coachee_id):
        ratings = [p.rating for p in valid_ratings(ctx, goal.goal_id)]
        if len(ratings) >= 3 and len(set(ratings[-3:])) == 1:
            flat[goal.goal_id] = ratings[-3:]
    if not flat:
        return None
    return FlagHit("Same rating in the last 3 sessions for " + ", ".join(sorted(flat)),
                   {"goal_ids": sorted(flat), "last_three": flat})


@flag(code="LOW_COMMITMENTS", level="coachee", visible_to={"coach", "partner"})
def low_commitments(ctx: RuleContext, coachee_id: str) -> Optional[FlagHit]:
    kept, made = commitment_totals(ctx, coachee_id)
    if made > 0 and kept * LOW_COMMITMENT_RATIO_DEN < made * LOW_COMMITMENT_RATIO_NUM:
        return FlagHit(f"Kept {kept} of {made} commitments ({100 * kept / made:.0f}%), below 50%",
                       {"kept": kept, "made": made, "ratio": round(kept / made, 4)})
    return None


@flag(code="ESCALATION", level="coachee", visible_to={"coach"}, severity="alert")
def escalation(ctx: RuleContext, coachee_id: str) -> Optional[FlagHit]:
    ids = [s.session_id for s in ctx.store.escalation_rows(coachee_id)
           if s.escalation == "Y" and s.session_date <= ctx.as_of]
    if not ids:
        return None
    coachee = ctx.store.coachee(coachee_id)
    return FlagHit("Refer under the wellbeing protocol",
                   {"session_ids": ids, "coach_id": coachee.coach_id if coachee else None})


@flag(code="OVER_CASELOAD", level="coach", visible_to={"coach", "partner"})
def over_caseload(ctx: RuleContext, coach_id: str) -> Optional[FlagHit]:
    coach = next((c for c in ctx.store.coaches() if c.coach_id == coach_id), None)
    if coach is None:
        return None
    active = caseload_counts(ctx).get(coach_id, 0)
    if active > coach.max_active_coachees:
        return FlagHit(f"{active} active coachees against a maximum of {coach.max_active_coachees}",
                       {"active": active, "max": coach.max_active_coachees})
    return None


def evaluate_all(ctx: RuleContext) -> List[FlagResult]:
    return REGISTRY.evaluate(ctx)
