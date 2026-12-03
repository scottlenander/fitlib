"""``fitlib bikes``: bikes, default bikes and backfill."""

from __future__ import annotations

import re
from pathlib import Path

from fitlib.cli import EXIT_ERROR
from tests.cli.conftest import ride_prefix, run
from tests.fixtures.generate import FIT_DIR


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
    ``bikes list`` then shows those counts, with the time in whole hours (the Zwift ride's
    hour as "1 hr"); ``bikes defaults`` lists the timeline.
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
    assert re.search(r"Kickr\s+–\s+1\s+[\d,.]+ mi\s+1 hr\b", after.output)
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
