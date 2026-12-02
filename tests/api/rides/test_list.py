"""The library list: order, paging, sorting, filters and tags."""

from __future__ import annotations

import pytest

from tests.api.conftest import Api

ZWIFT = "2025-08-02-08-29-42.fit"
INTERVALS = "garmin_nord_intervals_5x4.fit"
HR_ONLY = "garmin_nord_hr_no_power.fit"
INDOOR = "garmin_indoor_no_hr.fit"
NO_TIME_ZONE = "other_ride_no_time_zone.fit"  # no power or heart rate
RIDE_B = "garmin_export.zip:garmin_export_ride_b.fit"


def names(api: Api, items: list[dict]) -> set[str]:
    """Name the fixture files a list of rides came from.

    Args:
        api: The client and its ride ids.
        items: Rides from a list response.

    Returns:
        The fixture file names.
    """
    by_id = {ride_id: name for name, ride_id in api.ids.items()}
    return {by_id[item["id"]] for item in items}


# -- list -------------------------------------------------------------------------------------


def test_list_returns_every_ride_newest_first(reader: Api):
    """With no filters, every ride comes back, newest first.

    Given: the 9 imported fixture rides.
    Expect: all 9, sorted by start time descending, starting with the latest export ride.
    """
    response = reader.client.get("/api/rides")

    body = response.json()
    starts = [item["start"] for item in body["items"]]
    assert response.status_code == 200
    assert body["total"] == 9
    assert starts == sorted(starts, reverse=True), "rides should be newest first"
    assert body["items"][0]["id"] == reader.ids[RIDE_B]


def test_list_pages_through_the_same_order(reader: Api):
    """Pages are consecutive slices of the full order.

    Given: a page of 3 starting at offset 3.
    Expect: the 4th to 6th rides of the full list, with the full total.
    """
    everything = reader.client.get("/api/rides").json()["items"]

    page = reader.client.get("/api/rides", params={"offset": 3, "limit": 3}).json()

    assert [i["id"] for i in page["items"]] == [i["id"] for i in everything[3:6]]
    assert (page["total"], page["offset"], page["limit"]) == (9, 3, 3)


def test_list_sorts_by_duration_ascending(reader: Api):
    """Rides can be sorted by moving time, shortest first.

    Given: ``sort=duration`` and ``desc=false``.
    Expect: moving times never decrease.
    """
    response = reader.client.get("/api/rides", params={"sort": "duration", "desc": False})

    moving = [item["moving_s"] for item in response.json()["items"]]
    assert moving == sorted(moving), "moving times should increase"


@pytest.mark.parametrize(
    ("params", "expected"),
    [
        ({"source": "zwift"}, {ZWIFT}),
        ({"indoor": True}, {ZWIFT, INDOOR}),
        ({"has_power": False}, {HR_ONLY, NO_TIME_ZONE}),
        ({"min_duration_s": 3600}, {ZWIFT, INTERVALS}),
        ({"since": "2025-08-16", "until": "2025-08-20"}, {HR_ONLY, INDOOR}),
        ({"source": "garmin", "indoor": True, "has_power": True}, {INDOOR}),
        ({"q": "zwift"}, {ZWIFT}),
    ],
    ids=["source", "indoor", "no-power", "min-duration", "dates", "combined", "text"],
)
def test_list_filters(reader: Api, params: dict, expected: set[str]):
    """Each filter, alone or combined, narrows the list to the matching rides.

    Given: one or more filters.
    Expect: exactly the fixture rides that match, with a matching total.
    """
    response = reader.client.get("/api/rides", params=params)

    body = response.json()
    assert names(reader, body["items"]) == expected
    assert body["total"] == len(expected)


@pytest.mark.parametrize(
    "params",
    [{"limit": 201}, {"limit": 0}, {"offset": -1}, {"min_rpe": 0}, {"sort": "speed"}],
    ids=["limit-too-big", "limit-zero", "negative-offset", "rpe-out-of-range", "bad-sort"],
)
def test_list_rejects_bad_parameters(reader: Api, params: dict):
    """Parameters out of range are refused rather than silently adjusted.

    Given: a limit above 200 or below 1, a negative offset, an RPE of 0 or an unknown sort.
    Expect: 422.
    """
    response = reader.client.get("/api/rides", params=params)

    assert response.status_code == 422


def test_list_rejects_a_bad_tag(reader: Api):
    """Tags are checked like on the command line.

    Given: a tag filter containing a comma.
    Expect: 422 with a message about the tag.
    """
    response = reader.client.get("/api/rides", params={"tag": "a,b"})

    assert response.status_code == 422
    assert "a,b" in response.json()["detail"]


def test_list_items_carry_estimated_tss(reader: Api):
    """Without an FTP set, rides with power get TSS from an estimated FTP.

    Given: the fixture library, which has no athlete history.
    Expect: every ride with power has a TSS marked estimated; the heart-rate-only ride a TSS
    from heart rate, its threshold worked out from the rides with power; the ride with
    neither power nor heart rate none.
    """
    response = reader.client.get("/api/rides")

    items = {item["id"]: item for item in response.json()["items"]}
    hr_only, neither = (items.pop(reader.ids[name]) for name in (HR_ONLY, NO_TIME_ZONE))
    assert (hr_only["tss_source"], hr_only["threshold_hr_estimated"]) == ("hr", True)
    assert neither["tss"] is None, "no power and no heart rate: no TSS"
    assert all(i["tss"] is not None and i["ftp_estimated"] for i in items.values()), (
        "every ride with power should have an estimated TSS"
    )


# -- detail -----------------------------------------------------------------------------------


# -- streams ----------------------------------------------------------------------------------


def test_tags_are_empty_before_any_are_added(reader: Api):
    """The tag list is empty for a library nobody has tagged.

    Given: the fixture library.
    Expect: an empty list.
    """
    response = reader.client.get("/api/tags")

    assert response.json() == []
