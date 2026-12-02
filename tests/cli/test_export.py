"""``fitlib export``."""

from __future__ import annotations

import csv
import io
from pathlib import Path

from fitlib.cli import EXIT_ERROR
from tests.cli.conftest import run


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
