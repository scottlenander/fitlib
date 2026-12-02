"""A ride's samples: columns, thinning, location only on request."""

from __future__ import annotations

from typing import Any

from fitlib.ingest.normalize import VALUE_COLUMNS
from tests.api.conftest import Api

ZWIFT = "2025-08-02-08-29-42.fit"


INTERVALS = "garmin_nord_intervals_5x4.fit"


def test_streams_default_to_every_column_but_location(reader: Api):
    """By default, streams have every column except latitude and longitude.

    Given: the Zwift ride (60 minutes, 1 Hz).
    Expect: ``active`` and every value column but lat/lon, each as long as ``t``, which
    counts seconds from 0.
    """
    response = reader.client.get(f"/api/rides/{reader.ids[ZWIFT]}/streams")

    streams = response.json()
    expected = ["active", *(c for c in VALUE_COLUMNS if c not in ("lat", "lon"))]
    assert list(streams["columns"]) == expected
    assert streams["t"][:3] == [0, 1, 2]
    assert all(len(v) == len(streams["t"]) for v in streams["columns"].values()), (
        "every column should line up with t"
    )


def test_streams_can_be_downsampled_and_narrowed(reader: Api):
    """A step and a field list cut the response down.

    Given: ``step=10`` and only the power field.
    Expect: samples 10 s apart, with only the power column.
    """
    params: dict[str, Any] = {"step": 10, "fields": ["power"]}

    response = reader.client.get(f"/api/rides/{reader.ids[ZWIFT]}/streams", params=params)

    streams = response.json()
    assert streams["step"] == 10
    assert streams["t"][:3] == [0, 10, 20]
    assert list(streams["columns"]) == ["power"]


def test_location_is_sent_only_when_asked_for(reader: Api):
    """Latitude and longitude come back when requested by name.

    Given: the interval ride, recorded with GPS, and ``fields=lat&fields=lon``.
    Expect: just those two columns, with values.
    """
    params = {"fields": ["lat", "lon"]}

    response = reader.client.get(f"/api/rides/{reader.ids[INTERVALS]}/streams", params=params)

    columns = response.json()["columns"]
    assert list(columns) == ["lat", "lon"]
    assert columns["lat"][0] is not None


def test_streams_reject_unknown_fields(reader: Api):
    """Asking for a column that doesn't exist is an error naming it.

    Given: ``fields=watts``.
    Expect: 422 naming ``watts``.
    """
    params = {"fields": ["watts"]}

    response = reader.client.get(f"/api/rides/{reader.ids[ZWIFT]}/streams", params=params)

    assert response.status_code == 422
    assert "watts" in response.json()["detail"]


def test_streams_of_unknown_ride_is_404(reader: Api):
    """Streams for a ride that doesn't exist are a 404.

    Given: an unknown id.
    Expect: 404.
    """
    response = reader.client.get("/api/rides/zzzzzzzz/streams")

    assert response.status_code == 404
