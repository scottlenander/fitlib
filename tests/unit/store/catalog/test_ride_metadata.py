"""Catalog contract: the details people add to rides (name, notes, effort, bike, tags).

Every test runs against each backend (see conftest).
"""

from __future__ import annotations

from dataclasses import replace
from datetime import timedelta

import pytest

from fitlib.models import (
    Filters,
    RideMeta,
)
from fitlib.store.interfaces import (
    BikeNotFound,
    CatalogStore,
    RideNotFound,
)
from tests.unit.factories import DEFAULT_START, make_ride
from tests.unit.store.catalog.helpers import GIANT, KICKR, add_bikes, at, ids


def test_update_meta_replaces_metadata_and_refreshes_search(catalog: CatalogStore):
    """Editing a ride replaces its metadata and makes it findable by the new text.

    Given: a ride with notes "windy" and tag "z2"; it is edited to a name, new notes, RPE 7,
    the Giant Contend 1 and tags "cobbles" and "race".
    Expect: the new metadata (tags sorted) is stored; searching "windy" no longer finds it;
    searching "cobbles", "contend" (the bike) or the new notes does.
    """
    add_bikes(catalog)
    ride = make_ride(meta=RideMeta(notes="windy", tags=("z2",)))
    catalog.add_ride(ride)
    new = RideMeta(name="Arenberg", notes="dry cobbles", rpe=7, bike_id=GIANT.id,
                   tags=("race", "cobbles"))  # fmt: skip

    catalog.update_meta(ride.id, new)
    loaded = catalog.get_ride(ride.id)

    assert loaded.meta == RideMeta("Arenberg", "dry cobbles", 7, GIANT.id, ("cobbles", "race"))
    assert ids(catalog.search(Filters(text="windy"))) == [], "old notes should not match"
    for query in ("cobbles", "contend", "dry"):
        assert ids(catalog.search(Filters(text=query))) == [ride.id], f"should find {query!r}"


def test_update_meta_errors(catalog: CatalogStore):
    """Editing an unknown ride, or setting an unknown bike, is an error.

    Given: one ride and no bikes.
    Expect: ``RideNotFound`` for an unknown ride; ``BikeNotFound`` for an unknown bike.
    """
    ride = make_ride()
    catalog.add_ride(ride)

    with pytest.raises(RideNotFound):
        catalog.update_meta("00000000-0000-0000-0000-000000000000", RideMeta())
    with pytest.raises(BikeNotFound):
        catalog.update_meta(ride.id, RideMeta(bike_id="no-such-bike"))


def test_update_metas_changes_several_rides_and_their_search(catalog: CatalogStore):
    """Several rides can be edited together.

    Given: two rides with no metadata; both get RPE 6, the Giant and tag "cobbles", the
    first also a name.
    Expect: each has its new metadata; searching "cobbles" finds both.
    """
    add_bikes(catalog)
    first = make_ride()
    second = make_ride(start=DEFAULT_START + timedelta(days=1))
    for ride in (first, second):
        catalog.add_ride(ride)
    shared = RideMeta(rpe=6, bike_id=GIANT.id, tags=("cobbles",))

    catalog.update_metas({first.id: replace(shared, name="Arenberg"), second.id: shared})

    assert catalog.get_ride(first.id).meta == replace(shared, name="Arenberg")
    assert catalog.get_ride(second.id).meta == shared
    assert set(ids(catalog.search(Filters(text="cobbles")))) == {first.id, second.id}


@pytest.mark.parametrize("bad", ["ride", "bike"])
def test_update_metas_changes_nothing_when_one_fails(catalog: CatalogStore, bad: str):
    """Editing several rides is all or nothing.

    Given: two rides edited together, the second edit naming an unknown ride or bike.
    Expect: ``RideNotFound`` or ``BikeNotFound``, and the first ride unchanged.
    """
    first = make_ride()
    second = make_ride(start=DEFAULT_START + timedelta(days=1))
    for ride in (first, second):
        catalog.add_ride(ride)
    other = "00000000-0000-0000-0000-000000000000" if bad == "ride" else second.id
    other_meta = RideMeta(bike_id="no-such-bike" if bad == "bike" else None)

    with pytest.raises(RideNotFound if bad == "ride" else BikeNotFound):
        catalog.update_metas({first.id: RideMeta(rpe=3), other: other_meta})

    assert catalog.get_ride(first.id).meta == RideMeta(), "the first ride should be unchanged"


@pytest.mark.parametrize(
    ("filters", "expected"),
    [
        (Filters(tags=("z2",)), ["monday", "tuesday"]),
        (Filters(tags=("z2", "race")), ["monday"]),
        (Filters(bike_id=GIANT.id), ["monday"]),
        (Filters(has_bike=False), ["wednesday"]),
        (Filters(has_bike=True), ["monday", "tuesday"]),
        (Filters(min_rpe=6), ["monday"]),
        (Filters(max_rpe=5), ["tuesday"]),
    ],
    ids=["tag", "every-tag", "bike", "no-bike", "has-bike", "min-rpe", "max-rpe"],
)
def test_metadata_filters(catalog: CatalogStore, filters: Filters, expected: list[str]):
    """Rides can be filtered by tags (all must match), bike, having a bike, and RPE.

    Given: Monday (Giant, RPE 8, tags z2 + race), Tuesday (Kickr, RPE 4, tag z2), Wednesday
    (no bike, no RPE, no tags).
    Expect: only the named days; rides without an RPE never match an RPE filter.
    """
    add_bikes(catalog)
    rides = {
        "monday": make_ride(
            start=at(0), meta=RideMeta(rpe=8, bike_id=GIANT.id, tags=("z2", "race"))
        ),
        "tuesday": make_ride(start=at(1), meta=RideMeta(rpe=4, bike_id=KICKR.id, tags=("z2",))),
        "wednesday": make_ride(start=at(2)),
    }
    for ride in rides.values():
        catalog.add_ride(ride)

    page = catalog.search(filters, descending=False)

    assert ids(page) == [rides[day].id for day in expected]


def test_bike_from_default_round_trips(catalog: CatalogStore):
    """Whether a bike came from a default is stored; without a bike it is always false.

    Given: a ride whose Giant came from a default; then its metadata replaced with no bike but
    the flag still set.
    Expect: the flag reads back true with the bike, and false once there is no bike.
    """
    add_bikes(catalog)
    ride = make_ride(meta=RideMeta(bike_id=GIANT.id, bike_from_default=True))
    catalog.add_ride(ride)

    with_bike = catalog.get_ride(ride.id).meta
    catalog.update_meta(ride.id, RideMeta(bike_from_default=True))
    without_bike = catalog.get_ride(ride.id).meta

    assert with_bike.bike_from_default
    assert not without_bike.bike_from_default, "no bike means nothing came from a default"
