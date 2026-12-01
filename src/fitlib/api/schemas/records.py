"""Records: a ride's best power, longest distance and fastest time on a route."""

from __future__ import annotations

from datetime import datetime
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field

from fitlib.metadata import MAX_BULK_RIDES
from fitlib.models import Ride
from fitlib.services.records import NewRecords, Record, RideRecords


class RecordRide(BaseModel):
    """Another ride a record is measured against, with its value.

    Attributes:
        id: The ride's id.
        name: Its name.
        start: Its start, UTC.
        local_start: Its start on the rider's clock, if known.
        value: Its value, in the record's unit.
    """

    id: str
    name: str
    start: datetime
    local_start: datetime | None
    value: float


class RecordOut(BaseModel):
    """A record a ride holds, now or when it was ridden.

    Attributes:
        kind: ``power`` (best average power over ``duration_s``), ``distance`` (the longest
            ride) or ``route_speed`` (the fastest average speed on the ride's route).
        duration_s: The power duration; ``null`` for other kinds.
        value: Watts, metres, or metres per second.
        best_ever: The ride holds the best now.
        at_the_time: The ride beat every ride before it.
        rides: How many rides were compared, this one included.
        previous: The best before this ride, if any.
        beaten_by: The best now, when a later ride has beaten this one.
    """

    kind: Literal["power", "distance", "route_speed"]
    duration_s: int | None
    value: float
    best_ever: bool
    at_the_time: bool
    rides: int
    previous: RecordRide | None
    beaten_by: RecordRide | None


class RideRecordsOut(BaseModel):
    """The records one ride holds.

    Attributes:
        items: Power (shortest first), then distance, then the route; empty when it holds
            none.
    """

    items: list[RecordOut]


class NewRecordsQuery(BaseModel):
    """Rides to look for new bests among.

    Attributes:
        ids: The rides' full ids, e.g. those just imported. Unknown ones are skipped.
    """

    model_config = ConfigDict(extra="forbid")

    ids: Annotated[list[str], Field(min_length=1, max_length=MAX_BULK_RIDES)]


class RideNewRecords(BaseModel):
    """The library bests one ride holds.

    Attributes:
        ride_id: The ride.
        name: Its name.
        items: Its best-ever records.
    """

    ride_id: str
    name: str
    items: list[RecordOut]


class NewRecordsOut(BaseModel):
    """The library bests some rides hold now.

    Attributes:
        rides: Each ride holding a best, oldest first.
        routes_checked: Whether route records were looked for; not for more than 50 rides.
    """

    rides: list[RideNewRecords]
    routes_checked: bool


def _record_ride(ride: Ride, value: float) -> RecordRide:
    local = ride.summary.local_start
    return RecordRide(
        id=ride.id,
        name=ride.display_name,
        start=ride.summary.start,
        local_start=local.replace(tzinfo=None) if local else None,
        value=value,
    )


def record_out(record: Record, rides: dict[str, Ride]) -> RecordOut:
    """Build a record for the API.

    Args:
        record: The record.
        rides: The rides it mentions, by id.

    Returns:
        The record, with the rides it mentions named.
    """
    previous, beaten_by = record.previous, record.beaten_by
    return RecordOut(
        kind=record.kind.value,
        duration_s=record.duration_s,
        value=record.value,
        best_ever=record.best_ever,
        at_the_time=record.at_the_time,
        rides=record.rides,
        previous=_record_ride(rides[previous.ride_id], previous.value) if previous else None,
        beaten_by=_record_ride(rides[beaten_by.ride_id], beaten_by.value) if beaten_by else None,
    )


def ride_records_out(found: RideRecords) -> RideRecordsOut:
    """Build one ride's records for the API.

    Args:
        found: The ride's records.

    Returns:
        The records.
    """
    return RideRecordsOut(items=[record_out(r, found.rides) for r in found.records])


def new_records_out(found: NewRecords) -> NewRecordsOut:
    """Build the new bests for the API.

    Args:
        found: The rides' best-ever records.

    Returns:
        The rides holding a best, oldest first.
    """
    return NewRecordsOut(
        rides=[
            RideNewRecords(
                ride_id=ride_id,
                name=found.rides[ride_id].display_name,
                items=[record_out(r, found.rides) for r in records],
            )
            for ride_id, records in found.records.items()
        ],
        routes_checked=found.routes_checked,
    )
