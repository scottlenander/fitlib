"""Record services: one ride's records, and new bests among some rides."""

from __future__ import annotations

import pytest

from fitlib.services import records
from fitlib.services.errors import RideNotFound
from tests.unit.conftest import ImportedLibrary

ZWIFT = "2025-08-02-08-29-42.fit"
INTERVALS = "garmin_nord_intervals_5x4.fit"
PAUSE = "garmin_nord_pause_10min.fit"
INDOOR = "garmin_indoor_no_hr.fit"
GONE = "00000000-0000-4000-8000-0000000000aa"


def test_ride_records_name_the_rides_they_mention(imported: ImportedLibrary):
    """A route record comes with the ride it beat, loaded for its name.

    Given: the fixture library; the 9 Aug pause ride is the fastest on the shared loop.
    Expect: one route record, with the previous best's ride in ``rides``.
    """
    found = records.ride_records(imported.stores, imported.ride(PAUSE).id)

    [record] = found.records
    assert record.kind == records.RecordKind.ROUTE_SPEED
    assert record.previous is not None
    assert record.previous.ride_id in found.rides


def test_ride_records_of_an_unknown_ride(imported: ImportedLibrary):
    """An unknown ride is refused as not found.

    Given: an id no ride has.
    Expect: ``RideNotFound``.
    """
    with pytest.raises(RideNotFound):
        records.ride_records(imported.stores, GONE)


def test_new_records_oldest_first_skipping_missing(imported: ImportedLibrary):
    """New bests among some rides: each holder oldest first, unknown ids skipped.

    Given: the pause, intervals, Zwift and indoor rides, plus an unknown id.
    Expect: Zwift (longest), intervals (power), pause (route), in date order; the indoor ride
    holds no best; routes were checked.
    """
    ids = [imported.ride(name).id for name in (PAUSE, INTERVALS, ZWIFT, INDOOR)]

    found = records.new_records(imported.stores, [*ids, GONE])

    names = {imported.ride(n).id: n for n in (PAUSE, INTERVALS, ZWIFT)}
    assert [names[i] for i in found.records] == [ZWIFT, INTERVALS, PAUSE]
    assert found.routes_checked
    assert all(r.best_ever for v in found.records.values() for r in v)


def test_new_records_skip_routes_for_many_rides(
    imported: ImportedLibrary, monkeypatch: pytest.MonkeyPatch
):
    """Routes are only checked for a few rides, since each needs a route match.

    Given: the route check limit lowered to 1, and two rides asked about.
    Expect: no route records, and ``routes_checked`` false; power bests still found.
    """
    monkeypatch.setattr(records, "ROUTE_CHECK_LIMIT", 1)
    ids = [imported.ride(name).id for name in (PAUSE, INTERVALS)]

    found = records.new_records(imported.stores, ids)

    assert not found.routes_checked
    assert list(found.records) == [imported.ride(INTERVALS).id], (
        "the pause ride's only best is its route, which wasn't checked"
    )
