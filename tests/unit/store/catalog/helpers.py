"""Helpers the catalog contract tests share."""

from __future__ import annotations

from datetime import datetime, timedelta

from fitlib.models import Bike, BikeKind
from fitlib.store.interfaces import CatalogStore
from tests.unit.factories import DEFAULT_START


def ids(page) -> list[str]:
    """Get the ride ids on a page of search results.

    Args:
        page: The page.

    Returns:
        The ids, in result order.
    """
    return [ride.id for ride in page.items]


def at(days: int) -> datetime:
    """A time a number of days after the default ride start (2 Aug 2025, 06:30 UTC).

    Args:
        days: Days to add.

    Returns:
        The time, in UTC.
    """
    return DEFAULT_START + timedelta(days=days)


GIANT = Bike(id="b1000000-0000-4000-8000-000000000001", name="Giant Contend 1", kind=BikeKind.ROAD)


GRAVEL = Bike(id="b1000000-0000-4000-8000-000000000002", name="Giant Revolt", kind=BikeKind.GRAVEL)


KICKR = Bike(id="b1000000-0000-4000-8000-000000000003", name="Kickr", kind=BikeKind.TRAINER)


def add_bikes(catalog: CatalogStore) -> None:
    """Add the three test bikes.

    Args:
        catalog: The catalog to add them to.
    """
    for bike in (KICKR, GRAVEL, GIANT):
        catalog.add_bike(bike)
