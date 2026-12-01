"""Goals: set, replaced, listed with progress, and removed."""

from __future__ import annotations

from datetime import date, timedelta

import pytest
from fastapi.testclient import TestClient


def test_no_goals(client: TestClient):
    """A library without goals lists none, with today's date.

    Given: an empty library.
    Expect: no items; ``today`` is this computer's date.
    """
    body = client.get("/api/goals").json()

    assert body == {"today": date.today().isoformat(), "items": []}


def test_set_list_replace_and_remove(client: TestClient):
    """Goals are set, measured, replaced and removed by period and measure.

    Given: a weekly time goal of 8 h and a monthly distance goal of 600 km, then the weekly
    goal changed to 10 h, then removed.
    Expect: both listed weekly first, starting this Monday and the 1st, with nothing ridden;
    the weekly one replaced (still two goals); after removing it, only the monthly one.
    """
    week = client.put("/api/goals/week/time", json={"target": 8 * 3600})
    client.put("/api/goals/month/distance", json={"target": 600_000})
    replaced = client.put("/api/goals/week/time", json={"target": 10 * 3600}).json()
    removed = client.delete("/api/goals/week/time")
    left = client.get("/api/goals").json()

    today = date.today()
    monday = today - timedelta(days=today.weekday())
    assert week.status_code == 200
    first, second = replaced["items"]
    assert (first["period"], first["measure"], first["target"]) == ("week", "time", 36_000)
    assert (first["since"], first["start"]) == (monday.isoformat(), monday.isoformat())
    assert (first["amount"], first["met"], first["streak"]) == (0, False, 0)
    assert first["history"] == [], "a goal set this week has no finished weeks yet"
    assert (second["period"], second["start"]) == ("month", today.replace(day=1).isoformat())
    assert removed.status_code == 204
    assert [(g["period"], g["measure"]) for g in left["items"]] == [("month", "distance")]


def test_removing_a_goal_that_isnt_set(client: TestClient):
    """Removing a goal that isn't there is a 404 saying which.

    Given: no goals.
    Expect: 404, "There is no weekly rides goal."
    """
    response = client.delete("/api/goals/week/rides")

    assert response.status_code == 404
    assert response.json()["detail"] == "There is no weekly rides goal."


@pytest.mark.parametrize(
    ("path", "body"),
    [
        ("/api/goals/week/time", {"target": 0}),
        ("/api/goals/week/time", {"target": 8 * 24 * 3600}),
        ("/api/goals/week/time", {"target": 3600, "more": 1}),
        ("/api/goals/week/time", {}),
        ("/api/goals/day/time", {"target": 3600}),
        ("/api/goals/week/power", {"target": 3600}),
    ],
    ids=["zero", "more than a week", "unknown field", "no target", "bad period", "bad measure"],
)
def test_bad_goals_are_refused(client: TestClient, path: str, body: dict):
    """A target must be possible, and the period and measure known.

    Given: a bad target, body, period or measure.
    Expect: 422, and no goal set.
    """
    assert client.put(path, json=body).status_code == 422
    assert client.get("/api/goals").json()["items"] == []
