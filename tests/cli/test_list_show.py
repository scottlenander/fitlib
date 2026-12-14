"""``fitlib list``, ``show`` and ``tags``: filters, figures, units, worlds and records."""

from __future__ import annotations

import re
from pathlib import Path

import pytest

from fitlib.cli import EXIT_ERROR
from tests.cli.conftest import ride_ids, ride_prefix, run


def test_list_shows_newest_first(imported: Path):
    """``fitlib list`` shows rides newest first with their figures and a count.

    Given: the imported fixture library.
    Expect: 9 rows, the newest (24 Aug) first and the Zwift ride (2 Aug) last, and
    "Showing 1–9 of 9."
    """
    result = run(imported, "list")
    lines = [line for line in result.output.splitlines() if re.match(r"^\s*[0-9a-f]{8}\s", line)]

    assert len(lines) == 9
    assert "2025-08-24" in lines[0], "the newest ride should be first"
    assert "Zwift 2025-08-02 08:30" in lines[-1]
    assert "Showing 1–9 of 9." in result.output
    assert result.exit_code == 0


@pytest.mark.parametrize(
    ("args", "expected_rows"),
    [
        (["--source", "zwift"], 1),
        (["--indoor"], 2),
        (["--outdoor", "--min-minutes", "40"], 2),
        (["--since", "2025-08-20"], 2),
        (["--text", "edge"], 7),
        (["--limit", "3", "--offset", "7"], 2),
    ],
    ids=["source", "indoor", "outdoor-long", "since", "text", "page"],
)
def test_list_filters(imported: Path, args: list[str], expected_rows: int):
    """Each ``list`` option narrows or pages the results.

    Given: the imported library: 1 Zwift ride, 7 Garmin rides (1 indoor; 2 outdoor rides of
    40 min or more; 2 rides on or after 20 Aug) and 1 Wahoo ride (outdoor, 25 min).
    Expect: the stated number of rows for each option.
    """
    result = run(imported, "list", *args)

    assert len(ride_ids(result.output)) == expected_rows
    assert result.exit_code == 0


def test_list_with_no_matches(imported: Path):
    """A search that finds nothing says so.

    Given: a text search for a word no ride contains.
    Expect: "No rides found." and exit code 0.
    """
    result = run(imported, "list", "--text", "tourmalet")

    assert "No rides found." in result.output
    assert result.exit_code == 0


def test_show_prints_a_readable_summary(imported: Path):
    """``fitlib show`` prints a ride by short id: when, device, figures and laps.

    Given: the interval ride, referred to by the first 6 characters of its id.
    Expect: its name, local start time (19:00 CEST), device, riding time, power, and a laps
    table with 12 laps.
    """
    listing = run(imported, "list", "--since", "2025-08-05", "--until", "2025-08-06")
    prefix = ride_ids(listing.output)[0][:6]

    result = run(imported, "show", prefix)

    assert "Garmin 2025-08-05 19:00" in result.output
    assert "Tue 05 Aug 2025, 19:00" in result.output, "start time should be local (CEST)"
    assert "Garmin Edge 540" in result.output
    assert "187 W avg, 300 W max" in result.output
    assert "Laps" in result.output
    assert re.search(r"^\s*│?\s*12\s", result.output, flags=re.MULTILINE), "12 laps listed"
    assert result.exit_code == 0


def test_show_unknown_ride_is_an_error(imported: Path):
    """Asking for a ride that doesn't exist is an error.

    Given: an id prefix no ride has.
    Expect: "No ride matches" and exit code 2.
    """
    result = run(imported, "show", "ffffffff")

    assert "No ride matches 'ffffffff'" in result.output
    assert result.exit_code == EXIT_ERROR


def test_show_prints_training_zones_and_best_efforts(imported: Path):
    """``fitlib show`` adds training figures, zones and best efforts once an FTP is set.

    Given: FTP 250 W, 165 lb and max HR 190 from 10 Aug; the 12 Aug ride (30 min, 180 W).
    Expect: "Training (FTP 250 W)", NP 180 W, IF 0.72, TSS 26, TSS/hr 52, W/kg, power and heart-rate
    zone tables, and best efforts.
    """
    run(imported, "athlete", "set", "--from", "2025-08-10", "--ftp", "250", "--weight", "165",
        "--max-hr", "190")  # fmt: skip

    result = run(imported, "show", ride_prefix(imported, "2025-08-12", "2025-08-13"))

    assert "Training (FTP 250 W)" in result.output
    assert re.search(r"Normalized Power\s+180 W", result.output)
    assert re.search(r"Intensity Factor\s+0.72", result.output)
    assert re.search(r"TSS\s+26\b", result.output)
    assert re.search(r"TSS/hr\s+52\b", result.output)
    assert "W/kg" in result.output
    assert "Power zones" in result.output and "Heart-rate zones" in result.output
    assert re.search(r"20 min\s+180 W", result.output), "best 20 min should be 180 W"


def test_show_marks_an_estimated_ftp(imported: Path):
    """Without an FTP for the ride's date, ``show`` says the FTP is estimated.

    Given: no athlete history; the 2 Aug Zwift ride (60 min at 200 W).
    Expect: "Training (estimated FTP 190 W)" and TSS 111; no W/kg row (no weight set).
    """
    result = run(imported, "show", ride_prefix(imported, "2025-08-02", "2025-08-03"))

    assert "Training (estimated FTP 190 W)" in result.output
    assert re.search(r"TSS\s+111\b", result.output)
    assert "W/kg" not in result.output, "without a weight there is no W/kg"


@pytest.mark.parametrize(
    ("units", "distance", "climbing"),
    [(None, "10.0 mi", "222 ft"), ("metric", "16.1 km", "68 m")],
    ids=["imperial-default", "metric"],
)
def test_show_units(imported: Path, units: str | None, distance: str, climbing: str):
    """Distances and climbing are imperial by default and metric with ``--units metric``.

    Given: the 12 Aug ride (16.1 km, 68 m of climbing).
    Expect: 10.0 mi and 222 ft (67.7 m) by default; 16.1 km and 68 m in metric.
    """
    args = ["--units", units] if units else []

    result = run(imported, "show", ride_prefix(imported, "2025-08-12", "2025-08-13"), *args)

    assert re.search(rf"Distance\s+{distance}", result.output)
    assert re.search(rf"Climbing\s+{climbing}", result.output)


def test_list_shows_tss_and_marks_estimates(imported: Path):
    """``fitlib list`` has a TSS column; TSS from an estimated FTP is starred and explained.

    Given: FTP 250 from 10 Aug; the 12 Aug ride (TSS 26) and the 2 Aug ride (estimated, 111).
    Expect: "26" unstarred, "111*" starred, and the footnote.
    """
    run(imported, "athlete", "set", "--from", "2025-08-10", "--ftp", "250")

    result = run(imported, "list")

    assert re.search(r"2025-08-12 .* 26 ", result.output), "set FTP: plain TSS"
    assert re.search(r"2025-08-02 .* 111\* ", result.output), "estimated FTP: starred TSS"
    assert "* TSS from an estimated FTP" in result.output


def test_rides_without_power_show_tss_from_heart_rate(imported: Path):
    """``list`` and ``show`` mark TSS from heart rate, starred when the threshold isn't set.

    Given: born 1980, no threshold set; the 16 Aug ride (no power, 45 min at 132 bpm), after
    hard efforts that give a threshold of 147 bpm (ahead of the age's 159).
    Expect: ``list`` shows "60 HR*" (0.75 x (132 / 147)² x 100 = 60.5) with the note;
    ``show`` gives TSS/hr 81 (60.5 / 0.75 h) and the threshold 147 bpm, from your rides.
    """
    run(imported, "athlete", "born", "1980")

    listed = run(imported, "list")
    shown = run(imported, "show", ride_prefix(imported, "2025-08-16", "2025-08-17"))

    assert re.search(r"2025-08-16 .* 60 HR\* ", listed.output)
    assert (
        "HR: TSS from heart rate, as the ride has no power (* threshold heart rate not set: "
        "from your rides or your age)." in listed.output
    )
    assert re.search(r"TSS\s+60\b", shown.output)
    assert re.search(r"TSS/hr\s+81\b", shown.output)
    assert "Training (from heart rate, no power)" in shown.output
    assert re.search(r"Threshold heart rate\s+147 bpm \(from your rides\)", shown.output)


def test_show_names_the_zwift_world_and_where_the_time_came_from(imported: Path):
    """``show`` gives a Zwift ride's world, and says where each ride's local time came from.

    Given: the 2 Aug Zwift ride (Watopia, dated by its file name) and the 12 Aug Garmin ride.
    Expect: "Watopia" and "Local time from the file name." for the first; "Local time from the
    device." and no world for the second.
    """
    zwift = run(imported, "show", ride_prefix(imported, "2025-08-02", "2025-08-03"))
    garmin = run(imported, "show", ride_prefix(imported, "2025-08-12", "2025-08-13"))

    assert " · Watopia · indoor" in zwift.output
    assert "Local time from the file name." in zwift.output
    assert "Local time from the device." in garmin.output
    assert "Watopia" not in garmin.output


def test_show_explains_utc_and_the_default_time_zone(imported: Path):
    """A ride without a time zone is in UTC until a default is set, which ``show`` names.

    Given: the ride whose file has no time zone (02:00 UTC on 11 Aug); then the default set
    to New York.
    Expect: first the UTC note pointing at ``fitlib timezone``; then the default named.
    """
    prefix = ride_prefix(imported, "2025-08-11", "2025-08-12")

    before = run(imported, "show", prefix)
    run(imported, "timezone", "America/New_York")
    after = run(imported, "show", prefix)

    assert "Shown in UTC: the file doesn't say where it was ridden." in before.output
    assert "Time zone: your default (America/New York), as the file doesn't say." in after.output


@pytest.mark.parametrize(
    ("args", "found"),
    [(["--world", "watopia"], True), (["--world", "london"], False)],
    ids=["watopia", "london"],
)
def test_list_by_world(imported: Path, args: list[str], found: bool):
    """``list --world`` finds Zwift rides in that world.

    Given: the fixture library, whose one Zwift ride is in Watopia.
    Expect: the 2 Aug ride for Watopia; no rides for London.
    """
    result = run(imported, "list", *args)

    assert ("2025-08-02" in result.output) is found
    assert ("No rides found." in result.output) is not found


@pytest.mark.parametrize(
    ("args", "message"),
    [(["--world", "atlantis"], "No Zwift world called 'atlantis'"),
     (["--world", "watopia", "--source", "garmin"], "Zwift worlds are for Zwift rides")],
    ids=["unknown", "other-source"],
)  # fmt: skip
def test_list_refuses_bad_worlds(imported: Path, args: list[str], message: str):
    """An unknown world, or a world with another source, is an error.

    Given: "atlantis"; Watopia with ``--source garmin``.
    Expect: the reason, and exit code 2.
    """
    result = run(imported, "list", *args)

    assert message in result.output
    assert result.exit_code == EXIT_ERROR


def test_tags_and_list_filters(imported: Path):
    """``fitlib tags`` counts tags; ``list`` filters by tag, bike, effort and bike name text.

    Given: the Giant on the 12 Aug ride with RPE 8 and tags race and z2; the 9 Aug ride with
    RPE 4 and tag z2.
    Expect: tags race 1, z2 2; ``--tag z2 --tag race`` and ``--min-rpe 6`` find 12 Aug;
    ``--max-rpe 5`` finds 9 Aug; ``--bike giant`` and the text "contend" find 12 Aug.
    """
    run(imported, "bikes", "add", "Giant Contend 1")
    aug12 = ride_prefix(imported, "2025-08-12", "2025-08-13")
    aug9 = ride_prefix(imported, "2025-08-09", "2025-08-10")
    run(imported, "edit", aug12, "--bike", "giant", "--rpe", "8", "--tag", "race", "--tag", "z2")
    run(imported, "edit", aug9, "--rpe", "4", "--tag", "z2")

    counts = run(imported, "tags")

    def found(*args: str) -> list[str]:
        """Id prefixes of the rides ``list`` shows with these options."""
        return [i[:6] for i in ride_ids(run(imported, "list", *args).output)]

    assert re.search(r"race\s+1", counts.output) and re.search(r"z2\s+2", counts.output)
    assert found("--tag", "z2", "--tag", "race") == [aug12]
    assert found("--min-rpe", "6") == [aug12]
    assert found("--max-rpe", "5") == [aug9]
    assert found("--bike", "giant") == [aug12]
    assert found("--text", "contend") == [aug12], "rides are found by their bike's name"


def test_show_prints_records(imported: Path):
    """``fitlib show`` ends with the ride's records and what they beat.

    Given: the intervals ride (5 Aug) and the 9 Aug ride on the same loop.
    Expect: four power bests up from the Zwift ride's 200 W; the fastest of 6 rides on the
    loop, up from the intervals ride.
    """
    listing = run(imported, "list", "--since", "2025-08-05", "--until", "2025-08-10")
    later, intervals = ride_ids(listing.output)

    power = run(imported, "show", intervals).output
    route = run(imported, "show", later).output

    assert "Records" in power
    assert "Best ever 20 min power: 228 W, up from 200 W (2025-08-02)" in power
    assert "Fastest of 6 rides on this route: 20.4 mph, up from 19.9 mph (2025-08-05)" in route
