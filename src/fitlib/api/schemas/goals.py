"""Goals: weekly and monthly targets and how they're going."""

from __future__ import annotations

from datetime import date
from typing import Literal

from pydantic import BaseModel, ConfigDict

from fitlib.services.goals import GoalProgress

PeriodName = Literal["week", "month"]
MeasureName = Literal["time", "distance", "climbing", "tss", "rides"]


class TargetIn(BaseModel):
    """A goal's target.

    Attributes:
        target: Seconds of moving time, metres of distance or climbing, TSS, or rides.
    """

    model_config = ConfigDict(extra="forbid")

    target: float


class PeriodResultOut(BaseModel):
    """One finished week or month against a goal.

    Attributes:
        start: Its first day.
        amount: How much was ridden.
        met: Whether it reached the target.
    """

    start: date
    amount: float
    met: bool


class GoalOut(BaseModel):
    """A goal and how it's going.

    Attributes:
        period: ``week`` (from Monday) or ``month``.
        measure: ``time`` (moving), ``distance``, ``climbing``, ``tss`` or ``rides``.
        target: Seconds, metres, TSS or rides.
        since: The first day of the period it was set in; earlier periods aren't judged.
        start: The first day of the current week or month.
        amount: How much has been ridden this period so far.
        met: Whether this period's target is already reached.
        history: Up to 12 finished periods since it started, oldest first.
        streak: Periods met in a row up to now; the current one counts once it's met.
    """

    period: PeriodName
    measure: MeasureName
    target: float
    since: date
    start: date
    amount: float
    met: bool
    history: list[PeriodResultOut]
    streak: int


class Goals(BaseModel):
    """Every goal, measured today.

    Attributes:
        today: The local date they were measured on.
        items: Weekly goals first, then monthly, each by measure.
    """

    today: date
    items: list[GoalOut]


def goals_out(progress: list[GoalProgress], today: date) -> Goals:
    """Build the goals for the API.

    Args:
        progress: Each goal's progress.
        today: The date they were measured on.

    Returns:
        The goals.
    """
    return Goals(
        today=today,
        items=[
            GoalOut(
                period=p.goal.period.value,
                measure=p.goal.measure.value,
                target=p.goal.target,
                since=p.goal.since,
                start=p.start,
                amount=p.amount,
                met=p.met,
                history=[
                    PeriodResultOut(start=r.start, amount=r.amount, met=r.met) for r in p.history
                ],
                streak=p.streak,
            )
            for p in progress
        ],
    )
