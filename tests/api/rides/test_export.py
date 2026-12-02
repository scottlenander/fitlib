"""Exporting rides as CSV: the filtered list, or a selection."""

from __future__ import annotations

import csv
import io
from datetime import date

import pytest

from tests.api.conftest import Api

INTERVALS = "garmin_nord_intervals_5x4.fit"
INDOOR = "garmin_indoor_no_hr.fit"
GONE = "00000000-0000-4000-8000-0000000000aa"


def rows(body: bytes) -> list[dict[str, str]]:
    """Read a CSV answer.

    Args:
        body: The response body.

    Returns:
        One dict per ride.
    """
    text = body.decode("utf-8")
    assert text.startswith("﻿"), "should start with a byte-order mark for Excel"
    return list(csv.DictReader(io.StringIO(text.removeprefix("﻿"), newline="")))


def test_the_list_as_csv(reader: Api):
    """The export covers the same rides as the list, in its order, as a file to download.

    Given: Garmin rides sorted by distance, as the list and as an export.
    Expect: a CSV attachment named for today, with the list's rides in its order, in the
    config's units (imperial).
    """
    params = {"source": "garmin", "sort": "distance"}
    listed = reader.client.get("/api/rides", params=params | {"limit": 200}).json()["items"]

    response = reader.client.get("/api/rides/export", params=params)

    assert response.status_code == 200
    assert response.headers["content-type"] == "text/csv; charset=utf-8"
    assert response.headers["content-disposition"] == (
        f'attachment; filename="fitlib-rides-{date.today():%Y-%m-%d}.csv"'
    )
    found = rows(response.content)
    assert [r["Ride id"] for r in found] == [r["id"] for r in listed]
    assert "Distance (mi)" in found[0]


def test_metric(reader: Api):
    """``units=metric`` gives kilometres.

    Given: the export with ``units=metric``.
    Expect: a "Distance (km)" column.
    """
    found = rows(reader.client.get("/api/rides/export", params={"units": "metric"}).content)

    assert "Distance (km)" in found[0]


def test_a_selection(reader: Api):
    """Picked rides are exported in the order picked.

    Given: the indoor ride, then the intervals ride, in metric.
    Expect: those two rows, in that order, in kilometres.
    """
    ids = [reader.ids[INDOOR], reader.ids[INTERVALS]]

    response = reader.client.post("/api/rides/export", json={"ids": ids, "units": "metric"})

    assert response.status_code == 200
    found = rows(response.content)
    assert [r["Ride id"] for r in found] == ids
    assert "Distance (km)" in found[0]


def test_a_selection_with_a_ride_gone(reader: Api):
    """A selection naming a ride that isn't there is refused, saying which.

    Given: the intervals ride and an unknown id.
    Expect: 404 with the unknown id in ``missing``.
    """
    response = reader.client.post("/api/rides/export", json={"ids": [reader.ids[INTERVALS], GONE]})

    assert response.status_code == 404
    assert response.json()["missing"] == [GONE]


@pytest.mark.parametrize(
    ("method", "params", "body"),
    [
        ("get", {"units": "furlongs"}, None),
        ("get", {"world": "atlantis"}, None),
        ("get", {"min_rpe": 11}, None),
        ("post", None, {"ids": []}),
        ("post", None, {"ids": ["x"] * 501}),
        ("post", None, {"ids": ["x"], "units": "furlongs"}),
        ("post", None, {"ids": ["x"], "more": 1}),
    ],
    ids=[
        "unknown units",
        "unknown world",
        "effort above 10",
        "no rides",
        "too many rides",
        "unknown units in a selection",
        "unknown field",
    ],
)
def test_bad_requests(reader: Api, method: str, params: dict | None, body: dict | None):
    """Bad filters, units or selections are refused.

    Given: a bad parameter or body.
    Expect: 422.
    """
    if method == "get":
        response = reader.client.get("/api/rides/export", params=params)
    else:
        response = reader.client.post("/api/rides/export", json=body)

    assert response.status_code == 422
