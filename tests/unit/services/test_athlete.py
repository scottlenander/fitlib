"""Athlete services: today's values and threshold, and removing history entries."""

from __future__ import annotations

from datetime import date

import pytest

from fitlib.metrics.load import ThresholdSource
from fitlib.models import AthleteEntry
from fitlib.services import athlete
from fitlib.services.errors import AthleteEntryNotFound
from fitlib.store.memory import MemoryCatalog


def test_athlete_today_gathers_history_values_and_threshold():
    """Today's athlete view has the history oldest first and the values in effect.

    Given: A 2026 entry with FTP, then a 2025 entry with weight and threshold heart rate.
    Expect: History oldest first; today's values combine both; the set threshold.
    """
    catalog = MemoryCatalog()
    catalog.set_athlete_entry(AthleteEntry(date(2026, 1, 1), ftp=250))
    catalog.set_athlete_entry(AthleteEntry(date(2025, 1, 1), weight_kg=70.0, threshold_hr=165))

    now = athlete.athlete_today(catalog, date(2026, 6, 1))

    assert [e.effective_from for e in now.history] == [date(2025, 1, 1), date(2026, 1, 1)]
    assert (now.values.ftp, now.values.weight_kg) == (250, 70.0)
    assert (now.threshold_hr, now.threshold_source) == (165, ThresholdSource.SET)


def test_removing_an_athlete_entry_needs_one():
    """Removing an entry on a day without one is an error saying which day.

    Given: An empty history.
    Expect: ``AthleteEntryNotFound`` naming the day.
    """
    with pytest.raises(AthleteEntryNotFound, match="No athlete entry on 2025-08-01"):
        athlete.remove_entry(MemoryCatalog(), date(2025, 8, 1))
