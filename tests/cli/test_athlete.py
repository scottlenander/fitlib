"""``fitlib athlete``: FTP, weight and heart rates over time, and year of birth."""

from __future__ import annotations

import re
from datetime import date
from pathlib import Path

import pytest

from fitlib.cli import EXIT_ERROR
from tests.cli.conftest import run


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


class Aug20(date):
    """A ``date`` whose today is 20 Aug 2025, a few days after the fixture rides."""

    @classmethod
    def today(cls) -> date:
        """Today, for the test.

        Returns:
            20 Aug 2025.
        """
        return date(2025, 8, 20)


def test_athlete_show_names_the_effort_behind_the_threshold(
    imported: Path, monkeypatch: pytest.MonkeyPatch
):
    """``show`` says which hard effort today's threshold came from.

    Given: the fixture library, today 20 Aug 2025, no threshold set; the 5 Aug intervals' best
    30 minutes (147 bpm) is the hardest effort; an FTP entry so there's a history to show.
    Expect: today's threshold 147 bpm, from the 30 min effort on 5 Aug.
    """
    monkeypatch.setattr("fitlib.services.athlete.date", Aug20)
    run(imported, "athlete", "set", "--from", "2025-01-01", "--max-hr", "190")

    shown = run(imported, "athlete", "show")

    assert "threshold HR 147 bpm (from your 30 min effort on 2025-08-05)." in shown.output
