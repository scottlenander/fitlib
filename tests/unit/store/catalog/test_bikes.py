"""Catalog contract: bikes, their totals and the default-bike timeline.

Every test runs against each backend (see conftest).
"""

from __future__ import annotations

from dataclasses import replace
from datetime import date

import pytest

from fitlib.models import (
    Bike,
    BikeDefault,
    BikeSlot,
    Filters,
    RideMeta,
)
from fitlib.store.interfaces import (
    AmbiguousBike,
    BikeNotFound,
    CatalogStore,
    DuplicateBike,
)
from tests.unit.factories import make_ride
from tests.unit.store.catalog.helpers import GIANT, GRAVEL, KICKR, add_bikes, at, ids


def test_bikes_are_listed_by_name_and_retired_ones_can_be_hidden(catalog: CatalogStore):
    """Bikes are listed alphabetically; retired bikes can be left out.

    Given: Kickr, Giant Revolt and Giant Contend 1 added in that order; then the Kickr
    retired.
    Expect: all three by name (Contend, Revolt, Kickr), and without the Kickr when retired
    bikes are hidden.
    """
    add_bikes(catalog)
    catalog.update_bike(replace(KICKR, retired=True))

    everything = catalog.list_bikes()
    active = catalog.list_bikes(include_retired=False)

    assert [b.name for b in everything] == ["Giant Contend 1", "Giant Revolt", "Kickr"]
    assert [b.name for b in active] == ["Giant Contend 1", "Giant Revolt"]
    assert catalog.get_bike(KICKR.id).retired


def test_bike_names_are_unique_ignoring_case(catalog: CatalogStore):
    """Two bikes can't share a name, even in different case, on add or rename.

    Given: the three test bikes; a new bike named "giant contend 1"; then the Kickr renamed
    to "GIANT REVOLT".
    Expect: ``DuplicateBike`` both times.
    """
    add_bikes(catalog)

    with pytest.raises(DuplicateBike):
        catalog.add_bike(Bike(id="b1000000-0000-4000-8000-000000000009", name="giant contend 1"))
    with pytest.raises(DuplicateBike):
        catalog.update_bike(replace(KICKR, name="GIANT REVOLT"))


@pytest.mark.parametrize(
    ("ref", "expected"),
    [("Giant Contend 1", "Giant Contend 1"), ("kickr", "Kickr"), ("giant c", "Giant Contend 1"),
     ("  KICK", "Kickr")],
    ids=["exact", "any-case", "prefix", "spaces-and-case"],
)  # fmt: skip
def test_resolve_bike_by_name_or_prefix(catalog: CatalogStore, ref: str, expected: str):
    """Bikes can be named exactly (any case) or by a unique start of the name.

    Given: Giant Contend 1, Giant Revolt and Kickr.
    Expect: each reference finds the named bike.
    """
    add_bikes(catalog)

    assert catalog.resolve_bike(ref).name == expected


def test_resolve_bike_errors(catalog: CatalogStore):
    """A bike reference must pick out exactly one bike.

    Given: Giant Contend 1, Giant Revolt and Kickr.
    Expect: "giant" is ambiguous (both Giants listed); "trek" and "" are not found.
    """
    add_bikes(catalog)

    with pytest.raises(AmbiguousBike) as ambiguous:
        catalog.resolve_bike("giant")
    with pytest.raises(BikeNotFound):
        catalog.resolve_bike("trek")
    with pytest.raises(BikeNotFound):
        catalog.resolve_bike("")

    assert ambiguous.value.candidates == ["Giant Contend 1", "Giant Revolt"]


def test_renaming_a_bike_refreshes_search(catalog: CatalogStore):
    """Rides are found by their bike's new name after a rename.

    Given: a ride on the Giant Contend 1; the bike renamed "Contend AR".
    Expect: searching "ar" finds the ride; searching "giant" doesn't.
    """
    add_bikes(catalog)
    ride = make_ride(meta=RideMeta(bike_id=GIANT.id))
    catalog.add_ride(ride)

    catalog.update_bike(replace(GIANT, name="Contend AR"))

    assert ids(catalog.search(Filters(text="ar"))) == [ride.id]
    assert ids(catalog.search(Filters(text="giant"))) == [], "the old name should not match"


def test_bike_totals_and_tag_counts(catalog: CatalogStore):
    """Totals per bike and counts per tag cover every ride.

    Given: two rides on the Giant (30 km, 1 h each; tags z2 and race / z2), one on the Kickr
    (no distance; tag z2), and one with no bike or tags.
    Expect: Giant 2 rides, 60 km, 2 h; Revolt 0; Kickr 1 ride, 0 km; tags race 1, z2 3.
    """
    add_bikes(catalog)
    catalog.add_ride(
        make_ride(start=at(0), moving_s=3600, meta=RideMeta(bike_id=GIANT.id, tags=("z2", "race")))
    )
    catalog.add_ride(
        make_ride(start=at(1), moving_s=3600, meta=RideMeta(bike_id=GIANT.id, tags=("z2",)))
    )
    catalog.add_ride(
        make_ride(start=at(2), distance_m=None, meta=RideMeta(bike_id=KICKR.id, tags=("z2",)))
    )
    catalog.add_ride(make_ride(start=at(3)))

    totals = {t.bike.name: (t.rides, t.distance_m, t.moving_s) for t in catalog.bike_totals()}
    tags = catalog.tag_counts()

    assert totals == {
        "Giant Contend 1": (2, 60_000.0, 7200),
        "Giant Revolt": (0, 0.0, 0),
        "Kickr": (1, 0.0, 3500),
    }
    assert tags == [("race", 1), ("z2", 3)]


def test_bike_default_entries(catalog: CatalogStore):
    """Default-bike entries are kept per slot and date; one can be replaced or removed.

    Given: outdoor defaults Giant from 2020-01-01 and Revolt from 2023-04-15, a Zwift default
    Kickr from 2020-01-01, an indoor "stop defaulting" entry from 2024-06-01; then the 2023
    outdoor entry replaced with the Giant, then removed.
    Expect: entries by slot then date; the replacement; and removal reported once.
    """
    add_bikes(catalog)
    entries = [
        BikeDefault(BikeSlot.OUTDOOR, date(2023, 4, 15), GRAVEL.id),
        BikeDefault(BikeSlot.ZWIFT, date(2020, 1, 1), KICKR.id),
        BikeDefault(BikeSlot.OUTDOOR, date(2020, 1, 1), GIANT.id),
        BikeDefault(BikeSlot.INDOOR, date(2024, 6, 1), None),
    ]
    for entry in entries:
        catalog.set_bike_default(entry)

    listed = catalog.bike_defaults()
    catalog.set_bike_default(BikeDefault(BikeSlot.OUTDOOR, date(2023, 4, 15), GIANT.id))
    replaced = [d for d in catalog.bike_defaults() if d.effective_from == date(2023, 4, 15)]
    removed = catalog.delete_bike_default(BikeSlot.OUTDOOR, date(2023, 4, 15))
    removed_again = catalog.delete_bike_default(BikeSlot.OUTDOOR, date(2023, 4, 15))

    assert listed == [entries[3], entries[2], entries[0], entries[1]], "by slot, then date"
    assert replaced == [BikeDefault(BikeSlot.OUTDOOR, date(2023, 4, 15), GIANT.id)]
    assert (removed, removed_again) == (True, False)
    with pytest.raises(BikeNotFound):
        catalog.set_bike_default(BikeDefault(BikeSlot.ZWIFT, date(2025, 1, 1), "no-such-bike"))
