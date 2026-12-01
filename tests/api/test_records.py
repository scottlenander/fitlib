"""Records: one ride's records, and new bests among some rides."""

from __future__ import annotations

import pytest

from tests.api.conftest import Api

ZWIFT = "2025-08-02-08-29-42.fit"
INTERVALS = "garmin_nord_intervals_5x4.fit"
PAUSE = "garmin_nord_pause_10min.fit"
INDOOR = "garmin_indoor_no_hr.fit"
GONE = "00000000-0000-4000-8000-0000000000aa"


def test_power_records(reader: Api):
    """The intervals ride holds the library's best power at four record durations.

    Given: the fixture library; the 5 Aug intervals ride has the hardest efforts, but fewer
    than 5 power rides came before it.
    Expect: best ever (not at the time) at 5 s, 1, 5 and 20 min, with nothing beating them.
    """
    response = reader.client.get(f"/api/rides/{reader.ids[INTERVALS]}/records")

    assert response.status_code == 200
    items = response.json()["items"]
    assert [(i["kind"], i["duration_s"]) for i in items] == [
        ("power", 5),
        ("power", 60),
        ("power", 300),
        ("power", 1200),
    ]
    assert all(i["best_ever"] and not i["at_the_time"] for i in items)
    assert all(i["beaten_by"] is None for i in items)


def test_route_record_names_the_ride_it_beat(reader: Api):
    """A route record names the previous fastest ride, with its speed and dates.

    Given: the 9 Aug pause ride, fastest of the rides on the shared loop.
    Expect: a route-speed record, best ever and at the time, up from an earlier ride slower
    than it.
    """
    response = reader.client.get(f"/api/rides/{reader.ids[PAUSE]}/records")

    [item] = response.json()["items"]
    assert item["kind"] == "route_speed"
    assert item["best_ever"] and item["at_the_time"]
    previous = item["previous"]
    assert previous["id"] in reader.ids.values()
    assert previous["value"] < item["value"]
    assert previous["name"]
    assert previous["start"] < "2025-08-09"


def test_no_records(reader: Api):
    """A ride holding nothing has an empty list.

    Given: the indoor ride.
    Expect: no items.
    """
    response = reader.client.get(f"/api/rides/{reader.ids[INDOOR]}/records")

    assert response.json() == {"items": []}


def test_records_of_an_unknown_ride(reader: Api):
    """An unknown ride is a 404.

    Given: an id no ride has.
    Expect: 404.
    """
    assert reader.client.get(f"/api/rides/{GONE}/records").status_code == 404


def test_new_records(reader: Api):
    """New bests among rides just imported, oldest first, unknown ids skipped.

    Given: every fixture ride plus an unknown id.
    Expect: Zwift (longest), intervals (four power bests), pause (route), each named;
    routes checked.
    """
    response = reader.client.post("/api/records/new", json={"ids": [*reader.ids.values(), GONE]})

    assert response.status_code == 200
    body = response.json()
    by_id = {ride_id: name for name, ride_id in reader.ids.items()}
    assert [by_id[r["ride_id"]] for r in body["rides"]] == [ZWIFT, INTERVALS, PAUSE]
    assert [i["kind"] for i in body["rides"][0]["items"]] == ["distance"]
    assert len(body["rides"][1]["items"]) == 4
    assert all(r["name"] for r in body["rides"])
    assert body["routes_checked"] is True


@pytest.mark.parametrize(
    "body",
    [{"ids": []}, {"ids": ["x"] * 501}, {"ids": ["x"], "more": 1}, {}],
    ids=["none", "too many", "unknown field", "no ids"],
)
def test_new_records_refuses_bad_requests(reader: Api, body: dict):
    """The rides to check must be 1 to 500 ids, and nothing else.

    Given: a bad body.
    Expect: 422.
    """
    assert reader.client.post("/api/records/new", json=body).status_code == 422
