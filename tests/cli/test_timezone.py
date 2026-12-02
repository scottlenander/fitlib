"""``fitlib timezone``."""

from __future__ import annotations

from pathlib import Path

import pytest

from tests.cli.conftest import run


def test_timezone_shows_sets_and_clears_the_default(imported: Path):
    """``fitlib timezone`` shows the default, sets it, and clears it.

    Given: the imported fixtures, where only the Wahoo ride has no time zone of its own.
    Expect: "none (UTC)" at first; set to New York with 1 ride updated; shown afterwards;
        cleared back to none, updating it again.
    """
    shown = run(imported, "timezone")
    set_ = run(imported, "timezone", "America/New_York")
    after = run(imported, "timezone")
    cleared = run(imported, "timezone", "--clear")

    assert shown.exit_code == 0 and "Default time zone: none (UTC)" in shown.output
    assert "Default time zone: America/New_York. Updated 1 ride." in set_.output
    assert "Default time zone: America/New_York" in after.output
    assert "Default time zone: none (UTC). Updated 1 ride." in cleared.output


@pytest.mark.parametrize(
    ("args", "message"),
    [
        (["Mars/Olympus_Mons"], "Unknown time zone 'Mars/Olympus_Mons'"),
        (["Europe/Paris", "--clear"], "Give a time zone or --clear, not both"),
    ],
    ids=["unknown-zone", "zone-and-clear"],
)
def test_timezone_refuses_bad_input(imported: Path, args: list[str], message: str):
    """An unknown zone, or a zone with --clear, is an error.

    Given: each bad combination.
    Expect: exit code 2 and a message saying what's wrong.
    """
    result = run(imported, "timezone", *args)

    assert result.exit_code == 2
    assert message in result.output
