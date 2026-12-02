"""Bike services: tidy names, changes, the default timeline and backfilling rides."""

from __future__ import annotations

from datetime import date

import pytest

from fitlib.metadata import KEEP
from fitlib.models import Bike, BikeDefault, BikeKind, BikeSlot, Filters, RideMeta
from fitlib.services import bikes
from fitlib.services.bikes import NO_BIKE, backfill_bikes
from fitlib.services.errors import DefaultNotFound, EmptyBikeName
from fitlib.store.memory import MemoryCatalog
from tests.unit.conftest import ImportedLibrary

GIANT = Bike(id="b1000000-0000-4000-8000-000000000001", name="Giant Contend 1")
TARMAC = Bike(id="b1000000-0000-4000-8000-000000000002", name="Tarmac SL7")
KICKR = Bike(id="b1000000-0000-4000-8000-000000000003", name="Kickr")


def set_up_bikes(lib: ImportedLibrary) -> None:
    """Add three bikes and dated defaults: outdoor Giant then Tarmac from 10 Aug; Zwift Kickr.

    Args:
        lib: The imported library (rides 2-24 Aug 2025).
    """
    for bike in (GIANT, TARMAC, KICKR):
        lib.catalog.add_bike(bike)
    lib.catalog.set_bike_default(BikeDefault(BikeSlot.OUTDOOR, date(2025, 1, 1), GIANT.id))
    lib.catalog.set_bike_default(BikeDefault(BikeSlot.OUTDOOR, date(2025, 8, 10), TARMAC.id))
    lib.catalog.set_bike_default(BikeDefault(BikeSlot.ZWIFT, date(2025, 1, 1), KICKR.id))


def test_backfill_follows_the_dated_defaults(imported: ImportedLibrary):
    """Rides without a bike get the default for their kind and date.

    Given: the imported fixtures (no bikes yet): outdoor rides on 5 and 9 Aug and on 11, 12,
    16, 23 and 24 Aug; a Zwift ride on 2 Aug; a Garmin indoor ride with no indoor default.
    Expect: Giant on 2 rides, Tarmac on 5, Kickr on 1; the indoor ride stays without a bike.
    """
    set_up_bikes(imported)

    assigned = backfill_bikes(imported.catalog)

    assert dict(assigned) == {GIANT.id: 2, TARMAC.id: 5, KICKR.id: 1}
    without = imported.catalog.search(Filters(has_bike=False)).items
    assert [r.source_name for r in without] == ["garmin_indoor_no_hr.fit"], (
        "only the indoor ride, which has no default, should be left without a bike"
    )


def test_backfill_never_overwrites_a_bike_set_by_hand(imported: ImportedLibrary):
    """A bike chosen by the user stays, even if the default would differ.

    Given: the 5 Aug outdoor ride set by hand to the Tarmac (not from a default; the default
    then is the Giant).
    Expect: the Giant is backfilled on 1 ride, not 2; the 5 Aug ride keeps the Tarmac.
    """
    set_up_bikes(imported)
    ride = imported.ride("garmin_nord_intervals_5x4.fit")
    imported.catalog.update_meta(ride.id, RideMeta(bike_id=TARMAC.id))

    assigned = backfill_bikes(imported.catalog)

    assert assigned[GIANT.id] == 1
    assert imported.catalog.get_ride(ride.id).meta.bike_id == TARMAC.id


def test_dry_run_changes_nothing_and_repeat_finds_nothing(imported: ImportedLibrary):
    """A dry run only counts; running twice changes nothing the second time.

    Given: the defaults; a dry run, then a real run, then another real run.
    Expect: the dry run reports 8 rides and leaves 9 without a bike; the second real run
    assigns nothing.
    """
    set_up_bikes(imported)

    planned = backfill_bikes(imported.catalog, dry_run=True)
    untouched = imported.catalog.search(Filters(has_bike=False)).total
    backfill_bikes(imported.catalog)
    again = backfill_bikes(imported.catalog)

    assert sum(planned.values()) == 8
    assert untouched == 9, "a dry run should not change any ride"
    assert not again, "nothing should be left to backfill"


def test_backfill_without_defaults_does_nothing(imported: ImportedLibrary):
    """With no defaults set, there is nothing to backfill.

    Given: the imported fixtures and no default bikes.
    Expect: an empty result.
    """
    assert not backfill_bikes(imported.catalog)


def test_backfill_moves_default_bikes_when_older_defaults_are_added(imported: ImportedLibrary):
    """Bikes that came from a default follow the defaults when they change.

    Given: the fixtures imported while Scott Addict was the outdoor default from 2000 (so
    every outdoor ride got it as a default); then the Giant added as outdoor default from 2000
    and Scott moved to start on 10 Aug 2025; then a backfill.
    Expect: the 5 and 9 Aug outdoor rides move to the Giant (2 rides); rides from 10 Aug keep
    Scott Addict; all still marked as default bikes.
    """
    scott = Bike(id="b1000000-0000-4000-8000-000000000004", name="Scott Addict")
    imported.catalog.add_bike(scott)
    imported.catalog.add_bike(GIANT)
    imported.catalog.set_bike_default(BikeDefault(BikeSlot.OUTDOOR, date(2000, 1, 1), scott.id))
    backfill_bikes(imported.catalog)
    imported.catalog.set_bike_default(BikeDefault(BikeSlot.OUTDOOR, date(2000, 1, 1), GIANT.id))
    imported.catalog.set_bike_default(BikeDefault(BikeSlot.OUTDOOR, date(2025, 8, 10), scott.id))

    changed = backfill_bikes(imported.catalog)
    early = imported.ride("garmin_nord_intervals_5x4.fit").meta
    late = imported.ride("garmin_nord_smart_recording.fit").meta

    assert dict(changed) == {GIANT.id: 2}, "only the two rides before 10 Aug should move"
    assert (early.bike_id, early.bike_from_default) == (GIANT.id, True)
    assert (late.bike_id, late.bike_from_default) == (scott.id, True)


def test_backfill_clears_default_bikes_no_default_covers(imported: ImportedLibrary):
    """A default bike is removed again when no default applies to the ride any more.

    Given: the defaults backfilled; then the Zwift default deleted.
    Expect: the Zwift ride's Kickr is cleared (counted under "none").
    """
    set_up_bikes(imported)
    backfill_bikes(imported.catalog)
    imported.catalog.delete_bike_default(BikeSlot.ZWIFT, date(2025, 1, 1))

    changed = backfill_bikes(imported.catalog)

    assert dict(changed) == {NO_BIKE: 1}
    assert imported.ride("2025-08-02-08-29-42.fit").meta.bike_id is None


def test_bike_names_are_tidied_and_must_not_be_empty():
    """Spaces around and inside a bike name are tidied; a blank name is refused.

    Given: A name with extra spaces, then a name of spaces.
    Expect: The tidied name is saved; ``EmptyBikeName`` for the blank one.
    """
    catalog = MemoryCatalog()

    bike = bikes.add_bike(catalog, "  Giant   Contend 1 ", BikeKind.ROAD)

    assert catalog.get_bike(bike.id).name == "Giant Contend 1"
    with pytest.raises(EmptyBikeName):
        bikes.add_bike(catalog, "   ")


def test_changing_a_bike_keeps_what_isnt_changed():
    """Only the parts of a bike given are changed.

    Given: A road bike, renamed, then retired, then its kind cleared.
    Expect: Each step keeps the other parts.
    """
    catalog = MemoryCatalog()
    bike = bikes.add_bike(catalog, "Old name", BikeKind.ROAD)

    renamed = bikes.change_bike(catalog, bike, name="New name")
    retired = bikes.change_bike(catalog, renamed, retired=True)
    no_kind = bikes.change_bike(catalog, retired, kind=None)

    assert (renamed.name, renamed.kind, renamed.retired) == ("New name", BikeKind.ROAD, False)
    assert (retired.name, retired.kind, retired.retired) == ("New name", BikeKind.ROAD, True)
    assert (no_kind.kind, bikes.change_bike(catalog, no_kind, kind=KEEP).kind) == (None, None)


def test_the_default_timeline_names_bikes_and_removing_needs_an_entry():
    """Default entries come with their bikes; removing one that isn't there is an error.

    Given: A Zwift default from 1 Aug 2025, and one that stops defaulting from 1 Sep.
    Expect: The timeline names the bike, then none; removing a 2 Aug entry is
        ``DefaultNotFound`` saying which.
    """
    catalog = MemoryCatalog()
    bike = bikes.add_bike(catalog, "Trainer bike")
    bikes.set_default(catalog, BikeDefault(BikeSlot.ZWIFT, date(2025, 8, 1), bike.id))
    bikes.set_default(catalog, BikeDefault(BikeSlot.ZWIFT, date(2025, 9, 1), None))

    timeline = bikes.default_timeline(catalog)

    assert [d.bike for d in timeline] == [bike, None]
    assert bikes.current_defaults(catalog) == {BikeSlot.ZWIFT: None}
    with pytest.raises(DefaultNotFound, match="No zwift default starts on 2025-08-02"):
        bikes.remove_default(catalog, BikeSlot.ZWIFT, date(2025, 8, 2))


def test_backfill_names_the_bikes_rides_gain(imported: ImportedLibrary):
    """Backfilling reports each bike with how many rides it would get.

    Given: The fixture library and a Zwift default bike from 2025.
    Expect: The bike gains the one Zwift ride, in a dry run and for real; a second run
        changes nothing.
    """
    bike = bikes.add_bike(imported.catalog, "Trainer bike")
    bikes.set_default(imported.catalog, BikeDefault(BikeSlot.ZWIFT, date(2025, 1, 1), bike.id))

    preview = bikes.backfill(imported.catalog, dry_run=True)
    done = bikes.backfill(imported.catalog)

    assert preview == done == [(bike, 1)]
    assert bikes.backfill(imported.catalog) == [], "Nothing should be left to change"
