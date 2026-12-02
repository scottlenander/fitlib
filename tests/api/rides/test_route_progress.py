"""Progress on a route: every ride on the same route as one ride, oldest first."""

from __future__ import annotations

import pytest

from tests.api.conftest import Api

ZWIFT = "2025-08-02-08-29-42.fit"  # 2 Aug, 60 min at 200 W: TSS 100 × (200/190)² on its own eFTP


INTERVALS = "garmin_nord_intervals_5x4.fit"


INDOOR = "garmin_indoor_no_hr.fit"


# Every outdoor Garmin ride laps the Nord loop, by date.
NORD_LOOP = [
    INTERVALS,  # 5 Aug
    "garmin_nord_pause_10min.fit",  # 9 Aug
    "garmin_nord_smart_recording.fit",  # 12 Aug
    "garmin_nord_hr_no_power.fit",  # 16 Aug
    "garmin_export.zip:garmin_export_ride_a.fit",  # 23 Aug
    "garmin_export.zip:garmin_export_ride_b.fit",  # 24 Aug
]


@pytest.mark.parametrize("file", [INTERVALS, NORD_LOOP[-1]], ids=["first", "last"])
def test_route_progress_lists_the_loop_oldest_first(reader: Api, file: str):
    """Route progress lists every ride on the loop, the asked-about one included.

    Given: one of the 6 rides on the Nord loop.
    Expect: all 6, oldest first, as list entries.
    """
    response = reader.client.get(f"/api/rides/{reader.ids[file]}/route-progress")

    body = response.json()
    by_id = {ride_id: name for name, ride_id in reader.ids.items()}
    assert body["has_route"] is True
    assert [by_id[i["id"]] for i in body["items"]] == NORD_LOOP
    assert body["items"][0]["moving_s"] > 0


@pytest.mark.parametrize(
    ("file", "has_route"), [(ZWIFT, True), (INDOOR, False)], ids=["zwift", "indoor"]
)
def test_route_progress_of_a_ride_alone_on_its_route(reader: Api, file: str, has_route: bool):
    """A ride with no other ride on its route, or without positions, lists only itself.

    Given: the Zwift ride (alone in Watopia) or the indoor ride (no GPS).
    Expect: only that ride; ``has_route`` says whether it had positions.
    """
    response = reader.client.get(f"/api/rides/{reader.ids[file]}/route-progress")

    body = response.json()
    assert body["has_route"] is has_route
    assert [i["id"] for i in body["items"]] == [reader.ids[file]]


def test_route_progress_of_an_unknown_ride_is_404(reader: Api):
    """Route progress for a ride that doesn't exist is a 404.

    Given: an unknown id.
    Expect: 404.
    """
    response = reader.client.get("/api/rides/zzzzzzzz/route-progress")

    assert response.status_code == 404
