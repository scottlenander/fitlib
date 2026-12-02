"""Fixtures and helpers for the command-line tests.

Each test runs ``fitlib`` through Typer's test runner against a temporary library. The fixture
folder is imported once per session; tests that need the rides get their own copy of it.
"""

from __future__ import annotations

import re
import shutil
from pathlib import Path

import pytest
from typer.testing import CliRunner

from fitlib.cli import app
from fitlib.config import Config, load_config
from fitlib.services.importing import Importer
from fitlib.store.factory import open_stores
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
def imported(config: Path, template: tuple[Path, dict[str, str]]) -> Path:
    """Copy the imported fixture library into the temp library.

    Args:
        config: The temp library's config file.
        template: The fixture library imported once per session.

    Returns:
        The same config file, now pointing at a library with the fixtures imported.
    """
    shutil.copytree(template[0], load_config(config).library)
    return config


@pytest.fixture(scope="session")
def template(tmp_path_factory: pytest.TempPathFactory) -> tuple[Path, dict[str, str]]:
    """Import the fixture folder into a library, once per session.

    Args:
        tmp_path_factory: Pytest's session temporary folders.

    Returns:
        The library folder and its ride ids by fixture file.
    """
    library = tmp_path_factory.mktemp("cli-template") / "library"
    with open_stores(Config(library=library)) as stores:
        report = Importer(stores.catalog, stores.blobs, stores.streams, workers=1).run([FIT_DIR])
    return library, dict(report.imported)


def ride_ids(output: str) -> list[str]:
    """Pick out the ride ids printed at the start of ``fitlib list`` rows.

    Args:
        output: The command's output.

    Returns:
        The 8-character ids, in order.
    """
    return re.findall(r"^\s*([0-9a-f]{8})\s", output, flags=re.MULTILINE)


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


def table_rows(output: str, first: str) -> list[str]:
    """Pick out table rows starting with a pattern.

    Args:
        output: The command's output.
        first: A regular expression for the first column.

    Returns:
        The matching lines.
    """
    return [line for line in output.splitlines() if re.match(rf"^\s*{first}\s", line)]
