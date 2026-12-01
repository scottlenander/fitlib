"""Goal services: setting, replacing, removing and measuring goals."""

from __future__ import annotations

from datetime import date

import pytest

from fitlib.models import GoalMeasure, Period
from fitlib.services import goals
from fitlib.services.errors import BadTarget, GoalNotFound
from fitlib.store.settings import GOALS
from tests.unit.conftest import ImportedLibrary

# A Wednesday in the fixture rides' month: the week from Mon 18 Aug.
TODAY = date(2025, 8, 20)


def test_set_goal_starts_this_period(imported: ImportedLibrary):
    """A new goal starts from the first day of the current week or month.

    Given: a weekly time goal and a monthly distance goal set on Wed 20 Aug.
    Expect: they start on Mon 18 Aug and 1 Aug, and are stored.
    """
    week = goals.set_goal(imported.stores, Period.WEEK, GoalMeasure.TIME, 3600, TODAY)
    month = goals.set_goal(imported.stores, Period.MONTH, GoalMeasure.DISTANCE, 1000, TODAY)

    assert (week.since, month.since) == (date(2025, 8, 18), date(2025, 8, 1))
    assert GOALS.get(imported.catalog) == [week, month]


def test_setting_again_replaces_and_restarts(imported: ImportedLibrary):
    """Setting a goal for the same period and measure replaces it, from the current period.

    Given: a weekly rides goal of 2 set on 4 Aug, then 3 set on 20 Aug.
    Expect: one weekly rides goal, of 3, from Mon 18 Aug.
    """
    goals.set_goal(imported.stores, Period.WEEK, GoalMeasure.RIDES, 2, date(2025, 8, 4))
    goals.set_goal(imported.stores, Period.WEEK, GoalMeasure.RIDES, 3, TODAY)

    [goal] = GOALS.get(imported.catalog) or []
    assert (goal.target, goal.since) == (3, date(2025, 8, 18))


@pytest.mark.parametrize("target", [0, -1, 7 * 24 * 3600 + 1])
def test_bad_targets_are_refused(imported: ImportedLibrary, target: float):
    """A target must be above 0 and possible in the period.

    Given: a weekly time target of 0, below 0, or longer than a week.
    Expect: ``BadTarget``, naming the limit in seconds; nothing stored.
    """
    with pytest.raises(BadTarget, match="at most 604800 seconds"):
        goals.set_goal(imported.stores, Period.WEEK, GoalMeasure.TIME, target, TODAY)

    assert GOALS.get(imported.catalog) is None


def test_remove_goal(imported: ImportedLibrary):
    """Removing a goal leaves the others; removing one that isn't there is refused.

    Given: weekly time and rides goals; the time goal removed, then removed again.
    Expect: only the rides goal left; then ``GoalNotFound``.
    """
    goals.set_goal(imported.stores, Period.WEEK, GoalMeasure.TIME, 3600, TODAY)
    goals.set_goal(imported.stores, Period.WEEK, GoalMeasure.RIDES, 2, TODAY)

    goals.remove_goal(imported.stores, Period.WEEK, GoalMeasure.TIME)

    assert [g.measure for g in GOALS.get(imported.catalog) or []] == [GoalMeasure.RIDES]
    with pytest.raises(GoalNotFound, match="no weekly time goal"):
        goals.remove_goal(imported.stores, Period.WEEK, GoalMeasure.TIME)


def test_goals_today(imported: ImportedLibrary):
    """Goals are measured against the library's rides.

    Given: the fixture rides (one, on 19 Aug, in the week from Mon 18 Aug) and a weekly
    rides goal of 1 set on 20 Aug; no goals at all first.
    Expect: no progress without goals; then 1 ride this week (19 Aug), met.
    """
    assert goals.goals_today(imported.stores, TODAY) == []

    goals.set_goal(imported.stores, Period.WEEK, GoalMeasure.RIDES, 1, TODAY)
    [progress] = goals.goals_today(imported.stores, TODAY)

    assert (progress.amount, progress.met, progress.streak) == (1, True, 1)
