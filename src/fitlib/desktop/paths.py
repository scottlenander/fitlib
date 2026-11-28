"""Where the launcher finds the code and keeps its state and logs."""

from __future__ import annotations

from pathlib import Path

import fitlib

PACKAGE_DIR = Path(fitlib.__file__).parent


def source_root(package_dir: Path = PACKAGE_DIR) -> Path | None:
    """Find the git checkout fitlib runs from.

    Args:
        package_dir: The ``fitlib`` package's folder.

    Returns:
        The checkout's folder (with ``pyproject.toml`` and ``web/``), or ``None`` when
        fitlib is an installed package without the browser app's sources.
    """
    root = package_dir.parent.parent
    if (root / "pyproject.toml").is_file() and (root / "web" / "package.json").is_file():
        return root
    return None


def state_file() -> Path:
    """Where the launcher records the server it started.

    Returns:
        ``~/.fitlib/app.json``.
    """
    return Path("~/.fitlib/app.json").expanduser()


def log_dir() -> Path:
    """Where the server and the launcher write their logs.

    Returns:
        ``~/Library/Logs/fitlib``, where macOS's Console app finds them.
    """
    return Path("~/Library/Logs/fitlib").expanduser()


def server_log() -> Path:
    """The server's log, replaced at each start (the previous one is kept as ``.1``).

    Returns:
        ``~/Library/Logs/fitlib/fitlib.log``.
    """
    return log_dir() / "fitlib.log"
