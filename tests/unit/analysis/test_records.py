"""Records: best power, longest ride and fastest on a route, now and at the time."""

from __future__ import annotations

from datetime import UTC, datetime

from fitlib.analysis import records
from fitlib.analysis.records import RecordKind
from fitlib.models import Ride
from fitlib.store.memory import MemoryCatalog
from tests.unit.analysis.test_similar import road
from tests.unit.factories import make_ride


def utc(day: int, month: int = 8) -> datetime:
    """A UTC time at 08:00 in 2025.

    Args:
        day: Day of the month.
        month: Month.

    Returns:
        The time.
    """
    return datetime(2025, month, day, 8, tzinfo=UTC)


def add(catalog: MemoryCatalog, day: int, route=frozenset(), **summary) -> Ride:
    """Add a ride on a day in August 2025.

    Args:
        catalog: The catalog.
        day: Day of the month.
        route: Its route cells.
        **summary: ``RideSummary`` fields to change.

    Returns:
        The ride.
    """
    summary.setdefault("power_curve", ())
    summary.setdefault("distance_m", None)
    ride = make_ride(start=utc(day), **summary)
    catalog.add_ride(ride, route=route)
    return ride


def five_min(watts: float) -> tuple[tuple[int, float], ...]:
    """A power curve with only a 5-minute best.

    Args:
        watts: The 5-minute power.

    Returns:
        The curve.
    """
    return ((300, watts),)


def test_best_ever_and_at_the_time():
    """A ride beating every earlier ride and never beaten since holds both kinds.

    Given: five rides at 250 W for 5 min (1-5 Aug), then 300 W (6 Aug), then 280 W (7 Aug).
    Expect: 6 Aug is best ever and at the time, up from 250 W (1 Aug, the earliest of the tie);
    7 Aug holds nothing.
    """
    catalog = MemoryCatalog()
    first = add(catalog, 1, power_curve=five_min(250))
    for day in range(2, 6):
        add(catalog, day, power_curve=five_min(250))
    best = add(catalog, 6, power_curve=five_min(300))
    later = add(catalog, 7, power_curve=five_min(280))

    [record] = records.power_records(catalog, best)

    assert (record.kind, record.duration_s, record.value) == (RecordKind.POWER, 300, 300)
    assert record.best_ever and record.at_the_time
    assert record.previous is not None
    assert (record.previous.ride_id, record.previous.value) == (first.id, 250), (
        "ties before it should go to the earliest ride"
    )
    assert record.beaten_by is None
    assert record.rides == 7
    assert records.power_records(catalog, later) == [], "280 W beat neither 300 W nor itself"


def test_beaten_since():
    """A record at the time that a later ride beat says which ride beat it.

    Given: five rides at 250 W, then 300 W (6 Aug), then 320 W (7 Aug).
    Expect: 6 Aug is at the time but not best ever, beaten by 7 Aug's 320 W.
    """
    catalog = MemoryCatalog()
    for day in range(1, 6):
        add(catalog, day, power_curve=five_min(250))
    then = add(catalog, 6, power_curve=five_min(300))
    now = add(catalog, 7, power_curve=five_min(320))

    [record] = records.power_records(catalog, then)

    assert record.at_the_time and not record.best_ever
    assert record.beaten_by is not None
    assert (record.beaten_by.ride_id, record.beaten_by.value) == (now.id, 320)


def test_a_tie_isnt_a_record():
    """Equalling the best isn't beating it; the earlier ride keeps it.

    Given: five rides at 250 W, then a ride at 300 W (6 Aug) and another at 300 W (7 Aug).
    Expect: 7 Aug holds nothing; 6 Aug is still best ever.
    """
    catalog = MemoryCatalog()
    for day in range(1, 6):
        add(catalog, day, power_curve=five_min(250))
    first = add(catalog, 6, power_curve=five_min(300))
    second = add(catalog, 7, power_curve=five_min(300))

    assert records.power_records(catalog, second) == []
    assert records.power_records(catalog, first)[0].best_ever


def test_too_few_rides():
    """Records need five other rides first.

    Given: four rides at 250 W, then 300 W (5 Aug), so 4 rides before it.
    Expect: 300 W isn't a record at the time; with only 4 other rides it isn't best ever
    either. A sixth ride (lower) makes it best ever, still not at the time.
    """
    catalog = MemoryCatalog()
    for day in range(1, 5):
        add(catalog, day, power_curve=five_min(250))
    ride = add(catalog, 5, power_curve=five_min(300))

    assert records.power_records(catalog, ride) == []

    add(catalog, 6, power_curve=five_min(200))
    [record] = records.power_records(catalog, ride)

    assert record.best_ever and not record.at_the_time


def test_only_record_durations_and_the_rides_own():
    """Power records are only for the headline durations the ride lasted.

    Given: five rides with 10 s and 5 s bests, then a ride better at 10 s and 5 s, with no
    5-minute best.
    Expect: one record, at 5 s (10 s isn't a record duration).
    """
    catalog = MemoryCatalog()
    for day in range(1, 6):
        add(catalog, day, power_curve=((5, 800.0), (10, 700.0), (300, 300.0)))
    ride = add(catalog, 6, power_curve=((5, 900.0), (10, 800.0)))

    assert [r.duration_s for r in records.power_records(catalog, ride)] == [5]


def test_deleting_the_holder_passes_the_record_on():
    """Records are worked out on read, so deleting the best ride makes the next one best.

    Given: five rides at 250 W, then 300 W (6 Aug), then 320 W (7 Aug), then 7 Aug deleted.
    Expect: 6 Aug is best ever.
    """
    catalog = MemoryCatalog()
    for day in range(1, 6):
        add(catalog, day, power_curve=five_min(250))
    then = add(catalog, 6, power_curve=five_min(300))
    now = add(catalog, 7, power_curve=five_min(320))

    catalog.delete_rides([now.id])

    assert records.power_records(catalog, then)[0].best_ever


def test_longest_ride():
    """The longest ride by distance holds the distance record; rides without one are skipped.

    Given: five 30 km rides, an indoor ride with no distance, then 80 km (7 Aug) and 60 km.
    Expect: 7 Aug is the longest, ever and at the time, up from 30 km; the 60 km and the
    ride without distance hold nothing.
    """
    catalog = MemoryCatalog()
    for day in range(1, 6):
        add(catalog, day, distance_m=30_000.0)
    none = add(catalog, 6)
    longest = add(catalog, 7, distance_m=80_000.0)
    shorter = add(catalog, 8, distance_m=60_000.0)

    record = records.distance_record(catalog, longest)

    assert record is not None
    assert (record.kind, record.value, record.best_ever, record.at_the_time) == (
        RecordKind.DISTANCE,
        80_000.0,
        True,
        True,
    )
    assert record.previous is not None and record.previous.value == 30_000.0
    assert record.rides == 7, "should compare only the rides with a distance"
    assert records.distance_record(catalog, shorter) is None
    assert records.distance_record(catalog, none) is None


def test_fastest_on_a_route():
    """The fastest average speed on a route is a record; one other ride on it is enough.

    Given: the same road on 1 Aug (20 km in 1 h) and 2 Aug (30 km in 1 h 20 min: longer, more
    laps, but faster), a ride on another road, and a ride without positions.
    Expect: 2 Aug is fastest of 2, by speed though it took longer; 1 Aug holds nothing; the
    others have no route record.
    """
    catalog = MemoryCatalog()
    slow = add(catalog, 1, road(0, 20), distance_m=20_000.0, moving_s=3600)
    fast = add(catalog, 2, road(0, 20), distance_m=30_000.0, moving_s=4800)
    elsewhere = add(catalog, 3, road(100, 120), distance_m=40_000.0, moving_s=3600)
    indoor = add(catalog, 4, distance_m=40_000.0, moving_s=3600)

    record = records.route_record(catalog, fast)

    assert record is not None
    assert record.kind == RecordKind.ROUTE_SPEED
    assert record.value == 30_000 / 4800
    assert record.best_ever and record.at_the_time and record.rides == 2
    assert records.route_record(catalog, slow) is None
    assert records.route_record(catalog, elsewhere) is None
    assert records.route_record(catalog, indoor) is None


def test_ride_records_in_order():
    """Every record of a ride: power shortest first, then distance, then the route.

    Given: five rides on a road, then a ride on it better at 5 s and 5 min, longer and faster.
    Expect: power 5 s, power 5 min, distance, route speed.
    """
    catalog = MemoryCatalog()
    curve = ((5, 800.0), (300, 300.0))
    for day in range(1, 6):
        add(catalog, day, road(0, 20), power_curve=curve, distance_m=20_000.0, moving_s=3600)
    ride = add(
        catalog,
        6,
        road(0, 20),
        power_curve=((5, 900.0), (300, 320.0)),
        distance_m=25_000.0,
        moving_s=3600,
    )

    found = records.ride_records(catalog, ride)

    assert [(r.kind, r.duration_s) for r in found] == [
        (RecordKind.POWER, 5),
        (RecordKind.POWER, 300),
        (RecordKind.DISTANCE, None),
        (RecordKind.ROUTE_SPEED, None),
    ]


def test_best_ever_holders():
    """Of some rides, those holding a library best now, power or distance.

    Given: five rides at 250 W / 30 km, then A (300 W, 30 km), B (200 W, 90 km) and C
    (nothing best), asked about A, B and C but not the earlier rides.
    Expect: A has 5 min power, B the distance; C is left out. Each is also at the time.
    """
    catalog = MemoryCatalog()
    for day in range(1, 6):
        add(catalog, day, power_curve=five_min(250), distance_m=30_000.0)
    a = add(catalog, 6, power_curve=five_min(300), distance_m=30_000.0)
    b = add(catalog, 7, power_curve=five_min(200), distance_m=90_000.0)
    c = add(catalog, 8, power_curve=five_min(260), distance_m=40_000.0)

    found = records.best_ever_holders(catalog, [a.id, b.id, c.id])

    assert {k: [(r.kind, r.duration_s) for r in v] for k, v in found.items()} == {
        a.id: [(RecordKind.POWER, 300)],
        b.id: [(RecordKind.DISTANCE, None)],
    }
    assert all(r.at_the_time and r.best_ever for v in found.values() for r in v)
    assert records.best_ever_holders(catalog, [c.id]) == {}
