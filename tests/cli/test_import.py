"""``fitlib import``: counts, problem files, deleted rides and new bests."""

from __future__ import annotations

import shutil
from pathlib import Path

from fitlib.cli import EXIT_ERROR, EXIT_IMPORT_FAILURES
from tests.cli.conftest import ride_id_on, run
from tests.fixtures.generate import FIT_DIR

INTERVALS = FIT_DIR / "garmin_nord_intervals_5x4.fit"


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
