"""``fitlib recompute``."""

from __future__ import annotations

from pathlib import Path

import pytest

from fitlib.cli import EXIT_ERROR
from fitlib.services.recompute import Recomputer, RecomputeReport
from tests.cli.conftest import ride_prefix, run


def test_recompute_when_up_to_date_and_for_one_ride(imported: Path):
    """``fitlib recompute`` does nothing when every ride is current, and can redo one ride.

    Given: a freshly imported library.
    Expect: "Every ride is up to date." with no arguments; "Recomputed 1, failed 0." for one
    ride by prefix; an error (exit 2) for an unknown prefix.
    """
    nothing = run(imported, "recompute")
    one = run(imported, "recompute", ride_prefix(imported, "2025-08-12", "2025-08-13"))
    unknown = run(imported, "recompute", "ffffffff")

    assert "Every ride is up to date." in nothing.output
    assert "Recomputed 1, failed 0." in one.output
    assert unknown.exit_code == EXIT_ERROR


def test_recompute_says_when_rides_were_deleted_meanwhile(
    imported: Path, monkeypatch: pytest.MonkeyPatch
):
    """``fitlib recompute`` says how many rides went while it ran, without failing.

    Given: a recompute whose report has one ride gone (deleted from the browser app meanwhile).
    Expect: "1 ride was deleted meanwhile, so skipped." and exit code 0.
    """
    ride_id = ride_prefix(imported, "2025-08-12", "2025-08-13")

    def run_gone(self, ride_ids, on_progress=None, should_stop=None):
        return RecomputeReport(gone=list(ride_ids))

    monkeypatch.setattr(Recomputer, "run", run_gone)
    result = run(imported, "recompute", ride_id)

    assert "1 ride was deleted meanwhile, so skipped." in result.output
    assert result.exit_code == 0, "a deleted ride should not count as a failure"
