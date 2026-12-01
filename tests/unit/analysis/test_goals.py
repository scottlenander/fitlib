"""Goals: this period's amount, past periods met or not, and the streak."""

from __future__ import annotations

from datetime import UTC, date, datetime, timedelta

import pytest

from fitlib.analysis import goals, trends
from fitlib.models import Goal, GoalMeasure, Period, Ride
from fitlib.store.memory import MemoryCatalog
from tests.unit.factories import make_ride

CEST = 2 * 3600
# Wednesday; its week starts on Monday 18 Aug.
TODAY = date(2025, 8, 20)
MONDAY = date(2025, 8, 18)


def add(catalog: MemoryCatalog, when: datetime, **summary) -> Ride:
    """Add a ride starting at a UTC time, ridden on CEST by default.

    Args:
        catalog: The catalog.
        when: Its start (UTC).
        **summary: ``RideSummary`` fields to change.

    Returns:
        The ride.
    """
    summary.setdefault("utc_offset_s", CEST)
    ride = make_ride(start=when, **summary)
    catalog.add_ride(ride)
    return ride


def utc(day: date, hour: int = 8) -> datetime:
    """A UTC time on a day.

    Args:
        day: The day.
        hour: The hour.

    Returns:
        The time.
    """
    return datetime(day.year, day.month, day.day, hour, tzinfo=UTC)


def weekly(measure: GoalMeasure, target: float, since: date = date(2025, 1, 6)) -> Goal:
    """A weekly goal.

    Args:
        measure: What it counts.
        target: Its target.
        since: The Monday it started.

    Returns:
        The goal.
    """
    return Goal(Period.WEEK, measure, target, since)


def test_amounts_match_the_weeks_totals():
    """Each measure's amount this week is that week's total in Trends.

    Given: two rides this week (1 h, 30 km, 300 m; 30 min, 15 km, 100 m) and one last week.
    Expect: time, distance, climbing, rides and TSS equal this week's volume bucket.
    """
    catalog = MemoryCatalog()
    add(catalog, utc(MONDAY), moving_s=3600, distance_m=30_000.0, ascent_m=300.0)
    add(catalog, utc(TODAY), moving_s=1800, distance_m=15_000.0, ascent_m=100.0)
    add(catalog, utc(MONDAY - timedelta(days=3)), moving_s=7200, distance_m=60_000.0)
    [bucket] = trends.volume(catalog, Period.WEEK, MONDAY, TODAY)

    found = goals.goal_progress(catalog, [weekly(m, 1) for m in GoalMeasure], TODAY)

    by_measure = {p.goal.measure: p.amount for p in found}
    assert by_measure == {
        GoalMeasure.TIME: 5400,
        GoalMeasure.DISTANCE: 45_000.0,
        GoalMeasure.CLIMBING: 400.0,
        GoalMeasure.TSS: bucket.tss,
        GoalMeasure.RIDES: 2,
    }
    assert all(p.start == MONDAY for p in found)


def test_a_ride_late_on_sunday_in_utc_counts_on_its_local_monday():
    """Rides fall on their local date, so a ride at 23:00 UTC on Sunday is Monday's in CEST.

    Given: a ride starting Sun 17 Aug 23:00 UTC (Mon 01:00 CEST).
    Expect: counted this week (from Mon 18 Aug), not last week.
    """
    catalog = MemoryCatalog()
    add(catalog, utc(MONDAY - timedelta(days=1), hour=23))

    [progress] = goals.goal_progress(catalog, [weekly(GoalMeasure.RIDES, 1)], TODAY)

    assert progress.amount == 1
    assert progress.met
    assert progress.history[-1].amount == 0, "last week should have no ride"


def test_monthly_goal_across_a_month_end():
    """A monthly goal counts calendar months; a ride on 31 Aug belongs to August.

    Given: a monthly 50 km goal since 1 Jul; 60 km on 31 Aug, 20 km on 1 Sep; today 2 Sep.
    Expect: September so far 20 km, not met; history July (0, missed) and August (60, met);
    a streak of 1.
    """
    catalog = MemoryCatalog()
    add(catalog, utc(date(2025, 8, 31)), distance_m=60_000.0)
    add(catalog, utc(date(2025, 9, 1)), distance_m=20_000.0)
    goal = Goal(Period.MONTH, GoalMeasure.DISTANCE, 50_000.0, date(2025, 7, 1))

    [progress] = goals.goal_progress(catalog, [goal], date(2025, 9, 2))

    assert (progress.start, progress.amount, progress.met) == (date(2025, 9, 1), 20_000.0, False)
    assert [(r.start, r.amount, r.met) for r in progress.history] == [
        (date(2025, 7, 1), 0.0, False),
        (date(2025, 8, 1), 60_000.0, True),
    ]
    assert progress.streak == 1


@pytest.mark.parametrize(
    ("finished", "current", "expected"),
    [
        ([], False, 0),
        ([], True, 1),
        ([True, False, True, True], False, 2),
        ([True, False, True, True], True, 3),
        ([True, True, False], True, 1),
        ([True, True, False], False, 0),
    ],
)
def test_streak(finished: list[bool], current: bool, expected: int):
    """Periods met in a row, ending now; the current one counts only once it's met.

    Given: past periods met or not, and the current one.
    Expect: the run of met periods at the end, plus the current one if met.
    """
    assert goals.streak(finished, current) == expected


def test_periods_before_the_goal_started_are_left_out():
    """A goal judges only the periods since it was set.

    Given: rides in every week of July and August; a weekly goal set on Mon 11 Aug.
    Expect: history is only the week of 11 Aug.
    """
    catalog = MemoryCatalog()
    day = date(2025, 7, 1)
    while day <= TODAY:
        add(catalog, utc(day))
        day += timedelta(days=7)

    [progress] = goals.goal_progress(
        catalog, [weekly(GoalMeasure.RIDES, 1, since=date(2025, 8, 11))], TODAY
    )

    assert [r.start for r in progress.history] == [date(2025, 8, 11)]


def test_history_keeps_the_last_twelve_periods_but_the_streak_counts_them_all():
    """History shows 12 periods; a longer streak is still counted in full.

    Given: a ride every week for 20 weeks; a weekly 1-ride goal since the first of them.
    Expect: 12 history entries ending last week, all met; a streak of 21 (this week met too).
    """
    catalog = MemoryCatalog()
    first = MONDAY - timedelta(weeks=20)
    for week in range(21):
        add(catalog, utc(first + timedelta(weeks=week, days=1)))

    [progress] = goals.goal_progress(catalog, [weekly(GoalMeasure.RIDES, 1, first)], TODAY)

    assert len(progress.history) == goals.HISTORY_PERIODS
    assert progress.history[-1].start == MONDAY - timedelta(weeks=1)
    assert all(r.met for r in progress.history)
    assert progress.streak == 21


def test_goals_in_order_weekly_first():
    """Goals come back weekly first, then by measure, whatever order they were given in.

    Given: a monthly distance, a weekly rides and a weekly time goal.
    Expect: weekly time, weekly rides, monthly distance.
    """
    given = [
        Goal(Period.MONTH, GoalMeasure.DISTANCE, 1, date(2025, 8, 1)),
        weekly(GoalMeasure.RIDES, 1),
        weekly(GoalMeasure.TIME, 1),
    ]

    found = goals.goal_progress(MemoryCatalog(), given, TODAY)

    assert [(p.goal.period, p.goal.measure) for p in found] == [
        (Period.WEEK, GoalMeasure.TIME),
        (Period.WEEK, GoalMeasure.RIDES),
        (Period.MONTH, GoalMeasure.DISTANCE),
    ]
