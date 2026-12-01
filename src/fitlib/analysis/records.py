"""Records: a ride's best power, longest distance or fastest time on a route.

Everything is worked out on read from figures the catalog already keeps (power curves, ride
distances and route fingerprints), so deleting, backfilling or recomputing rides changes the
records with nothing to update.

A ride holds a record in one of two ways:

- **best ever**: it holds the library's best now (ties go to the earlier ride);
- **at the time**: it beat every ride that started before it.

Both need enough other rides first, so the first rides of a new library aren't all records.
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from enum import StrEnum

from fitlib.analysis.trends import route_progress
from fitlib.models import CurveBest, Ride
from fitlib.store.interfaces import RideCatalog

# The power durations with records: the headline ones, so notices stay short.
RECORD_DURATIONS_S = (5, 60, 300, 1200, 3600)
# Other rides needed before a power or distance record counts.
RECORD_MIN_RIDES = 5
# Other rides on the same route needed before a route record counts.
ROUTE_MIN_RIDES = 1

# A window covering every ride.
_EARLIEST = datetime(1970, 1, 1, tzinfo=UTC)
_LATEST = datetime(9999, 12, 31, tzinfo=UTC)
# Starts are kept in whole seconds, so this window ends just before a ride.
_BEFORE = timedelta(seconds=1)


class RecordKind(StrEnum):
    """What a record is for."""

    POWER = "power"
    DISTANCE = "distance"
    ROUTE_SPEED = "route_speed"


@dataclass(frozen=True)
class Mark:
    """One ride's value.

    Attributes:
        ride_id: The ride.
        start: Its start (UTC).
        value: Watts, metres, or metres per second.
    """

    ride_id: str
    start: datetime
    value: float


@dataclass(frozen=True)
class Best:
    """The best of some rides.

    Attributes:
        mark: The best ride and its value (the earliest, if several tie).
        rides: How many rides were compared.
    """

    mark: Mark
    rides: int


@dataclass(frozen=True)
class Record:
    """A record a ride holds, now or when it was ridden.

    Attributes:
        kind: What it is for.
        duration_s: The power duration; ``None`` for other kinds.
        value: The ride's value: watts, metres, or metres per second.
        best_ever: The ride holds the best of the whole library (or route) now.
        at_the_time: The ride beat every ride before it.
        previous: The best before this ride, if any.
        beaten_by: The best now, when a later ride has beaten this one.
        rides: How many rides were compared, this one included.
    """

    kind: RecordKind
    duration_s: int | None
    value: float
    best_ever: bool
    at_the_time: bool
    previous: Mark | None
    beaten_by: Mark | None
    rides: int


def best_of(marks: Iterable[Mark]) -> Best | None:
    """Find the best of some values, the earliest ride winning ties.

    Args:
        marks: The values.

    Returns:
        The best and how many there were, or ``None`` when there are none.
    """
    ordered = sorted(marks, key=lambda m: (m.start, m.ride_id))
    if not ordered:
        return None
    best = ordered[0]
    for mark in ordered[1:]:
        if mark.value > best.value:
            best = mark
    return Best(best, len(ordered))


def judge(
    kind: RecordKind,
    mine: Mark,
    earlier: Best | None,
    overall: Best,
    min_others: int,
    duration_s: int | None = None,
) -> Record | None:
    """Decide whether a ride holds a record, given the bests around it.

    Args:
        kind: What the record is for.
        mine: The ride's value.
        earlier: The best of the rides before it, if any.
        overall: The best of every ride, this one included.
        min_others: Other rides needed before a record counts.
        duration_s: The power duration, for power records.

    Returns:
        The record, or ``None`` when the ride holds none.
    """
    earlier_rides = earlier.rides if earlier else 0
    at_the_time = earlier_rides >= min_others and (
        earlier is None or mine.value > earlier.mark.value
    )
    best_ever = overall.rides - 1 >= min_others and overall.mark.ride_id == mine.ride_id
    if not (at_the_time or best_ever):
        return None
    return Record(
        kind=kind,
        duration_s=duration_s,
        value=mine.value,
        best_ever=best_ever,
        at_the_time=at_the_time,
        previous=earlier.mark if earlier else None,
        beaten_by=None if best_ever else overall.mark,
        rides=overall.rides,
    )


def _curve_bests(bests: list[CurveBest]) -> dict[int, Best]:
    return {
        b.duration_s: Best(Mark(b.ride_id, b.start, b.value), b.rides)
        for b in bests
        if b.duration_s in RECORD_DURATIONS_S
    }


def power_records(catalog: RideCatalog, ride: Ride) -> list[Record]:
    """Find the power records a ride holds.

    Args:
        catalog: The library's catalog.
        ride: The ride.

    Returns:
        One record per record duration the ride holds, shortest first.
    """
    curve = {d: v for d, v in ride.summary.power_curve if d in RECORD_DURATIONS_S}
    if not curve:
        return []
    start = ride.summary.start
    overall = _curve_bests(catalog.best_curve_between("power", _EARLIEST, _LATEST))
    earlier = _curve_bests(catalog.best_curve_between("power", _EARLIEST, start - _BEFORE))
    records = []
    for duration, value in sorted(curve.items()):
        mine = Mark(ride.id, start, value)
        found = judge(
            RecordKind.POWER,
            mine,
            earlier.get(duration),
            overall.get(duration, Best(mine, 1)),
            RECORD_MIN_RIDES,
            duration,
        )
        if found:
            records.append(found)
    return records


def _distances(catalog: RideCatalog) -> list[Mark]:
    return [
        Mark(r.id, r.start, r.distance_m)
        for r in catalog.trend_rows(None, None)
        if r.distance_m is not None and r.distance_m > 0
    ]


def _judge_among(
    kind: RecordKind, ride_id: str, marks: list[Mark], min_others: int
) -> Record | None:
    mine = next((m for m in marks if m.ride_id == ride_id), None)
    overall = best_of(marks)
    if mine is None or overall is None:
        return None
    earlier = best_of(m for m in marks if (m.start, m.ride_id) < (mine.start, mine.ride_id))
    return judge(kind, mine, earlier, overall, min_others)


def distance_record(catalog: RideCatalog, ride: Ride) -> Record | None:
    """Find whether a ride is the longest, now or when it was ridden.

    Args:
        catalog: The library's catalog.
        ride: The ride.

    Returns:
        The record, or ``None``.
    """
    if not ride.summary.distance_m:
        return None
    return _judge_among(RecordKind.DISTANCE, ride.id, _distances(catalog), RECORD_MIN_RIDES)


def _speed(ride: Ride) -> float | None:
    s = ride.summary
    if s.distance_m is None or s.moving_s <= 0:
        return None
    return s.distance_m / s.moving_s


def route_record(catalog: RideCatalog, ride: Ride) -> Record | None:
    """Find whether a ride is the fastest on its route, by average speed.

    Average speed rather than time, because rides on a loop may do different numbers of laps.

    Args:
        catalog: The library's catalog.
        ride: The ride.

    Returns:
        The record, or ``None`` (also for rides without a route or a speed).
    """
    if _speed(ride) is None:
        return None
    marks = [
        Mark(r.id, r.summary.start, speed)
        for r in route_progress(catalog, ride)
        if (speed := _speed(r)) is not None
    ]
    return _judge_among(RecordKind.ROUTE_SPEED, ride.id, marks, ROUTE_MIN_RIDES)


def ride_records(catalog: RideCatalog, ride: Ride) -> list[Record]:
    """Find every record a ride holds.

    Args:
        catalog: The library's catalog.
        ride: The ride.

    Returns:
        Power records (shortest first), then distance, then the route.
    """
    records = power_records(catalog, ride)
    records += [r for r in (distance_record(catalog, ride), route_record(catalog, ride)) if r]
    return records


def best_ever_holders(catalog: RideCatalog, ride_ids: Iterable[str]) -> dict[str, list[Record]]:
    """Find which of some rides hold a library best now, for power or distance.

    Takes a fixed number of queries whatever the number of rides. Route records are left out,
    since each needs its own route match.

    Args:
        catalog: The library's catalog.
        ride_ids: The rides, e.g. those just imported.

    Returns:
        Each ride holding a best, with its best-ever records (power first, then distance).
    """
    wanted = set(ride_ids)
    found: dict[str, list[Record]] = {}
    bests = _curve_bests(catalog.best_curve_between("power", _EARLIEST, _LATEST))
    for duration, best in sorted(bests.items()):
        if best.mark.ride_id in wanted and best.rides - 1 >= RECORD_MIN_RIDES:
            found.setdefault(best.mark.ride_id, []).append(
                _holder(catalog, RecordKind.POWER, best, duration)
            )
    distances = _distances(catalog)
    longest = best_of(distances)
    if longest and longest.mark.ride_id in wanted:
        record = _judge_among(
            RecordKind.DISTANCE, longest.mark.ride_id, distances, RECORD_MIN_RIDES
        )
        if record:
            found.setdefault(longest.mark.ride_id, []).append(record)
    return found


def _holder(catalog: RideCatalog, kind: RecordKind, best: Best, duration: int) -> Record:
    start = best.mark.start
    earlier = _curve_bests(catalog.best_curve_between("power", _EARLIEST, start - _BEFORE))
    record = judge(kind, best.mark, earlier.get(duration), best, RECORD_MIN_RIDES, duration)
    assert record is not None  # it holds the best, with enough other rides
    return record
