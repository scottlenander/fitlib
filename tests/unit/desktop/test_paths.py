"""Where the launcher finds the code, and ``python -m fitlib``."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

from fitlib.desktop.paths import PACKAGE_DIR, source_root


def test_this_checkout_is_found():
    """Run from the repository, the launcher finds the checkout with the browser app.

    Given: the package as the tests import it (from ``src/fitlib``).
    Expect: the repository's folder.
    """
    assert source_root() == PACKAGE_DIR.parent.parent
    assert (PACKAGE_DIR.parent.parent / "web" / "package.json").is_file()


def test_an_installed_package_has_no_checkout(tmp_path: Path):
    """A package installed without the sources has nothing to build.

    Given: a package folder in a site-packages-like folder.
    Expect: ``None``.
    """
    package = tmp_path / "lib" / "site-packages" / "fitlib"
    package.mkdir(parents=True)

    assert source_root(package) is None


def test_python_dash_m_runs_the_command_line():
    """``python -m fitlib`` is the command line, as the launcher starts the server with it.

    Given: ``python -m fitlib --help``.
    Expect: exit code 0 and the commands listed.
    """
    done = subprocess.run(
        [sys.executable, "-m", "fitlib", "--help"], capture_output=True, text=True
    )

    assert done.returncode == 0, done.stderr
    assert "serve" in done.stdout
