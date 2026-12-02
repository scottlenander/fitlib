"""Reading the config file from the command line."""

from __future__ import annotations

from pathlib import Path

from fitlib.cli import EXIT_ERROR
from tests.cli.conftest import run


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
