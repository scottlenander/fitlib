"""One ride: its figures, zones, curves, laps and details, by id or prefix."""

from __future__ import annotations

from dataclasses import replace

import pytest

from fitlib.store.factory import open_stores
from tests.api.conftest import Api

ZWIFT = "2025-08-02-08-29-42.fit"


INTERVALS = "garmin_nord_intervals_5x4.fit"


HR_ONLY = "garmin_nord_hr_no_power.fit"


NO_TIME_ZONE = "other_ride_no_time_zone.fit"  # no power or heart rate


def test_detail_by_full_id_and_by_prefix(reader: Api):
    """A ride can be fetched by its id or by the first 8 characters of it.

    Given: the Zwift ride's full id and its 8-character prefix.
    Expect: the same ride both times, named and timed as imported.
    """
    ride_id = reader.ids[ZWIFT]

    full = reader.client.get(f"/api/rides/{ride_id}").json()
    short = reader.client.get(f"/api/rides/{ride_id[:8]}").json()

    assert full == short
    assert full["id"] == ride_id
    assert full["name"] == "Zwift 2025-08-02 08:30"
    assert (full["moving_s"], full["source"], full["indoor"]) == (3600, "zwift", True)


def test_detail_has_training_zones_and_curves(reader: Api):
    """A ride with power has its FTP-based figures, power zones and power curve.

    Given: the interval ride (an hour, with power and heart rate) and no athlete history.
    Expect: an estimated FTP with IF, TSS and TSS/hr (TSS over moving hours), 7 power zones
    covering the moving time, no HR zones (no max heart rate set) and a power curve up to
    60 minutes.
    """
    response = reader.client.get(f"/api/rides/{reader.ids[INTERVALS]}")

    ride = response.json()
    training = ride["training"]
    assert training["ftp_estimated"] and training["tss"] is not None
    assert training["intensity_factor"] is not None
    assert training["tss_per_hour"] == pytest.approx(training["tss"] / (ride["moving_s"] / 3600))
    assert [z["zone"] for z in ride["power_zones"]] == [1, 2, 3, 4, 5, 6, 7]
    assert sum(z["seconds"] for z in ride["power_zones"]) == ride["moving_s"], (
        "zone times should add up to the moving time"
    )
    assert ride["hr_zones"] is None
    durations = [p["duration_s"] for p in ride["power_curve"]]
    assert durations == sorted(durations) and durations[-1] == 3600


def test_detail_without_power_has_no_power_figures(reader: Api):
    """A ride with heart rate only has no power-based figures.

    Given: the HR-only ride.
    Expect: no IF, no power zones and an empty power curve; a heart-rate curve; its TSS from
    heart rate.
    """
    response = reader.client.get(f"/api/rides/{reader.ids[HR_ONLY]}")

    ride = response.json()
    assert ride["training"]["intensity_factor"] is None
    assert ride["training"]["tss_source"] == "hr"
    assert ride["power_zones"] is None
    assert ride["power_curve"] == []
    assert ride["hr_curve"], "the HR curve should be there"


def test_detail_has_laps_location_and_empty_meta(reader: Api):
    """The detail includes laps, the start point and bounding box, and the user's metadata.

    Given: the interval ride, recorded outdoors with GPS and never edited.
    Expect: laps, a bounding box around the start point, and empty metadata.
    """
    response = reader.client.get(f"/api/rides/{reader.ids[INTERVALS]}")

    ride = response.json()
    geo = ride["geo"]
    assert ride["laps"], "the interval ride has laps"
    assert geo["min_lat"] <= geo["start_lat"] <= geo["max_lat"]
    assert geo["min_lon"] <= geo["start_lon"] <= geo["max_lon"]
    assert ride["meta"] == {
        "name": None,
        "notes": None,
        "rpe": None,
        "bike": None,
        "bike_from_default": False,
        "tags": [],
    }


@pytest.mark.parametrize("ref", ["zzzzzzzz", "ab"], ids=["unknown", "too-short"])
def test_detail_of_unknown_ride_is_404(reader: Api, ref: str):
    """An id that matches nothing, or a prefix too short to use, is a 404.

    Given: an id matching no ride, or a 2-character prefix.
    Expect: 404 with a message.
    """
    response = reader.client.get(f"/api/rides/{ref}")

    assert response.status_code == 404
    assert response.json()["detail"]


def test_ambiguous_prefix_is_409_with_candidates(writer: Api):
    """A prefix shared by two rides is refused, listing both.

    Given: a second ride whose id starts with the same 8 characters as the Zwift ride's.
    Expect: 409 listing both full ids.
    """
    original = writer.ids[ZWIFT]
    twin = original[:8] + "-twin"
    with open_stores(writer.config) as stores:
        ride = stores.catalog.get_ride(original)
        stores.catalog.add_ride(replace(ride, id=twin, sha256="0" * 64))

    response = writer.client.get(f"/api/rides/{original[:8]}")

    assert response.status_code == 409
    assert sorted(response.json()["candidates"]) == sorted([original, twin])


def test_rides_say_where_their_time_zone_came_from(reader: Api):
    """Each ride says where its local time came from.

    Given: a Garmin ride (its file's local time), the Zwift ride (dated by its file name) and
    the ride with no time zone (no default set).
    Expect: "device", "file_name" and "none", in the list and in the detail.
    """
    items = {
        r["id"]: r for r in reader.client.get("/api/rides", params={"limit": 200}).json()["items"]
    }

    for name, source in ((INTERVALS, "device"), (ZWIFT, "file_name"), (NO_TIME_ZONE, "none")):
        detail = reader.client.get(f"/api/rides/{reader.ids[name]}").json()
        assert items[reader.ids[name]]["time_zone_source"] == source
        assert detail["time_zone_source"] == source
