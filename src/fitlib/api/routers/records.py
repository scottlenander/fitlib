"""Records: a ride's best power, longest distance and fastest time on a route."""

from __future__ import annotations

from fastapi import APIRouter

from fitlib.api.deps import StoresDep
from fitlib.api.schemas.records import (
    NewRecordsOut,
    NewRecordsQuery,
    RideRecordsOut,
    new_records_out,
    ride_records_out,
)
from fitlib.services import records

router = APIRouter(tags=["records"])


@router.get("/rides/{ref}/records")
def get_ride_records(stores: StoresDep, ref: str) -> RideRecordsOut:
    """List the records a ride holds, now or when it was ridden.

    Power records are for 5 s, 1, 5, 20 and 60 min. Power and distance records need 5 other
    rides to compare with; a route record needs 1 other ride on the same route.

    Args:
        stores: The library's stores.
        ref: The ride's id or a unique prefix.

    Returns:
        The records, with the rides they beat or were beaten by.
    """
    return ride_records_out(records.ride_records(stores, ref))


@router.post("/records/new")
def post_new_records(stores: StoresDep, query: NewRecordsQuery) -> NewRecordsOut:
    """Find which of some rides, e.g. those just imported, hold a library best now.

    Route records are looked for only when there are at most 50 rides.

    Args:
        stores: The library's stores.
        query: The rides' ids.

    Returns:
        The rides holding a best, with those records.
    """
    return new_records_out(records.new_records(stores, query.ids))
