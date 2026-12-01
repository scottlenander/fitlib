"""Records: what one ride holds, and the new bests among rides just imported."""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass

from fitlib.analysis import records as analysis
from fitlib.analysis.records import Record, RecordKind
from fitlib.models import Ride
from fitlib.services.rides import find_ride
from fitlib.store.factory import Stores
from fitlib.store.interfaces import RideCatalog, RideNotFound

__all__ = ["ROUTE_CHECK_LIMIT", "NewRecords", "Record", "RecordKind", "RideRecords"]

# The most rides whose routes are checked for new bests (each takes a route match).
ROUTE_CHECK_LIMIT = 50


@dataclass(frozen=True)
class RideRecords:
    """The records one ride holds.

    Attributes:
        ride: The ride.
        records: Power (shortest first), then distance, then the route.
        rides: The rides the records mention (previous bests and later ones), by id.
    """

    ride: Ride
    records: list[Record]
    rides: dict[str, Ride]


@dataclass(frozen=True)
class NewRecords:
    """The library bests some rides hold now.

    Attributes:
        records: Each ride holding a best, with its best-ever records, oldest ride first.
        rides: The rides the records mention, these ones included, by id.
        routes_checked: Whether route records were looked for (only for a few rides).
    """

    records: dict[str, list[Record]]
    rides: dict[str, Ride]
    routes_checked: bool


def _mentioned(
    catalog: RideCatalog, records: Iterable[Record], known: Iterable[Ride]
) -> dict[str, Ride]:
    rides = {r.id: r for r in known}
    for record in records:
        for mark in (record.previous, record.beaten_by):
            if mark is not None and mark.ride_id not in rides:
                rides[mark.ride_id] = catalog.get_ride(mark.ride_id)
    return rides


def ride_records(stores: Stores, ref: str) -> RideRecords:
    """Find every record a ride holds, now or when it was ridden.

    Args:
        stores: The library's stores.
        ref: The ride's id or a unique prefix.

    Returns:
        The records, with the rides they mention.
    """
    catalog = stores.catalog
    ride = find_ride(catalog, ref)
    found = analysis.ride_records(catalog, ride)
    return RideRecords(ride=ride, records=found, rides=_mentioned(catalog, found, [ride]))


def new_records(stores: Stores, ride_ids: Iterable[str]) -> NewRecords:
    """Find which of some rides, e.g. those just imported, hold a library best now.

    Power and distance bests take a few queries whatever the number of rides. Routes are
    checked too when there are at most ``ROUTE_CHECK_LIMIT`` rides.

    Args:
        stores: The library's stores.
        ride_ids: The rides' full ids. Rides no longer in the library are skipped.

    Returns:
        The best-ever records each ride holds.
    """
    catalog = stores.catalog
    rides = []
    for ride_id in dict.fromkeys(ride_ids):
        try:
            rides.append(catalog.get_ride(ride_id))
        except RideNotFound:
            continue
    rides.sort(key=lambda r: (r.summary.start, r.id))
    found = analysis.best_ever_holders(catalog, [r.id for r in rides])
    routes_checked = len(rides) <= ROUTE_CHECK_LIMIT
    if routes_checked:
        for ride in rides:
            route = analysis.route_record(catalog, ride)
            if route is not None and route.best_ever:
                found.setdefault(ride.id, []).append(route)
    ordered = {r.id: found[r.id] for r in rides if r.id in found}
    mentioned = _mentioned(catalog, (x for v in ordered.values() for x in v), rides)
    return NewRecords(records=ordered, rides=mentioned, routes_checked=routes_checked)
