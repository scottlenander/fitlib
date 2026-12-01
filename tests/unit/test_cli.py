"""The ``fitlib`` command line, run through Typer's test runner against a temp library."""

from __future__ import annotations

import csv
import io
import os
import re
import shutil
from datetime import date
from pathlib import Path

import pytest
import uvicorn
from fastapi.testclient import TestClient
from typer.testing import CliRunner

from fitlib.cli import EXIT_ERROR, EXIT_IMPORT_FAILURES, app
from fitlib.cli.goals import parse_target
from fitlib.config import Config
from fitlib.models import GoalMeasure, Units
from fitlib.services.recompute import BackgroundRecompute, Recomputer, RecomputeReport
from fitlib.services.watching import Watcher
from fitlib.store.factory import open_stores
from tests.clients import LOCAL
from tests.fixtures.generate import FIT_DIR

# Wide output so tables don't wrap and assertions can match whole rows.
runner = CliRunner(env={"COLUMNS": "200", "NO_COLOR": "1"})


@pytest.fixture
def config(tmp_path: Path) -> Path:
    """Write a config file pointing at an empty library in a temp folder.

    Args:
        tmp_path: The test's temp folder.

    Returns:
        The config file's path.
    """
    path = tmp_path / "fitlib.toml"
    path.write_text(f'library = "{tmp_path / "library"}"\n')
    return path


def run(config: Path, *args: str):
    """Run ``fitlib`` with a config file.

    Args:
        config: The config file to pass as ``--config``.
        *args: The command and its arguments, e.g. ``"list", "--source", "zwift"``.

    Returns:
        The run's result: output and exit code.
    """
    return runner.invoke(app, ["--config", str(config), *args])


@pytest.fixture
def imported(config: Path) -> Path:
    """Import the fixture folder into the temp library.

    Args:
        config: The temp library's config file.

    Returns:
        The same config file, now pointing at a library with the fixtures imported.
    """
    run(config, "import", str(FIT_DIR), "--workers", "1")
    return config


def ride_ids(output: str) -> list[str]:
    """Pick out the ride ids printed at the start of ``fitlib list`` rows.

    Args:
        output: The command's output.

    Returns:
        The 8-character ids, in order.
    """
    return re.findall(r"^\s*([0-9a-f]{8})\s", output, flags=re.MULTILINE)


def test_import_reports_counts_and_problem_files(config: Path):
    """``fitlib import`` prints a one-line summary and lists skipped and failed files.

    Given: the fixture folder, which includes a run, an overlapping recording and a
    truncated file.
    Expect: "Imported 9, already in library 1, skipped 2, failed 1", the problem files named
    with reasons, and exit code 1 because a file failed.
    """
    result = run(config, "import", str(FIT_DIR), "--workers", "1")

    assert "Imported 9, already in library 1, skipped 2, failed 1." in result.output
    assert "not a ride (running)" in result.output
    assert "corrupt_truncated.fit" in result.output
    assert result.exit_code == EXIT_IMPORT_FAILURES, "a failed file should give exit code 1"


def test_clean_import_exits_zero(config: Path, tmp_path: Path):
    """An import where every file is fine exits 0.

    Given: a folder holding one good ride.
    Expect: "Imported 1" and exit code 0.
    """
    folder = tmp_path / "rides"
    folder.mkdir()
    shutil.copy(FIT_DIR / "garmin_nord_pause_10min.fit", folder)

    result = run(config, "import", str(folder))

    assert "Imported 1, already in library 0, skipped 0, failed 0." in result.output
    assert result.exit_code == 0


def test_import_of_a_missing_path_is_an_error(config: Path, tmp_path: Path):
    """A path that doesn't exist stops the import before anything is read.

    Given: a folder path that doesn't exist.
    Expect: an error naming it and exit code 2.
    """
    result = run(config, "import", str(tmp_path / "nowhere"))

    assert "No such file or folder" in result.output
    assert result.exit_code == EXIT_ERROR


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


def test_bad_config_is_an_error(tmp_path: Path):
    """A broken config file is reported instead of crashing.

    Given: a config naming an unknown store backend.
    Expect: the problem in the output and exit code 2.
    """
    config = tmp_path / "fitlib.toml"
    config.write_text('[store]\nbackend = "cloud"\n')

    result = run(config, "list")

    assert "Unknown store backend" in result.output
    assert result.exit_code == EXIT_ERROR


# -- phase 1b: training, athlete, units, recompute --------------------------------------------


def ride_prefix(config: Path, day: str, next_day: str) -> str:
    """Find the id prefix of the ride that starts on a given day.

    Args:
        config: The library's config file.
        day: The day, ``YYYY-MM-DD``.
        next_day: The following day, ``YYYY-MM-DD``.

    Returns:
        The first 6 characters of that ride's id.
    """
    listing = run(config, "list", "--since", day, "--until", next_day)
    return ride_ids(listing.output)[0][:6]


def test_athlete_set_show_and_remove(config: Path):
    """``fitlib athlete`` records dated values, shows them in display units, and removes them.

    Given: an empty library; ``set --from 2025-08-10 --ftp 250 --weight 165 --max-hr 190``
    (imperial, so 165 lb); then ``show``; then ``remove 2025-08-10``.
    Expect: the entry listed with 165.0 lb; ``--units metric`` shows 74.8 kg; after removing,
    no history.
    """
    saved = run(config, "athlete", "set", "--from", "2025-08-10", "--ftp", "250",
                "--weight", "165", "--max-hr", "190")  # fmt: skip
    shown = run(config, "athlete", "show")
    metric = run(config, "athlete", "show", "--units", "metric")
    removed = run(config, "athlete", "remove", "2025-08-10")
    empty = run(config, "athlete", "show")

    assert "Saved athlete values from 2025-08-10." in saved.output
    assert re.search(r"2025-08-10\s+250 W\s+165.0 lb\s+190 bpm", shown.output)
    assert "74.8 kg" in metric.output, "weight is stored in kg and shown in metric on request"
    assert removed.exit_code == 0
    assert "No athlete history yet." in empty.output


def test_athlete_set_needs_a_value_and_remove_needs_an_entry(config: Path):
    """Setting nothing, or removing a date with no entry, is an error.

    Given: ``athlete set --from 2025-08-10`` with no values; ``athlete remove 2025-01-01``
    on an empty history.
    Expect: an error and exit code 2 for both.
    """
    nothing = run(config, "athlete", "set", "--from", "2025-08-10")
    missing = run(config, "athlete", "remove", "2025-01-01")

    assert "Give at least one of" in nothing.output
    assert nothing.exit_code == EXIT_ERROR
    assert "No athlete entry on 2025-01-01." in missing.output
    assert missing.exit_code == EXIT_ERROR


def test_show_prints_training_zones_and_best_efforts(imported: Path):
    """``fitlib show`` adds training figures, zones and best efforts once an FTP is set.

    Given: FTP 250 W, 165 lb and max HR 190 from 10 Aug; the 12 Aug ride (30 min, 180 W).
    Expect: "Training (FTP 250 W)", NP 180 W, IF 0.72, TSS 26, W/kg, power and heart-rate
    zone tables, and best efforts.
    """
    run(imported, "athlete", "set", "--from", "2025-08-10", "--ftp", "250", "--weight", "165",
        "--max-hr", "190")  # fmt: skip

    result = run(imported, "show", ride_prefix(imported, "2025-08-12", "2025-08-13"))

    assert "Training (FTP 250 W)" in result.output
    assert re.search(r"Normalized Power\s+180 W", result.output)
    assert re.search(r"Intensity Factor\s+0.72", result.output)
    assert re.search(r"TSS\s+26\b", result.output)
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


def test_athlete_threshold_hr_and_year_of_birth(config: Path):
    """``athlete set --lthr`` records a threshold heart rate; ``athlete born`` a year of birth.

    Given: ``set --from 2025-08-10 --lthr 165``; ``born 1980``; ``show``; then ``born
    --clear``.
    Expect: the entry with threshold 165 bpm; the year saved with today's estimate; ``show``
    lists both, today's threshold as the set 165; the year cleared.
    """
    age = date.today().year - 1980
    estimate = round(0.9 * (208 - 0.7 * age))

    run(config, "athlete", "set", "--from", "2025-08-10", "--lthr", "165")
    born = run(config, "athlete", "born", "1980")
    shown = run(config, "athlete", "show")
    cleared = run(config, "athlete", "born", "--clear")

    assert f"Saved: born 1980. Estimated threshold heart rate today: {estimate} bpm." in born.output
    assert re.search(r"2025-08-10\s+.*165 bpm", shown.output)
    assert f"Born 1980: threshold heart rate estimated at {estimate} bpm" in shown.output
    assert "threshold HR 165 bpm." in shown.output, "a set threshold wins over the estimate"
    assert "Cleared the year of birth" in cleared.output


@pytest.mark.parametrize(
    ("args", "message"),
    [(["1899"], "from 1900 to"), ([], "Give a year of birth, or --clear."),
     (["1980", "--clear"], "Give a year of birth, or --clear.")],
    ids=["too-early", "nothing", "both"],
)  # fmt: skip
def test_athlete_born_refuses_bad_input(config: Path, args: list[str], message: str):
    """An impossible year, or neither or both of a year and ``--clear``, is an error.

    Given: 1899; nothing; a year and ``--clear``.
    Expect: the reason, and exit code 2.
    """
    result = run(config, "athlete", "born", *args)

    assert message in result.output
    assert result.exit_code == EXIT_ERROR


def test_rides_without_power_show_tss_from_heart_rate(imported: Path):
    """``list`` and ``show`` mark TSS from heart rate, starred when the threshold isn't set.

    Given: born 1980, no threshold set; the 16 Aug ride (no power, 45 min at 132 bpm), after
    rides with power and heart rate that give a threshold of 145 bpm (ahead of the age's 159).
    Expect: ``list`` shows "62 HR*" (0.75 x (132 / 145)² x 100 = 62.2) with the note;
    ``show`` gives the threshold 145 bpm, from your rides.
    """
    run(imported, "athlete", "born", "1980")

    listed = run(imported, "list")
    shown = run(imported, "show", ride_prefix(imported, "2025-08-16", "2025-08-17"))

    assert re.search(r"2025-08-16 .* 62 HR\* ", listed.output)
    assert (
        "HR: TSS from heart rate, as the ride has no power (* threshold heart rate not set: "
        "from your rides or your age)." in listed.output
    )
    assert re.search(r"TSS\s+62\b", shown.output)
    assert "Training (from heart rate, no power)" in shown.output
    assert re.search(r"Threshold heart rate\s+145 bpm \(from your rides\)", shown.output)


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


# -- phase 1c: editing, bikes, tags ------------------------------------------------------------


def test_edit_one_ride_then_show_it(imported: Path):
    """``fitlib edit`` sets a ride's name, notes, effort, bike and tags; ``show`` prints them.

    Given: the bike "Giant Contend 1"; the 12 Aug ride edited with a name, notes, RPE 7, the
    bike by a lower-case prefix, and tags "Z2" and "Long Ride".
    Expect: the update confirmed; ``show`` prints the name, bike, effort, notes and the tags
    in stored (lower-case) form.
    """
    run(imported, "bikes", "add", "Giant Contend 1", "--kind", "road")
    prefix = ride_prefix(imported, "2025-08-12", "2025-08-13")

    edited = run(imported, "edit", prefix, "--name", "Arenberg evening", "--note",
                 "Windy on the cobbles", "--rpe", "7", "--bike", "giant c", "--tag", "Z2",
                 "--tag", "Long Ride")  # fmt: skip
    shown = run(imported, "show", prefix)

    assert "Updated 1 ride(s)." in edited.output
    assert "Arenberg evening" in shown.output
    assert "Bike: Giant Contend 1 · Effort: 7/10" in shown.output
    assert "Notes: Windy on the cobbles" in shown.output
    assert "Tags: long ride, z2" in shown.output, "tags are stored lower-case, sorted"


def test_edit_several_rides_and_clear_values(imported: Path):
    """Effort, bike and tags can be set on several rides at once, and cleared again.

    Given: two rides given RPE 6 and tag "z2" together; then the first has its RPE cleared and
    tag "z2" removed.
    Expect: both rides updated at first; afterwards ``list --tag z2`` finds only the second.
    """
    first = ride_prefix(imported, "2025-08-12", "2025-08-13")
    second = ride_prefix(imported, "2025-08-09", "2025-08-10")

    both = run(imported, "edit", first, second, "--rpe", "6", "--tag", "z2")
    run(imported, "edit", first, "--clear-rpe", "--untag", "z2")
    tagged = run(imported, "list", "--tag", "z2")

    assert "Updated 2 ride(s)." in both.output
    assert [i[:6] for i in ride_ids(tagged.output)] == [second], "only the second keeps z2"


@pytest.mark.parametrize(
    ("args", "message"),
    [
        (["--name", "x"], "--name and --note can only be used with one ride."),
        (["--rpe", "5", "--clear-rpe"], "Give --rpe or --clear-rpe, not both."),
        ([], "Nothing to change."),
        (["--bike", "trek"], "No bike matches 'trek'. Bikes: none yet."),
        (["--tag", "a,b"], "Tags can't contain commas"),
    ],
    ids=["name-several", "set-and-clear", "nothing", "unknown-bike", "comma-tag"],
)
def test_edit_errors(imported: Path, args: list[str], message: str):
    """Mistakes in ``fitlib edit`` are reported without changing anything.

    Given: two rides (one ride for the last three cases) and the options shown.
    Expect: the message and exit code 2.
    """
    first = ride_prefix(imported, "2025-08-12", "2025-08-13")
    second = ride_prefix(imported, "2025-08-09", "2025-08-10")
    rides = [first, second] if args[:1] == ["--name"] else [first]

    result = run(imported, "edit", *rides, *args)

    assert message in result.output
    assert result.exit_code == EXIT_ERROR


def test_bikes_add_list_rename_retire(config: Path):
    """Bikes can be added (names with spaces quoted), listed, renamed and retired.

    Given: "Giant Contend 1" and "Kickr" added; a second "giant contend 1" attempted; the
    Giant renamed "Contend AR"; the Kickr retired.
    Expect: the duplicate refused; ``bikes list`` shows Contend AR only; ``--all`` also shows
    "Kickr (retired)".
    """
    run(config, "bikes", "add", "Giant Contend 1", "--kind", "road")
    run(config, "bikes", "add", "Kickr", "--kind", "trainer")
    duplicate = run(config, "bikes", "add", "giant contend 1")
    run(config, "bikes", "rename", "giant", "Contend AR")
    run(config, "bikes", "retire", "kickr")

    active = run(config, "bikes", "list")
    everything = run(config, "bikes", "list", "--all")

    assert duplicate.exit_code == EXIT_ERROR
    assert "There is already a bike called 'giant contend 1'." in duplicate.output
    assert "Contend AR" in active.output and "Kickr" not in active.output
    assert "Kickr (retired)" in everything.output


def test_default_bikes_on_import_and_backfill(config: Path):
    """Dated default bikes apply to new imports, and backfill fills in earlier imports.

    Given: the fixtures imported before any bikes exist; then Giant as outdoor default from
    1 Jan, Tarmac from 10 Aug, Kickr for Zwift; ``backfill --dry-run`` then ``backfill``.
    Expect: the dry run reports Giant 2, Kickr 1, Tarmac 5 without changing anything;
    ``bikes list`` then shows those counts; ``bikes defaults`` lists the timeline.
    """
    run(config, "import", str(FIT_DIR), "--workers", "1")
    run(config, "bikes", "add", "Giant Contend 1", "--default-for", "outdoor", "--from",
        "2025-01-01")  # fmt: skip
    run(config, "bikes", "add", "Tarmac SL7")
    run(config, "bikes", "default", "tarmac", "--for", "outdoor", "--from", "2025-08-10")
    run(config, "bikes", "add", "Kickr", "--default-for", "zwift", "--from", "2025-01-01")

    dry = run(config, "bikes", "backfill", "--dry-run")
    before = run(config, "bikes", "list")
    done = run(config, "bikes", "backfill")
    after = run(config, "bikes", "list")
    timeline = run(config, "bikes", "defaults")

    assert "Would set Giant Contend 1 on 2 ride(s)." in dry.output
    assert re.search(r"Tarmac SL7\s+–\s+0\s", before.output), "a dry run changes nothing"
    assert "Set Tarmac SL7 on 5 ride(s)." in done.output
    assert re.search(r"Giant Contend 1\s+–\s+2\s", after.output)
    assert re.search(r"Kickr\s+–\s+1\s", after.output)
    assert re.search(r"outdoor\s+2025-08-10\s+Tarmac SL7", timeline.output)


def test_bikes_default_errors_and_clear(config: Path):
    """``bikes default`` needs exactly one of a bike, ``--clear`` or ``--remove``.

    Given: the Kickr; a default with neither bike nor flag; a ``--clear`` entry; removing an
    entry that doesn't exist; then removing the ``--clear`` entry.
    Expect: an error for the first and third; the clear entry listed as "(none)"; removal
    confirmed.
    """
    run(config, "bikes", "add", "Kickr")

    neither = run(config, "bikes", "default", "--for", "indoor", "--from", "2025-01-01")
    cleared = run(config, "bikes", "default", "--clear", "--for", "indoor", "--from", "2025-01-01")
    listed = run(config, "bikes", "defaults")
    missing = run(config, "bikes", "default", "--remove", "--for", "zwift", "--from", "2025-01-01")
    removed = run(config, "bikes", "default", "--remove", "--for", "indoor", "--from", "2025-01-01")

    assert neither.exit_code == EXIT_ERROR
    assert "No default bike for indoor rides from 2025-01-01." in cleared.output
    assert re.search(r"indoor\s+2025-01-01\s+\(none\)", listed.output)
    assert missing.exit_code == EXIT_ERROR
    assert "Removed the indoor default from 2025-01-01." in removed.output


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


def test_editing_the_bike_protects_it_from_backfill(config: Path):
    """A bike set with ``fitlib edit`` is the user's and is kept when defaults change.

    Given: Scott Addict as the outdoor default from 2000 when the fixtures are imported (7
    outdoor rides); the 12 Aug ride then set by hand to the Giant; then the Giant made the
    outdoor default and a backfill run.
    Expect: ``show`` marks Scott on the 9 Aug ride as "(default)"; the backfill moves the 6
    other outdoor rides to the Giant; the hand-set ride shows its bike without "(default)".
    """
    run(config, "bikes", "add", "Scott Addict", "--default-for", "outdoor", "--from",
        "2000-01-01")  # fmt: skip
    run(config, "bikes", "add", "Giant Contend 1")
    run(config, "import", str(FIT_DIR), "--workers", "1")
    aug12 = ride_prefix(config, "2025-08-12", "2025-08-13")
    aug9 = ride_prefix(config, "2025-08-09", "2025-08-10")
    run(config, "edit", aug12, "--bike", "giant")
    before = run(config, "show", aug9)

    run(config, "bikes", "default", "giant", "--for", "outdoor", "--from", "2000-01-01")
    moved = run(config, "bikes", "backfill")
    hand_set = run(config, "show", aug12)
    bike_line = next(line for line in hand_set.output.splitlines() if line.startswith("Bike:"))

    assert "Bike: Scott Addict (default)" in before.output
    assert "Set Giant Contend 1 on 6 ride(s)." in moved.output, "7 outdoor rides, 1 by hand"
    assert bike_line == "Bike: Giant Contend 1", "a hand-set bike has no (default) marker"


# -- serve ------------------------------------------------------------------------------------


@pytest.fixture
def served(monkeypatch: pytest.MonkeyPatch) -> dict:
    """Stop ``fitlib serve`` from really starting a server, and record what it would run.

    Args:
        monkeypatch: Pytest's patcher.

    Returns:
        Filled in by ``serve`` with the ``app``, ``host`` and ``port`` it would run.
    """
    calls: dict = {}

    def fake_run(server: uvicorn.Server) -> None:
        """Record the server's settings instead of running it.

        Args:
            server: The server ``serve`` would run.
        """
        calls.update(
            app=server.config.app, host=server.config.host, port=server.config.port, server=server
        )

    monkeypatch.setattr(uvicorn.Server, "run", fake_run)
    monkeypatch.delenv("FITLIB_E2E", raising=False)
    return calls


def status(web, path: str) -> int:
    """Ask an app for a path, without a real server.

    Args:
        web: The FastAPI app.
        path: The path to GET.

    Returns:
        The response's status code.
    """
    with TestClient(web, base_url=LOCAL) as client:
        return client.get(path).status_code


def test_serve_runs_the_app_on_localhost(config: Path, tmp_path: Path, served: dict):
    """``fitlib serve`` runs the app for the configured library on 127.0.0.1:8000.

    Given: a config file and no options.
    Expect: the server runs on 127.0.0.1:8000 over the configured library, without the
    ``/e2e`` routes, and says where it's serving.
    """
    result = run(config, "serve")

    assert result.exit_code == 0, result.output
    assert (served["host"], served["port"]) == ("127.0.0.1", 8000)
    assert served["app"].state.config.library == tmp_path / "library"
    assert status(served["app"], "/api/health") == 200
    assert status(served["app"], "/e2e/rides") == 404, "no test shortcuts outside e2e mode"
    with TestClient(served["app"], base_url="http://rebind.example") as client:
        assert client.get("/api/health").status_code == 421, "should answer only localhost"
    assert "http://localhost:8000/" in result.output


def test_serve_watches_folders_unless_told_not_to(config: Path, served: dict):
    """``fitlib serve`` watches the watched folders, unless given ``--no-watch``.

    Given: ``serve``, then ``serve --no-watch``.
    Expect: a watcher in the first app, none in the second.
    """
    run(config, "serve")
    watching = served["app"].state.watcher
    run(config, "serve", "--no-watch")

    assert isinstance(watching, Watcher)
    assert served["app"].state.watcher is None


def test_serve_recomputes_outdated_rides_unless_told_not_to(config: Path, served: dict):
    """``fitlib serve`` brings outdated rides up to date in the background, unless told not to.

    Given: ``serve``, then ``serve --no-recompute``.
    Expect: a background recompute in the first app, none in the second.
    """
    run(config, "serve")
    recomputing = served["app"].state.recompute
    run(config, "serve", "--no-recompute")

    assert isinstance(recomputing, BackgroundRecompute)
    assert served["app"].state.recompute is None


def test_serve_lets_the_browser_app_quit_only_when_asked(config: Path, served: dict):
    """``fitlib serve --allow-quit`` lets the Quit button stop this server; plain serve doesn't.

    Given: ``serve``, then ``serve --allow-quit``.
    Expect: health says ``can_quit`` false, then true; quitting the second tells its server
    to exit.
    """
    run(config, "serve")
    with TestClient(served["app"], base_url=LOCAL) as client:
        plain = client.get("/api/health").json()["can_quit"]
    run(config, "serve", "--allow-quit")
    with TestClient(served["app"], base_url=LOCAL) as client:
        allowed = client.get("/api/health").json()["can_quit"]
        client.post("/api/app/quit")

    assert (plain, allowed) == (False, True)
    assert served["server"].should_exit, "the server should be told to exit"


def test_serve_warns_when_listening_beyond_this_computer(config: Path, served: dict):
    """Listening on a non-local address prints a warning, since there is no login.

    Given: ``--host 0.0.0.0 --port 9000``.
    Expect: the server runs there, after a warning, answering requests for any host name
    (it can't know which names reach it).
    """
    result = run(config, "serve", "--host", "0.0.0.0", "--port", "9000")

    assert (served["host"], served["port"]) == ("0.0.0.0", 9000)
    with TestClient(served["app"], base_url="http://192.168.1.5:9000") as client:
        assert client.get("/api/health").status_code == 200
    assert "anyone who can reach this address" in result.output


def test_serve_in_e2e_mode_adds_the_test_shortcuts(
    config: Path, served: dict, monkeypatch: pytest.MonkeyPatch
):
    """With ``FITLIB_E2E=1`` and a fixtures folder, the ``/e2e`` routes are mounted.

    Given: e2e mode, the fixture folder, and a library in the temp folder.
    Expect: the app answers ``/e2e/rides``.
    """
    monkeypatch.setenv("FITLIB_E2E", "1")
    monkeypatch.setenv("FITLIB_E2E_FIXTURES", str(FIT_DIR))

    result = run(config, "serve")

    assert result.exit_code == 0, result.output
    assert status(served["app"], "/e2e/rides") == 200


def test_serve_in_e2e_mode_needs_the_fixtures_folder(
    config: Path, served: dict, monkeypatch: pytest.MonkeyPatch
):
    """E2E mode without a fixtures folder refuses to start.

    Given: ``FITLIB_E2E=1`` and no ``FITLIB_E2E_FIXTURES``.
    Expect: exit code 2 naming the missing variable, and no server.
    """
    monkeypatch.setenv("FITLIB_E2E", "1")
    monkeypatch.delenv("FITLIB_E2E_FIXTURES", raising=False)

    result = run(config, "serve")

    assert result.exit_code == EXIT_ERROR
    assert "FITLIB_E2E_FIXTURES" in result.output
    assert served == {}, "no server should start"


def test_serve_in_e2e_mode_refuses_a_library_outside_temp(
    tmp_path: Path, served: dict, monkeypatch: pytest.MonkeyPatch
):
    """E2E mode won't serve a library that could be real, because reset deletes it.

    Given: e2e mode with a config whose library is under the home folder.
    Expect: exit code 2 explaining why, and no server.
    """
    path = tmp_path / "home.toml"
    path.write_text(f'library = "{Path.home() / ".fitlib" / "library"}"\n')
    monkeypatch.setenv("FITLIB_E2E", "1")
    monkeypatch.setenv("FITLIB_E2E_FIXTURES", str(FIT_DIR))

    result = run(path, "serve")

    assert result.exit_code == EXIT_ERROR
    assert "e2e mode only serves a library inside" in result.output
    assert served == {}, "no server should start"


# -- similar ----------------------------------------------------------------------------------


def ride_id_on(config: Path, day: str) -> str:
    """Find the id prefix of the ride on a day.

    Args:
        config: The library's config file.
        day: The ride's date, e.g. ``"2025-08-05"``.

    Returns:
        The ride's 8-character id.
    """
    next_day = f"{day[:8]}{int(day[8:]) + 1:02d}"
    [ride_id] = ride_ids(run(config, "list", "--since", day, "--until", next_day).output)
    return ride_id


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


# -- compare ----------------------------------------------------------------------------------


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


# -- timezone ---------------------------------------------------------------------------------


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


# -- trends -----------------------------------------------------------------------------------

AUGUST = ("--since", "2025-08-01", "--until", "2025-08-31")


def table_rows(output: str, first: str) -> list[str]:
    """Pick out table rows starting with a pattern.

    Args:
        output: The command's output.
        first: A regular expression for the first column.

    Returns:
        The matching lines.
    """
    return [line for line in output.splitlines() if re.match(rf"^\s*{first}\s", line)]


def test_trends_volume_by_week_and_month(imported: Path):
    """``fitlib trends volume`` adds up August by week, or by month with ``--month``.

    Given: the 9 fixture rides, 2 to 24 Aug.
    Expect: weeks of 28 Jul to 25 Aug with 1, 2, 3, 3 and 0 rides; one August row with 9
    rides; both note the 2 rides without TSS.
    """
    weekly = run(imported, "trends", "volume", *AUGUST)
    monthly = run(imported, "trends", "volume", "--month", *AUGUST)

    assert weekly.exit_code == 0, weekly.output
    weeks = table_rows(weekly.output, r"2025-\d\d-\d\d")
    assert [row.split()[:2] for row in weeks] == [
        ["2025-07-28", "1"],
        ["2025-08-04", "2"],
        ["2025-08-11", "3"],
        ["2025-08-18", "3"],
        ["2025-08-25", "0"],
    ]
    assert table_rows(monthly.output, "Aug 2025")[0].split()[2] == "9"
    for result in (weekly, monthly):
        assert "1 ride has no TSS" in result.output


def test_trends_fitness_shows_sundays_or_every_day(imported: Path):
    """``fitlib trends fitness`` shows each Sunday and the last day, or every day with --daily.

    Given: 1 to 20 Aug.
    Expect: Sundays 3, 10 and 17 Aug and Wed 20 Aug; 20 rows with ``--daily``.
    """
    since_until = ("--since", "2025-08-01", "--until", "2025-08-20")

    weekly = run(imported, "trends", "fitness", *since_until)
    daily = run(imported, "trends", "fitness", "--daily", *since_until)

    assert weekly.exit_code == 0, weekly.output
    assert [r.split()[1] for r in table_rows(weekly.output, "(Sun|Wed)")] == [
        "2025-08-03",
        "2025-08-10",
        "2025-08-17",
        "2025-08-20",
    ]
    assert len(table_rows(daily.output, "(Mon|Tue|Wed|Thu|Fri|Sat|Sun)")) == 20


def test_trends_ftp_efficiency_and_curve(imported: Path):
    """The FTP, efficiency and best-effort trends list August's figures.

    Given: the fixture rides; no FTP set; best 20 minutes 228 W on 5 Aug.
    Expect: FTP by month estimated at 217 W; 6 rides with an efficiency, the 5 Aug ride at
    1.68 W/bpm; the 20-minute best of 228 W from 5 Aug.
    """
    ftp = run(imported, "trends", "ftp", "--month", *AUGUST)
    efficiency = run(imported, "trends", "efficiency", *AUGUST)
    curve = run(imported, "trends", "curve", *AUGUST)

    assert table_rows(ftp.output, "2025-08-31")[0].split()[1:] == ["–", "217", "W"]
    rows = table_rows(efficiency.output, r"2025-\d\d-\d\d")
    assert len(rows) == 6
    assert "1.68" in next(r for r in rows if r.split()[0] == "2025-08-05")
    assert table_rows(curve.output, "20 min")[0].split()[2:5] == ["228", "W", "2025-08-05"]


def test_trends_without_rides_or_with_a_bad_range(imported: Path):
    """An empty period says so; a range ending before it starts is an error.

    Given: heart rate in July 2025 (before the rides), then since 31 Aug and until 1 Aug.
    Expect: "No heart rate ..."; then exit code 2 naming both dates.
    """
    empty = run(
        imported, "trends", "curve", "--hr", "--since", "2025-07-01", "--until", "2025-07-31"
    )
    backwards = run(imported, "trends", "fitness", "--since", "2025-08-31", "--until", "2025-08-01")

    assert "No heart rate from 2025-07-01 to 2025-07-31." in empty.output
    assert backwards.exit_code == 2
    assert "since (2025-08-31) must not be after until (2025-08-01)" in backwards.output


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


# -- watch ------------------------------------------------------------------------------------


@pytest.fixture
def activities(tmp_path: Path) -> Path:
    """A folder of rides to watch: two rides and a broken file, all settled long ago.

    Args:
        tmp_path: The test's temp folder.

    Returns:
        The folder's resolved path.
    """
    folder = (tmp_path / "Activities").resolve()
    folder.mkdir()
    for name in (
        "2025-08-02-08-29-42.fit",
        "garmin_nord_intervals_5x4.fit",
        "corrupt_truncated.fit",
    ):
        shutil.copyfile(FIT_DIR / name, folder / name)
        os.utime(folder / name, (1_700_000_000, 1_700_000_000))
    return folder


def test_watch_add_list_scan_and_remove(config: Path, activities: Path):
    """A folder can be watched, scanned, listed and removed from the command line.

    Given: the folder added, scanned twice, listed, then removed.
    Expect: "Watching"; the first scan imports 2 rides with 1 failure, the second finds
    nothing new; the list shows the folder with 3 files and the latest files; removed.
    """
    added = run(config, "watch", "add", str(activities))
    first = run(config, "watch", "scan")
    second = run(config, "watch", "scan")
    listed = run(config, "watch", "list")
    removed = run(config, "watch", "remove", str(activities))
    empty = run(config, "watch", "list")

    assert added.exit_code == 0, added.output
    assert f"Watching {activities}." in added.output
    assert "Imported 2, already in library 0, skipped 0, failed 1." in first.output
    assert "corrupt_truncated.fit" in first.output
    assert "Nothing new in the watched folders." in second.output
    assert re.search(rf"{re.escape(str(activities))}\s+yes\s+3", listed.output)
    assert "garmin_nord_intervals_5x4.fit" in listed.output and "imported" in listed.output
    assert removed.exit_code == 0
    assert "No watched folders" in empty.output


@pytest.mark.parametrize(
    ("args", "message"),
    [
        (("add", "Activities"), "Give the folder's full path"),
        (("add", "{library}"), "holds fitlib's own library"),
        (("add", "{activities}"), "is already watched"),
        (("remove", "/no/such/folder"), "isn't a watched folder"),
    ],
    ids=["relative", "the-library", "twice", "remove-unknown"],
)
def test_watch_refusals(config: Path, activities: Path, tmp_path: Path, args, message):
    """Folders that can't be watched, are watched already, or aren't watched are refused.

    Given: the folder watched, then a relative path, the library, the same folder again, or
    removing a folder never added.
    Expect: exit code 2 with the reason.
    """
    (tmp_path / "library").mkdir(exist_ok=True)
    run(config, "watch", "add", str(activities))

    result = run(
        config,
        "watch",
        *(a.format(library=tmp_path / "library", activities=activities) for a in args),
    )

    assert result.exit_code == EXIT_ERROR
    assert message in result.output


def test_watch_scan_leaves_files_still_being_written(config: Path, activities: Path):
    """A file written moments ago is left for the next scan.

    Given: a watched folder with a ride written just now.
    Expect: the scan says one file is still being written.
    """
    run(config, "watch", "add", str(activities))
    shutil.copyfile(FIT_DIR / "garmin_indoor_no_hr.fit", activities / "new.fit")

    result = run(config, "watch", "scan")

    assert "1 file is still being written; scan again shortly." in result.output


def test_watch_without_folders(config: Path):
    """With nothing watched, list and scan say how to add a folder.

    Given: no watched folders.
    Expect: both point to ``fitlib watch add``.
    """
    for command in ("list", "scan"):
        result = run(config, "watch", command)

        assert "Add one with `fitlib watch add FOLDER`." in result.output


# -- delete -----------------------------------------------------------------------------------

INTERVALS = FIT_DIR / "garmin_nord_intervals_5x4.fit"


def test_delete_asks_then_deletes(imported: Path):
    """``fitlib delete`` lists the rides and asks; yes deletes, no keeps them.

    Given: The interval ride (5 Aug), answered "n" and then "y".
    Expect: Both list the ride and ask; "n" exits 1 with nothing deleted; "y" deletes it,
        and it's gone from the list.
    """
    ride = ride_id_on(imported, "2025-08-05")

    kept = runner.invoke(app, ["--config", str(imported), "delete", ride], input="n\n")
    deleted = runner.invoke(app, ["--config", str(imported), "delete", ride], input="y\n")

    assert kept.exit_code == 1
    assert "Nothing deleted." in kept.output
    assert "Delete 1 ride?" in kept.output
    assert deleted.exit_code == 0, deleted.output
    assert "Deleted 1 ride." in deleted.output
    assert ride not in ride_ids(run(imported, "list", "--limit", "50").output)


def test_delete_several_without_asking(imported: Path):
    """``--yes`` deletes several rides without asking; a ride named twice counts once.

    Given: Two rides by prefix, one named twice, with ``--yes``.
    Expect: "Deleted 2 rides." and no question.
    """
    first, second = ride_id_on(imported, "2025-08-05"), ride_id_on(imported, "2025-08-09")

    result = run(imported, "delete", first, second, first, "--yes")

    assert result.exit_code == 0, result.output
    assert "Deleted 2 rides." in result.output
    assert "Delete 2 rides?" not in result.output


def test_delete_unknown_ride(imported: Path):
    """An unknown ride is an error and nothing is deleted.

    Given: A real ride and an unknown prefix.
    Expect: Exit code 2 naming the unknown one; the real ride still listed.
    """
    ride = ride_id_on(imported, "2025-08-05")

    result = run(imported, "delete", ride, "ffffffff", "--yes")

    assert result.exit_code == 2
    assert "ffffffff" in result.output
    assert ride in ride_ids(run(imported, "list", "--limit", "50").output)


def test_import_skips_deleted_rides_unless_asked(imported: Path):
    """Re-importing a deleted ride lists it as deleted before; --include-deleted imports it.

    Given: A ride deleted, its file imported, then imported with ``--include-deleted``.
    Expect: The first import counts it as deleted before and shows how to bring it back;
        the second imports it.
    """
    run(imported, "delete", ride_id_on(imported, "2025-08-05"), "--yes")

    skipped = run(imported, "import", str(INTERVALS), "--workers", "1")
    back = run(imported, "import", str(INTERVALS), "--workers", "1", "--include-deleted")

    assert "Imported 0" in skipped.output
    assert "deleted before 1" in skipped.output
    assert "--include-deleted brings them back" in skipped.output
    assert "Imported 1," in back.output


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


def test_import_lists_new_bests(config: Path):
    """An import ends with the library bests the new rides hold.

    Given: the fixture folder imported into an empty library.
    Expect: the Zwift ride is the longest, the intervals ride holds the power bests and the
    9 Aug ride is fastest on its loop.
    """
    result = run(config, "import", str(FIT_DIR), "--workers", "1")

    assert "New bests in the library" in result.output
    assert "Zwift 2025-08-02 08:30: longest ride 20.8 mi" in result.output
    assert (
        "Garmin 2025-08-05 19:00: 5 s power 300 W, 1 min power 300 W, 5 min power 270 W, "
        "20 min power 228 W" in result.output
    )
    assert "Garmin 2025-08-09 10:00: fastest on its route 20.4 mph" in result.output


def test_import_with_no_new_rides_lists_no_bests(imported: Path):
    """Importing files already in the library lists no bests.

    Given: the fixture folder imported a second time.
    Expect: no "New bests" section.
    """
    result = run(imported, "import", str(FIT_DIR), "--workers", "1")

    assert "New bests" not in result.output, "nothing was imported, so nothing is new"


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


@pytest.mark.parametrize(
    ("measure", "text", "units", "expected"),
    [
        ("time", "8h", "imperial", 8 * 3600),
        ("time", "90m", "imperial", 90 * 60),
        ("time", "1h30m", "imperial", 90 * 60),
        ("time", "1.5", "imperial", 90 * 60),
        ("distance", "100", "imperial", 160_934.4),
        ("distance", "100", "metric", 100_000),
        ("climbing", "3280.84", "imperial", 1000),
        ("climbing", "1000", "metric", 1000),
        ("tss", "450", "metric", 450),
        ("rides", "4", "metric", 4),
    ],
)
def test_goal_targets_as_typed(measure: str, text: str, units: str, expected: float):
    """Targets are typed in hours or minutes, and in display units for distance and climbing.

    Given: a target as typed, with the units.
    Expect: seconds, metres, TSS or rides.
    """
    assert parse_target(GoalMeasure(measure), text, Units(units)) == pytest.approx(expected)


def test_goals_set_show_and_remove(config: Path):
    """``fitlib goals`` sets, shows and removes goals; bad targets and missing goals are refused.

    Given: an empty library; weekly time (1h30m), monthly distance (400 mi) and weekly rides
    goals; a zero and an unreadable target; the rides goal removed twice.
    Expect: each confirmed in words; ``show`` lists them weekly first with nothing ridden, and
    in metric with ``--units metric``; refusals exit 2 with the reason.
    """
    assert "No goals yet" in run(config, "goals", "show").output

    time = run(config, "goals", "set", "week", "time", "1h30m")
    distance = run(config, "goals", "set", "month", "distance", "400")
    rides = run(config, "goals", "set", "week", "rides", "2")
    zero = run(config, "goals", "set", "week", "time", "0")
    unreadable = run(config, "goals", "set", "week", "tss", "lots")
    shown = run(config, "goals", "show", "--units", "metric")
    removed = run(config, "goals", "remove", "week", "rides")
    again = run(config, "goals", "remove", "week", "rides")

    assert "Goal set: 1:30:00 of riding each week, from Mon" in time.output
    assert "Goal set: 400.0 mi each month, from" in distance.output
    assert "Goal set: 2 rides each week" in rides.output
    assert zero.exit_code == EXIT_ERROR
    assert "more than 0" in zero.output
    assert unreadable.exit_code == EXIT_ERROR
    assert "Can't read the target 'lots'" in unreadable.output
    rows = [line.split()[:2] for line in shown.output.splitlines()[1:4]]
    assert rows == [["Weekly", "time"], ["Weekly", "rides"], ["Monthly", "distance"]]
    assert "643.7 km" in shown.output
    assert "Removed the weekly rides goal." in removed.output
    assert again.exit_code == EXIT_ERROR
    assert "There is no weekly rides goal." in again.output


def test_export_to_standard_output(imported: Path):
    """``fitlib export`` writes CSV for the rides the filters pick, saying how many.

    Given: the Zwift rides only, in metric.
    Expect: a BOM and the header, then one row; "Exported 1 ride." on standard error.
    """
    result = run(imported, "export", "--source", "zwift", "--units", "metric")

    lines = result.stdout.splitlines()
    assert lines[0].startswith("﻿Date,Start time,")
    assert "Distance (km)" in lines[0]
    assert len(lines) == 2
    assert lines[1].startswith("2025-08-02,08:30,")
    assert "Exported 1 ride." in result.stderr


def test_export_to_a_file(imported: Path, tmp_path: Path):
    """``-o`` writes a file, refuses to overwrite it without ``--force``, and keeps it safe.

    Given: every ride by distance to a file; the same file again; then --force with an
    unknown world.
    Expect: 9 rows, longest first; the second run refused; the bad world refused before
    the file is touched.
    """
    target = tmp_path / "rides.csv"

    first = run(imported, "export", "-o", str(target), "--sort", "distance")
    written = target.read_bytes()
    again = run(imported, "export", "-o", str(target))
    bad = run(imported, "export", "-o", str(target), "--force", "--world", "atlantis")

    assert first.exit_code == 0
    assert "Exported 9 rides to" in first.stderr
    rows = list(csv.DictReader(io.StringIO(written.decode("utf-8-sig"), newline="")))
    distances = [float(r["Distance (mi)"]) for r in rows]
    assert distances == sorted(distances, reverse=True)
    assert again.exit_code == EXIT_ERROR
    assert "already exists; add --force" in again.output
    assert bad.exit_code == EXIT_ERROR
    assert target.read_bytes() == written, "a refused export should leave the file alone"
