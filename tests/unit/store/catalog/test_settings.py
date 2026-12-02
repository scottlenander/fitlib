"""Catalog contract: library settings.

Every test runs against each backend (see conftest).
"""

from __future__ import annotations

from fitlib.store.interfaces import (
    CatalogStore,
)


def test_settings_are_set_read_and_cleared(catalog: CatalogStore):
    """A library setting holds one value per key until cleared.

    Given: an empty catalog.
    Expect: nothing at first; the latest value after setting twice; nothing after clearing.
    """
    before = catalog.get_setting("default_time_zone")
    catalog.set_setting("default_time_zone", "Europe/Paris")
    catalog.set_setting("default_time_zone", "Asia/Tokyo")
    after_set = catalog.get_setting("default_time_zone")
    catalog.set_setting("default_time_zone", None)

    assert before is None
    assert after_set == "Asia/Tokyo"
    assert catalog.get_setting("default_time_zone") is None
