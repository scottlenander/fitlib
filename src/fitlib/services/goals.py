"""Goals: weekly and monthly targets, set, removed and measured."""

from __future__ import annotations

from datetime import date

from fitlib.analysis.goals import GoalProgress, goal_progress, sort_key
from fitlib.analysis.trends import period_start
from fitlib.models import Goal, GoalMeasure, Period
from fitlib.services.errors import BadTarget, GoalNotFound
from fitlib.store.factory import Stores
from fitlib.store.settings import GOALS

__all__ = ["MAX_TARGETS", "GoalProgress", "goals_today", "remove_goal", "set_goal"]

_DAY_S = 24 * 3600
# The largest target for each measure, per period: more than anyone rides, to catch typos
# (moving time can't be longer than the period).
MAX_TARGETS: dict[Period, dict[GoalMeasure, float]] = {
    Period.WEEK: {
        GoalMeasure.TIME: 7 * _DAY_S,
        GoalMeasure.DISTANCE: 10_000_000.0,
        GoalMeasure.CLIMBING: 200_000.0,
        GoalMeasure.TSS: 10_000.0,
        GoalMeasure.RIDES: 100,
    },
    Period.MONTH: {
        GoalMeasure.TIME: 31 * _DAY_S,
        GoalMeasure.DISTANCE: 40_000_000.0,
        GoalMeasure.CLIMBING: 800_000.0,
        GoalMeasure.TSS: 40_000.0,
        GoalMeasure.RIDES: 400,
    },
}


def goals_today(stores: Stores, today: date | None = None) -> list[GoalProgress]:
    """Measure every goal for the current week or month.

    Args:
        stores: The library's stores.
        today: The rider's local date; this computer's date if not given.

    Returns:
        Each goal's progress, weekly first, then by measure; empty without goals.
    """
    goals = GOALS.get(stores.catalog) or []
    return goal_progress(stores.catalog, goals, today or date.today())


def set_goal(
    stores: Stores,
    period: Period,
    measure: GoalMeasure,
    target: float,
    today: date | None = None,
) -> Goal:
    """Set a goal, replacing any for the same period and measure.

    The goal starts from the current week or month, so earlier periods are never judged
    against it, and changing a target starts it again.

    Args:
        stores: The library's stores.
        period: Week or month.
        measure: What it counts.
        target: The amount, in seconds, metres, TSS or rides.
        today: The rider's local date; this computer's date if not given.

    Returns:
        The goal as stored.

    Raises:
        BadTarget: The target is 0 or less, or larger than ``MAX_TARGETS`` allows.
    """
    most = MAX_TARGETS[period][measure]
    if not 0 < target <= most:
        raise BadTarget(measure.value, most)
    day = today or date.today()
    goal = Goal(period, measure, target, period_start(day, period))
    kept = [
        g for g in GOALS.get(stores.catalog) or [] if (g.period, g.measure) != (period, measure)
    ]
    GOALS.set(stores.catalog, sorted([*kept, goal], key=sort_key))
    return goal


def remove_goal(stores: Stores, period: Period, measure: GoalMeasure) -> None:
    """Remove a goal.

    Args:
        stores: The library's stores.
        period: Week or month.
        measure: What it counts.

    Raises:
        GoalNotFound: There's no such goal.
    """
    goals = GOALS.get(stores.catalog) or []
    kept = [g for g in goals if (g.period, g.measure) != (period, measure)]
    if len(kept) == len(goals):
        raise GoalNotFound(period.value, measure.value)
    GOALS.set(stores.catalog, kept)
