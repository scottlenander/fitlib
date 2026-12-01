"""Goals: how this week's or month's riding compares with a target, and how often it was met.

Amounts come from the same weekly and monthly totals as Trends (``trends.volume``): weeks
start on Monday and rides fall on their local date.
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date

from fitlib.analysis.trends import VolumeBucket, period_start, volume
from fitlib.models import Goal, GoalMeasure, Period
from fitlib.store.interfaces import CatalogStore

# How many past periods each goal shows, met or not.
HISTORY_PERIODS = 12

_PERIODS = list(Period)
_MEASURES = list(GoalMeasure)


@dataclass(frozen=True)
class PeriodResult:
    """One finished week or month against a goal.

    Attributes:
        start: Its first day.
        amount: How much was ridden, in the goal's unit.
        met: Whether the amount reached the target.
    """

    start: date
    amount: float
    met: bool


@dataclass(frozen=True)
class GoalProgress:
    """A goal, this period's amount so far, and its record since it started.

    Attributes:
        goal: The goal.
        start: The first day of the current week or month.
        amount: How much has been ridden this period so far.
        met: Whether this period's target is already reached.
        history: Up to ``HISTORY_PERIODS`` finished periods since the goal started, oldest
            first.
        streak: Periods met in a row up to now: the current one counts once it's met.
    """

    goal: Goal
    start: date
    amount: float
    met: bool
    history: list[PeriodResult]
    streak: int


def amount(bucket: VolumeBucket, measure: GoalMeasure) -> float:
    """Pick what a goal counts out of a week's or month's totals.

    Args:
        bucket: The totals.
        measure: What the goal counts.

    Returns:
        Seconds, metres, TSS or rides.
    """
    match measure:
        case GoalMeasure.TIME:
            return float(bucket.moving_s)
        case GoalMeasure.DISTANCE:
            return bucket.distance_m
        case GoalMeasure.CLIMBING:
            return bucket.ascent_m
        case GoalMeasure.TSS:
            return bucket.tss
        case GoalMeasure.RIDES:
            return float(bucket.rides)


def streak(finished: Iterable[bool], current_met: bool) -> int:
    """Count the periods met in a row, ending now.

    Args:
        finished: Whether each finished period was met, oldest first.
        current_met: Whether the current period is already met.

    Returns:
        The finished periods met in a row at the end, plus 1 if the current one is met.
    """
    count = 0
    for met in reversed(list(finished)):
        if not met:
            break
        count += 1
    return count + (1 if current_met else 0)


def sort_key(goal: Goal) -> tuple[int, int]:
    """Order goals: weekly before monthly, then by measure.

    Args:
        goal: A goal.

    Returns:
        A key for ``sorted``.
    """
    return _PERIODS.index(goal.period), _MEASURES.index(goal.measure)


def goal_progress(catalog: CatalogStore, goals: Iterable[Goal], today: date) -> list[GoalProgress]:
    """Work out each goal's progress this period and its record since it started.

    Args:
        catalog: The library's catalog.
        goals: The goals.
        today: The rider's local date.

    Returns:
        One entry per goal, weekly first, then by measure.
    """
    ordered = sorted(goals, key=sort_key)
    buckets: dict[Period, dict[date, VolumeBucket]] = {}
    for period in {g.period for g in ordered}:
        since = min(g.since for g in ordered if g.period == period)
        since = min(since, period_start(today, period))
        buckets[period] = {b.start: b for b in volume(catalog, period, since, today)}

    progress = []
    for goal in ordered:
        current = period_start(today, goal.period)
        by_start = buckets[goal.period]
        so_far = amount(by_start[current], goal.measure)
        finished = []
        for start, bucket in sorted(by_start.items()):
            if goal.since <= start < current:
                value = amount(bucket, goal.measure)
                finished.append(PeriodResult(start, value, value >= goal.target))
        met = so_far >= goal.target
        progress.append(
            GoalProgress(
                goal=goal,
                start=current,
                amount=so_far,
                met=met,
                history=finished[-HISTORY_PERIODS:],
                streak=streak((r.met for r in finished), met),
            )
        )
    return progress
