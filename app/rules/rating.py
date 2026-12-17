"""Rating, trend and GAS rules. Pure functions of the clean store and the as-of date.

D1  latest rating = most recent session with a valid rating dated on or before as-of;
    same-day ties go to the higher session_id.
D11 trend = latest valid rating minus the previous valid rating; "n/a" with fewer than
    2 valid ratings. The baseline is not used.
R6  coachee GAS = sum of latest ratings / number of rated goals (equal weights).
    The share at or above 0 compares the integer sum, not a rounded mean.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from fractions import Fraction
from typing import List, Optional, Sequence, Tuple

from app.context import RuleContext


@dataclass(frozen=True)
class RatingPoint:
    session_date: date
    session_id: str
    rating: int


@dataclass(frozen=True)
class Trend:
    goal_id: str
    baseline: Optional[int]
    history: Tuple[int, ...]  # valid ratings in order, for the "rating history" chart
    delta: Optional[int]  # latest minus previous; None means "n/a"

    @property
    def label(self) -> str:
        if self.delta is None:
            return "n/a"
        return f"{self.delta:+d}" if self.delta else "0"

    @property
    def direction(self) -> Optional[str]:
        if self.delta is None:
            return None
        return "up" if self.delta > 0 else "down" if self.delta < 0 else "flat"


@dataclass(frozen=True)
class Gas:
    coachee_id: str
    total: int  # sum of latest ratings
    n_goals: int  # goals that have at least one valid rating
    goal_ids: Tuple[str, ...]

    @property
    def mean(self) -> Optional[Fraction]:
        return Fraction(self.total, self.n_goals) if self.n_goals else None

    @property
    def at_or_above_zero(self) -> Optional[bool]:
        return None if not self.n_goals else self.total >= 0


@dataclass(frozen=True)
class Share:
    numerator: int
    denominator: int

    @property
    def pct(self) -> Optional[float]:
        return None if self.denominator == 0 else 100.0 * self.numerator / self.denominator


def valid_ratings(ctx: RuleContext, goal_id: str) -> List[RatingPoint]:
    points = [
        RatingPoint(s.session_date, s.session_id, s.gas_rating)
        for s in ctx.store.rating_rows(goal_id=goal_id)  # rating columns only
        if s.rating_valid and s.gas_rating is not None and s.session_date <= ctx.as_of
    ]
    return sorted(points, key=lambda p: (p.session_date, p.session_id))


def latest_rating(ctx: RuleContext, goal_id: str) -> Optional[int]:
    points = valid_ratings(ctx, goal_id)
    return points[-1].rating if points else None


def goal_trend(ctx: RuleContext, goal_id: str) -> Trend:
    goal = ctx.store.goal(goal_id)
    baseline = goal.baseline_rating if goal else None
    ratings = tuple(p.rating for p in valid_ratings(ctx, goal_id))
    delta = ratings[-1] - ratings[-2] if len(ratings) >= 2 else None
    return Trend(goal_id=goal_id, baseline=baseline, history=ratings, delta=delta)


def coachee_gas(ctx: RuleContext, coachee_id: str) -> Gas:
    total, ids = 0, []
    for goal in ctx.store.goals(coachee_id=coachee_id):
        rating = latest_rating(ctx, goal.goal_id)
        if rating is not None:
            total += rating
            ids.append(goal.goal_id)
    return Gas(coachee_id=coachee_id, total=total, n_goals=len(ids), goal_ids=tuple(ids))


def share_at_or_above_zero(ctx: RuleContext, coachee_ids: Optional[Sequence[str]] = None) -> Share:
    """Coachees with GAS >= 0 over coachees that have a GAS. Compares the integer sum."""
    if coachee_ids is None:
        coachee_ids = [c.coachee_id for c in ctx.store.coachees()]
    gases = [coachee_gas(ctx, cid) for cid in coachee_ids]
    rated = [g for g in gases if g.n_goals > 0]
    return Share(numerator=sum(1 for g in rated if g.total >= 0), denominator=len(rated))
