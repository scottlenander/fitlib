"""``fitlib goals``."""

from __future__ import annotations

from pathlib import Path

import pytest

from fitlib.cli import EXIT_ERROR
from fitlib.cli.goals import parse_target
from fitlib.models import GoalMeasure, Units
from tests.cli.conftest import run


@pytest.mark.parametrize(
    ("measure", "text", "units", "expected"),
    [
        ("time", "8h", "imperial", 8 * 3600),
        ("time", "90m", "imperial", 90 * 60),
        ("time", "1h30m", "imperial", 90 * 60),
        ("time", "1.5", "imperial", 90 * 60),
        ("distance", "100", "imperial", 160_934.4),
        ("distance", "100", "metric", 100_000),
        ("climbing", "3280.84", "imperial", 1000),
        ("climbing", "1000", "metric", 1000),
        ("tss", "450", "metric", 450),
        ("rides", "4", "metric", 4),
    ],
)
def test_goal_targets_as_typed(measure: str, text: str, units: str, expected: float):
    """Targets are typed in hours or minutes, and in display units for distance and climbing.

    Given: a target as typed, with the units.
    Expect: seconds, metres, TSS or rides.
    """
    assert parse_target(GoalMeasure(measure), text, Units(units)) == pytest.approx(expected)


def test_goals_set_show_and_remove(config: Path):
    """``fitlib goals`` sets, shows and removes goals; bad targets and missing goals are refused.

    Given: an empty library; weekly time (1h30m), monthly distance (400 mi) and weekly rides
    goals; a zero and an unreadable target; the rides goal removed twice.
    Expect: each confirmed in words; ``show`` lists them weekly first with nothing ridden, and
    in metric with ``--units metric``; refusals exit 2 with the reason.
    """
    assert "No goals yet" in run(config, "goals", "show").output

    time = run(config, "goals", "set", "week", "time", "1h30m")
    distance = run(config, "goals", "set", "month", "distance", "400")
    rides = run(config, "goals", "set", "week", "rides", "2")
    zero = run(config, "goals", "set", "week", "time", "0")
    unreadable = run(config, "goals", "set", "week", "tss", "lots")
    shown = run(config, "goals", "show", "--units", "metric")
    removed = run(config, "goals", "remove", "week", "rides")
    again = run(config, "goals", "remove", "week", "rides")

    assert "Goal set: 1:30:00 of riding each week, from Mon" in time.output
    assert "Goal set: 400.0 mi each month, from" in distance.output
    assert "Goal set: 2 rides each week" in rides.output
    assert zero.exit_code == EXIT_ERROR
    assert "more than 0" in zero.output
    assert unreadable.exit_code == EXIT_ERROR
    assert "Can't read the target 'lots'" in unreadable.output
    rows = [line.split()[:2] for line in shown.output.splitlines()[1:4]]
    assert rows == [["Weekly", "time"], ["Weekly", "rides"], ["Monthly", "distance"]]
    assert "643.7 km" in shown.output
    assert "Removed the weekly rides goal." in removed.output
    assert again.exit_code == EXIT_ERROR
    assert "There is no weekly rides goal." in again.output
