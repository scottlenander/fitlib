"""Goals: weekly and monthly targets for moving time, distance, climbing, TSS or rides.

There is at most one goal for each period and measure. A goal starts from the week or month
it was set in, so earlier periods are never judged against it.
"""

from __future__ import annotations

from datetime import date

from fastapi import APIRouter, Response

from fitlib.api.deps import StoresDep
from fitlib.api.schemas.goals import Goals, TargetIn, goals_out
from fitlib.models import GoalMeasure, Period
from fitlib.services import goals

router = APIRouter(prefix="/goals", tags=["goals"])


def _all(stores: StoresDep) -> Goals:
    today = date.today()
    return goals_out(goals.goals_today(stores, today), today)


@router.get("")
def get_goals(stores: StoresDep) -> Goals:
    """List the goals with how each is going this week or month.

    Args:
        stores: The library's stores.

    Returns:
        Each goal's amount so far, its last 12 periods and its streak.
    """
    return _all(stores)


@router.put("/{period}/{measure}")
def put_goal(stores: StoresDep, period: Period, measure: GoalMeasure, body: TargetIn) -> Goals:
    """Set a goal, replacing any for the same period and measure; it starts this period.

    Args:
        stores: The library's stores.
        period: ``week`` or ``month``.
        measure: ``time``, ``distance``, ``climbing``, ``tss`` or ``rides``.
        body: The target, in seconds, metres, TSS or rides.

    Returns:
        Every goal, with this one.

    Raises:
        BadTarget: The target is 0 or less, or more than could be ridden (a 422).
    """
    goals.set_goal(stores, period, measure, body.target)
    return _all(stores)


@router.delete("/{period}/{measure}", status_code=204)
def delete_goal(stores: StoresDep, period: Period, measure: GoalMeasure) -> Response:
    """Remove a goal.

    Args:
        stores: The library's stores.
        period: ``week`` or ``month``.
        measure: What it counts.

    Returns:
        An empty response.

    Raises:
        GoalNotFound: There is no such goal (a 404).
    """
    goals.remove_goal(stores, period, measure)
    return Response(status_code=204)
