"""The ``fitlib goals`` commands: weekly and monthly targets, and how they're going."""

from __future__ import annotations

import re
from typing import Annotated

import typer
from rich.table import Table

from fitlib import display
from fitlib.cli.common import UnitsOption, fail, goals_app, library, out
from fitlib.models import GoalMeasure, Period, Units
from fitlib.services import goals as goal_service
from fitlib.services.goals import GoalProgress

_TIME = re.compile(r"^(?:(?P<h>\d+(?:\.\d+)?)h)?(?:(?P<m>\d+)m(?:in)?)?$")


def parse_target(measure: GoalMeasure, text: str, units: Units) -> float:
    """Turn a target as typed into the stored unit.

    Args:
        measure: What the goal counts.
        text: Time as ``8h``, ``90m``, ``1h30m`` or hours (``8``); distance in mi or km and
            climbing in ft or m, by ``units``; TSS or rides as a number.
        units: The units distance and climbing are typed in.

    Returns:
        Seconds, metres, TSS or rides.

    Raises:
        ValueError: The text isn't a number (or, for time, a duration).
    """
    text = text.strip().lower()
    if measure is GoalMeasure.TIME:
        match = _TIME.match(text)
        if match and (match["h"] or match["m"]):
            return float(match["h"] or 0) * 3600 + int(match["m"] or 0) * 60
        return float(text) * 3600
    value = float(text)
    if measure is GoalMeasure.DISTANCE:
        return value * (display.METRES_PER_MILE if units is Units.IMPERIAL else 1000)
    if measure is GoalMeasure.CLIMBING:
        return value / display.FEET_PER_METRE if units is Units.IMPERIAL else value
    return value


def amount_text(measure: GoalMeasure, value: float, units: Units) -> str:
    """Show an amount in its unit.

    Args:
        measure: What it counts.
        value: Seconds, metres, TSS or rides.
        units: Units for distance and climbing.

    Returns:
        For example ``"5:20:00"``, ``"93.2 mi"`` or ``"3 rides"``.
    """
    match measure:
        case GoalMeasure.TIME:
            return display.duration(value)
        case GoalMeasure.DISTANCE:
            return display.distance(value, units)
        case GoalMeasure.CLIMBING:
            return display.elevation(value, units)
        case GoalMeasure.TSS:
            return f"{display.tss(value)} TSS"
        case GoalMeasure.RIDES:
            return f"{value:g} ride{'' if value == 1 else 's'}"


_LABELS = {
    GoalMeasure.TIME: "time",
    GoalMeasure.DISTANCE: "distance",
    GoalMeasure.CLIMBING: "climbing",
    GoalMeasure.TSS: "TSS",
    GoalMeasure.RIDES: "rides",
}


def _row(progress: GoalProgress, units: Units) -> tuple[str, ...]:
    goal = progress.goal
    word = "week" if goal.period is Period.WEEK else "month"
    done = min(progress.amount / goal.target, 9.99) if goal.target else 0
    met = sum(r.met for r in progress.history)
    last = f"{met} of {len(progress.history)}" if progress.history else "–"
    plural = "" if progress.streak == 1 else "s"
    return (
        f"{word.capitalize()}ly {_LABELS[goal.measure]}",
        amount_text(goal.measure, progress.amount, units),
        amount_text(goal.measure, goal.target, units),
        f"{done:.0%}" + (" ✓" if progress.met else ""),
        f"{progress.streak} {word}{plural}",
        last,
    )


@goals_app.command("show", help="Show each goal: this week's or month's amount and streak.")
def goals_show(ctx: typer.Context, units: UnitsOption = None) -> None:
    """Print every goal with this period's amount, the streak and the last 12 periods.

    Args:
        ctx: Typer context holding the config path.
        units: Units for distance and climbing; the config's by default.
    """
    with library(ctx) as lib:
        found = goal_service.goals_today(lib.stores)
        chosen = lib.units(units)
    if not found:
        out.print("No goals yet. Set one with `fitlib goals set week time 8h`.")
        return
    table = Table("Goal", "So far", "Target", "Done", "Streak", "Met (last 12)", box=None)
    for progress in found:
        table.add_row(*_row(progress, chosen))
    out.print(table)
    starts = {p.goal.period: p.start for p in found}  # weekly goals come first
    out.print(
        "[dim]"
        + "; ".join(
            f"this {period.value} from {start:%a %d %b %Y}" for period, start in starts.items()
        )
        + ".[/dim]"
    )


@goals_app.command(
    "set",
    help="Set a weekly or monthly goal, replacing one for the same measure. Time as 8h, 90m or "
    "1h30m; distance in mi or km and climbing in ft or m (your display units); TSS or rides "
    "as a number. It starts from the current week or month.",
)
def goals_set(
    ctx: typer.Context,
    period: Annotated[Period, typer.Argument(help="week or month.")],
    measure: Annotated[GoalMeasure, typer.Argument(help="What it counts.")],
    target: Annotated[str, typer.Argument(help="The amount, e.g. 8h, 150 or 5.")],
    units: UnitsOption = None,
) -> None:
    """Set or replace a goal.

    Args:
        ctx: Typer context holding the config path.
        period: Week or month.
        measure: What it counts.
        target: The amount as typed.
        units: Units distance and climbing are typed in; the config's by default.

    Raises:
        typer.Exit: The target can't be read, or isn't possible (code 2).
    """
    with library(ctx) as lib:
        chosen = lib.units(units)
        try:
            value = parse_target(measure, target, chosen)
        except ValueError:
            raise fail(f"Can't read the target {target!r}.") from None
        goal = goal_service.set_goal(lib.stores, period, measure, value)
    what = amount_text(measure, goal.target, chosen)
    if measure is GoalMeasure.TIME:
        what += " of riding"
    elif measure is GoalMeasure.CLIMBING:
        what += " of climbing"
    out.print(f"Goal set: {what} each {period.value}, from {goal.since:%a %d %b %Y}.")


@goals_app.command("remove", help="Remove a weekly or monthly goal.")
def goals_remove(
    ctx: typer.Context,
    period: Annotated[Period, typer.Argument(help="week or month.")],
    measure: Annotated[GoalMeasure, typer.Argument(help="What it counts.")],
) -> None:
    """Remove a goal.

    Args:
        ctx: Typer context holding the config path.
        period: Week or month.
        measure: What it counts.

    Raises:
        typer.Exit: There is no such goal (code 2).
    """
    with library(ctx) as lib:
        goal_service.remove_goal(lib.stores, period, measure)
    out.print(f"Removed the {period.value}ly {_LABELS[measure]} goal.")
