"""``fitlib edit`` and ``fitlib delete``."""

from __future__ import annotations

from pathlib import Path

import pytest

from fitlib.cli import EXIT_ERROR, app
from tests.cli.conftest import ride_id_on, ride_ids, ride_prefix, run, runner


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
