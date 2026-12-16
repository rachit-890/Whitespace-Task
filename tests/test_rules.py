"""T2: rating, trend, GAS and flag rules. Golden values come from the oracle (tests/golden.py)."""
from collections import Counter
from datetime import date
from fractions import Fraction

import pytest

import golden
import helpers
from helpers import coachee_row, coach_row, goal_row, session_row
from app.rules import flags as flags_module
from app.rules.flags import FlagHit, REGISTRY, caseload_counts, evaluate_all
from app.rules.rating import (
    coachee_gas, goal_trend, latest_rating, share_at_or_above_zero, valid_ratings,
)


# ------------------------------------------------------------------ golden values
def test_included_sessions_243(store):
    assert len(store.sessions()) == 243


def test_gas_per_coachee_matches_oracle(ctx, store):
    got = {c.coachee_id: round(float(coachee_gas(ctx, c.coachee_id).mean), 2) for c in store.coachees()}
    assert got == golden.COACHEE_GAS_2DP


def test_gas_formula_is_sum_over_rated_goals(ctx):
    gas = coachee_gas(ctx, "CE03")  # three goals, one with a missing baseline
    assert (gas.total, gas.n_goals) == (5, 3)
    assert gas.mean == Fraction(5, 3)


def test_mean_of_coachee_gas_and_share(ctx, store):
    means = [coachee_gas(ctx, c.coachee_id).mean for c in store.coachees()]
    assert len(means) == 21
    assert round(float(sum(means) / len(means)), 4) == golden.MEAN_OF_COACHEE_GAS_4DP
    share = share_at_or_above_zero(ctx)
    assert (share.numerator, share.denominator) == golden.SHARE_AT_OR_ABOVE_ZERO
    assert share.pct == 100.0


def test_latest_rating_distribution(ctx, store):
    latest = [latest_rating(ctx, g.goal_id) for g in store.goals()]
    assert len(latest) == 49 and None not in latest
    assert dict(Counter(latest)) == golden.LATEST_DISTRIBUTION


@pytest.mark.parametrize("goal_id", sorted(golden.GOAL_LATEST))
def test_goal_latest_and_history(ctx, goal_id):
    assert latest_rating(ctx, goal_id) == golden.GOAL_LATEST[goal_id]
    assert [p.rating for p in valid_ratings(ctx, goal_id)] == golden.GOAL_HISTORY[goal_id]


@pytest.mark.parametrize("goal_id", sorted(golden.GOAL_TREND))
def test_trend_latest_minus_previous(ctx, goal_id):
    trend = goal_trend(ctx, goal_id)
    assert trend.delta == golden.GOAL_TREND[goal_id]
    assert trend.label == ("+1" if trend.delta == 1 else "0")


def test_trend_ignores_excluded_ratings(ctx):
    # S0023 (3), S0058 (blank) and S0125 (future) must not change any trend or history
    assert 3 not in goal_trend(ctx, "G005").history
    assert goal_trend(ctx, "G012").history == (-2, -1, 0, 0)  # 4 values, blank one gone
    assert goal_trend(ctx, "G025").history == (0, 0, 1, 1)  # future 2 gone


def test_flags_exactly_as_oracle(ctx):
    got = {}
    for f in evaluate_all(ctx):
        got.setdefault(f.code, set()).add(f.subject_id)
    assert got == golden.FLAGS


def test_caseloads(ctx):
    assert caseload_counts(ctx) == golden.CASELOADS


# ------------------------------------------------------- fixtures for rule edge cases
def build(tmp_path, sessions, goals=None, coachees=None, coaches=None):
    folder = helpers.write_fixture(tmp_path / "fx", coaches=coaches, coachees=coachees, goals=goals, sessions=sessions)
    ctx, clean = helpers.context_from(folder)
    return ctx


def test_trend_is_na_with_fewer_than_two_valid_ratings(tmp_path):
    goals = [goal_row(goal_id="G001", baseline_rating="-1"), goal_row(goal_id="G002", baseline_rating="-2")]
    sessions = [
        session_row(session_id="S1", goal_id="G001", gas_rating="1", session_date="2026-09-01"),
        session_row(session_id="S2", goal_id="G002", gas_rating="", session_date="2026-09-01"),
        session_row(session_id="S3", goal_id="G002", gas_rating="5", session_date="2026-09-08"),
    ]
    ctx = build(tmp_path, sessions, goals=goals)
    one = goal_trend(ctx, "G001")  # one valid rating, and a baseline exists: still n/a
    assert one.delta is None and one.label == "n/a" and one.direction is None and one.baseline == -1
    none = goal_trend(ctx, "G002")  # zero valid ratings
    assert none.delta is None and none.label == "n/a" and none.history == ()
    assert latest_rating(ctx, "G002") is None


def test_trend_up_down_flat(tmp_path):
    goals = [goal_row(goal_id="G001"), goal_row(goal_id="G002"), goal_row(goal_id="G003")]
    sessions = []
    for gid, ratings in (("G001", [0, 2]), ("G002", [1, -1]), ("G003", [1, 1])):
        for n, r in enumerate(ratings):
            sessions.append(session_row(session_id=f"{gid}-{n}", goal_id=gid, gas_rating=str(r),
                                        session_date=f"2026-09-{1 + 7 * n:02d}"))
    ctx = build(tmp_path, sessions, goals=goals)
    assert [(goal_trend(ctx, g).label, goal_trend(ctx, g).direction) for g in ("G001", "G002", "G003")] == [
        ("+2", "up"), ("-2", "down"), ("0", "flat")]


def test_coachee_without_rated_goal_has_no_gas_and_is_outside_denominator(tmp_path):
    coachees = [coachee_row(coachee_id="CE01"), coachee_row(coachee_id="CE02")]
    goals = [goal_row(goal_id="G001", coachee_id="CE01"), goal_row(goal_id="G002", coachee_id="CE02")]
    sessions = [session_row(session_id="S1", goal_id="G001", coachee_id="CE01", gas_rating="-1")]
    ctx = build(tmp_path, sessions, goals=goals, coachees=coachees)
    assert coachee_gas(ctx, "CE02").mean is None and coachee_gas(ctx, "CE02").at_or_above_zero is None
    share = share_at_or_above_zero(ctx)
    assert (share.numerator, share.denominator) == (0, 1)  # CE01 is -1; CE02 not counted


def test_share_compares_integer_sum_not_rounded_mean(tmp_path):
    # three goals: 0, 0, -1 -> mean -0.33 rounds to -0.3, still below 0; and 1, 0, 0 -> +0.33 above 0
    coachees = [coachee_row(coachee_id="CE01"), coachee_row(coachee_id="CE02")]
    goals = [goal_row(goal_id=f"G0{i}{j}", coachee_id=f"CE0{i}") for i in (1, 2) for j in (1, 2, 3)]
    ratings = {"G011": 0, "G012": 0, "G013": -1, "G021": 1, "G022": 0, "G023": 0}
    sessions = [session_row(session_id=f"S{g}", goal_id=g, coachee_id=f"CE0{g[2]}", gas_rating=str(r))
                for g, r in ratings.items()]
    ctx = build(tmp_path, sessions, goals=goals, coachees=coachees)
    assert coachee_gas(ctx, "CE01").total == -1 and coachee_gas(ctx, "CE02").total == 1
    share = share_at_or_above_zero(ctx)
    assert (share.numerator, share.denominator) == (1, 2)


def test_latest_rating_same_day_tie_goes_to_higher_session_id(tmp_path):
    sessions = [
        session_row(session_id="S2", gas_rating="2", session_date="2026-09-01"),
        session_row(session_id="S1", gas_rating="-1", session_date="2026-09-01"),
    ]
    ctx = build(tmp_path, sessions)
    assert latest_rating(ctx, "G001") == 2


# ------------------------------------------------------------------- flag boundaries
def one_coachee_sessions(dates, **common):
    return [session_row(session_id=f"S{n}", session_date=d, **common) for n, d in enumerate(dates)]


def codes(ctx):
    return {(f.code, f.subject_id) for f in evaluate_all(ctx)}


def test_no_session_28d_boundary(tmp_path):
    # as-of 2026-12-10: 2026-11-12 is exactly 28 days (no flag), 2026-11-11 is 29 days (flag)
    ctx28 = build(tmp_path / "a", one_coachee_sessions(["2026-11-12"]))
    ctx29 = build(tmp_path / "b", one_coachee_sessions(["2026-11-11"]))
    assert ("NO_SESSION_28D", "CE01") not in codes(ctx28)
    assert ("NO_SESSION_28D", "CE01") in codes(ctx29)


def test_no_session_at_all_is_flagged(tmp_path):
    ctx = build(tmp_path, [])
    (hit,) = [f for f in evaluate_all(ctx) if f.code == "NO_SESSION_28D"]
    assert hit.facts["last_session"] is None


def test_low_commitments_boundary(tmp_path):
    exactly_half = one_coachee_sessions(["2026-12-01"], commitments_made="6", commitments_kept="3")
    below_half = one_coachee_sessions(["2026-12-01"], commitments_made="6", commitments_kept="2")
    assert ("LOW_COMMITMENTS", "CE01") not in codes(build(tmp_path / "a", exactly_half))
    assert ("LOW_COMMITMENTS", "CE01") in codes(build(tmp_path / "b", below_half))


def test_low_commitments_ignores_zero_made(tmp_path):
    ctx = build(tmp_path, one_coachee_sessions(["2026-12-01"], commitments_made="0", commitments_kept="0"))
    assert ("LOW_COMMITMENTS", "CE01") not in codes(ctx)


def test_no_rating_change_needs_three_equal_valid_ratings(tmp_path):
    two = [session_row(session_id=f"S{n}", session_date=d, gas_rating="1") for n, d in enumerate(["2026-11-20", "2026-12-01"])]
    three = two + [session_row(session_id="S9", session_date="2026-12-05", gas_rating="1")]
    changed = two + [session_row(session_id="S9", session_date="2026-12-05", gas_rating="2")]
    assert ("NO_RATING_CHANGE_3", "CE01") not in codes(build(tmp_path / "a", two))
    assert ("NO_RATING_CHANGE_3", "CE01") in codes(build(tmp_path / "b", three))
    assert ("NO_RATING_CHANGE_3", "CE01") not in codes(build(tmp_path / "c", changed))


def test_escalation_flag_and_visibility(tmp_path):
    ctx = build(tmp_path, one_coachee_sessions(["2026-12-01"], escalation_flag="yes"))
    (hit,) = [f for f in evaluate_all(ctx) if f.code == "ESCALATION"]
    assert hit.reason == "Refer under the wellbeing protocol" and hit.visible_to == frozenset({"coach"})
    # only the coach may ever see this flag; every other flag may be seen by the partner too
    for spec in REGISTRY.specs():
        assert ("partner" in spec.visible_to) == (spec.code != "ESCALATION")
        assert "sponsor" not in spec.visible_to and "coachee" not in spec.visible_to


def test_over_caseload_counts_only_active_coachees(tmp_path):
    coaches = [coach_row(coach_id="C01", max_active_coachees="1")]
    coachees = [
        coachee_row(coachee_id="CE01"),
        coachee_row(coachee_id="CE02"),  # active
        coachee_row(coachee_id="CE03", engagement_start="2026-01-01", engagement_end="2026-12-09"),  # ended
        coachee_row(coachee_id="CE04", engagement_start="2026-12-11", engagement_end="2027-03-01"),  # not started
    ]
    ctx = build(tmp_path, [], goals=[], coachees=coachees, coaches=coaches)
    assert caseload_counts(ctx) == {"C01": 2}
    (hit,) = [f for f in evaluate_all(ctx) if f.code == "OVER_CASELOAD"]
    assert hit.facts == {"active": 2, "max": 1}


def test_active_window_is_inclusive(tmp_path):
    coachees = [coachee_row(coachee_id="CE01", engagement_start="2026-12-10", engagement_end="2026-12-10")]
    ctx = build(tmp_path, [], goals=[], coachees=coachees)
    assert caseload_counts(ctx) == {"C01": 1}


# ----------------------------------------------------------- one-function flag change
def test_flag_registry_adding_a_flag_is_one_function(ctx):
    registry = REGISTRY.copy()

    @registry.flag(code="NO_SPONSOR_CHECKIN_3", level="coachee", visible_to={"coach"})
    def no_sponsor_checkin_3(c, coachee_id):
        last = [s.sponsor_checkin for s in c.store.sessions(coachee_id=coachee_id)][-3:]
        return FlagHit("No sponsor check-in in the last 3 sessions", {"last_three": last}) if last and set(last) == {"N"} else None

    base = {(f.code, f.subject_id) for f in REGISTRY.evaluate(ctx)}
    extended = registry.evaluate(ctx)
    assert {(f.code, f.subject_id) for f in extended} >= base
    assert any(f.code == "NO_SPONSOR_CHECKIN_3" for f in registry.specs()) is True
    assert "NO_SPONSOR_CHECKIN_3" not in {s.code for s in REGISTRY.specs()}  # global registry untouched
    with pytest.raises(ValueError):
        registry.flag(code="NO_SESSION_28D", level="coachee", visible_to={"coach"})(lambda c, i: None)


def test_every_registered_flag_has_code_level_and_visibility():
    specs = REGISTRY.specs()
    assert [s.code for s in specs] == ["NO_SESSION_28D", "NO_RATING_CHANGE_3", "LOW_COMMITMENTS", "ESCALATION", "OVER_CASELOAD"]
    for s in specs:
        assert s.level in ("coachee", "coach") and s.visible_to <= {"coach", "partner"}
