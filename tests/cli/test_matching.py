"""``fitlib similar``, ``compare`` and ``progress``."""

from __future__ import annotations

import re
from pathlib import Path

import pytest

from fitlib.config import Config
from fitlib.store.factory import open_stores
from tests.cli.conftest import ride_id_on, ride_ids, run, table_rows


def test_similar_lists_rides_on_the_same_route(imported: Path):
    """``fitlib similar`` lists the other rides on a ride's route, with their overlap.

    Given: the interval ride, on the Nord loop like the 5 other outdoor fixture rides.
    Expect: those 5 rides, each "100%" and "same".
    """
    ride_id = ride_id_on(imported, "2025-08-05")

    result = run(imported, "similar", ride_id)

    assert result.exit_code == 0, result.output
    assert "Rides on the route of Garmin 2025-08-05 19:00" in result.output
    assert len(ride_ids(result.output)) == 5
    assert result.output.count("100%") == 5 and result.output.count(" same ") == 5


def test_similar_efforts(imported: Path):
    """``--effort`` lists rides with a similar effort, most similar first.

    Given: the 25-minute export ride, with ``--limit 2``.
    Expect: 2 rides, the 30-minute ride at 180 W first.
    """
    ride_id = ride_id_on(imported, "2025-08-24")

    result = run(imported, "similar", ride_id, "--effort", "--limit", "2")

    assert result.exit_code == 0, result.output
    assert "Similar efforts to Garmin 2025-08-24 09:00" in result.output
    rows = [line for line in result.output.splitlines() if re.match(r"^\s*[0-9a-f]{8}\s", line)]
    assert len(rows) == 2
    assert "Garmin 2025-08-12 20:00" in rows[0], "the closest effort should come first"


@pytest.mark.parametrize(
    ("day", "message"),
    [
        ("2025-08-02", "No other rides share the route of Zwift 2025-08-02 08:30"),
        ("2025-08-19", "has no GPS positions, so it has no route to match"),
    ],
    ids=["alone-on-route", "no-gps"],
)
def test_similar_without_matches(imported: Path, day: str, message: str):
    """Rides alone on their route, or without GPS, say so.

    Given: the Zwift ride (alone in Watopia) and the indoor ride (no GPS).
    Expect: a message saying why there's nothing to list.
    """
    result = run(imported, "similar", ride_id_on(imported, day))

    assert result.exit_code == 0, result.output
    assert message in result.output


def test_similar_points_older_rides_to_recompute(imported: Path, tmp_path: Path):
    """A ride imported before routes were recorded is pointed at ``fitlib recompute``.

    Given: the interval ride marked as computed by version 2 with no route cells.
    Expect: a message to run ``fitlib recompute``.
    """
    ride_id = ride_id_on(imported, "2025-08-05")
    with open_stores(Config(library=tmp_path / "library")) as stores:
        ride = stores.catalog.get_ride(stores.catalog.resolve_id(ride_id))
        stores.catalog.replace_summary(ride.id, ride.summary, metrics_version=2)

    result = run(imported, "similar", ride_id)

    assert "run `fitlib recompute`" in result.output


def test_compare_prints_figures_side_by_side(imported: Path):
    """``fitlib compare`` prints one column per ride and one row per figure.

    Given: the two exported rides, in metric.
    Expect: both ids as column heads, both names, and rows for distance, NP, TSS and the
    best 20 minutes.
    """
    a, b = ride_id_on(imported, "2025-08-23"), ride_id_on(imported, "2025-08-24")

    result = run(imported, "compare", a, b, "--units", "metric")

    assert result.exit_code == 0, result.output
    assert a in result.output and b in result.output
    assert "Garmin 2025-08-23 09:00" in result.output
    assert "Garmin 2025-08-24 09:00" in result.output
    for row in ("Distance", "NP", "TSS", "Best 20 min"):
        assert re.search(rf"^\s*{row}\s", result.output, re.MULTILINE), f"should have {row}"
    assert " km" in result.output, "should show distance in kilometres"


@pytest.mark.parametrize(
    ("days", "message"),
    [
        (["2025-08-23"], "Compare 2 to 4 rides; got 1"),
        (["2025-08-23", "2025-08-23"], "same ride is given more than once"),
    ],
    ids=["one-ride", "same-ride-twice"],
)
def test_compare_needs_two_to_four_different_rides(imported: Path, days: list[str], message):
    """One ride, or the same ride twice, is an error.

    Given: one ride id, or one id given twice.
    Expect: exit code 2 and a message saying what's wrong.
    """
    ids = [ride_id_on(imported, day) for day in days]

    result = run(imported, "compare", *ids)

    assert result.exit_code == 2
    assert message in result.output


def test_progress_lists_the_route_oldest_first(imported: Path):
    """``fitlib progress`` lists every ride on the route, marking the one asked about.

    Given: the 12 Aug ride on the Nord loop, which 6 fixture rides lap.
    Expect: 6 rows from 5 to 24 Aug, the 12 Aug one marked "this ride".
    """
    result = run(imported, "progress", ride_id_on(imported, "2025-08-12"))

    assert result.exit_code == 0, result.output
    rows = table_rows(result.output, r"2025-\d\d-\d\d")
    assert [r.split()[0] for r in rows] == [
        "2025-08-05",
        "2025-08-09",
        "2025-08-12",
        "2025-08-16",
        "2025-08-23",
        "2025-08-24",
    ]
    assert [r.split()[0] for r in rows if "this ride" in r] == ["2025-08-12"]


@pytest.mark.parametrize(
    ("day", "message"),
    [
        ("2025-08-02", "No other rides on this route yet."),
        ("2025-08-19", "has no GPS positions, so it has no route to follow"),
    ],
    ids=["alone-on-route", "no-gps"],
)
def test_progress_without_other_rides(imported: Path, day: str, message: str):
    """A ride alone on its route, or without GPS, says so.

    Given: the Zwift ride (alone in Watopia) and the indoor ride (no GPS).
    Expect: a message saying why there's nothing more to list.
    """
    result = run(imported, "progress", ride_id_on(imported, day))

    assert result.exit_code == 0, result.output
    assert message in result.output
