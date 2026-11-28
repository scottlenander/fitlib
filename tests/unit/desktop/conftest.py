"""Fixtures for the launcher's tests: a temp home folder, free ports and a temp library."""

from __future__ import annotations

import socket
from pathlib import Path

import pytest


@pytest.fixture(autouse=True)
def home(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """Point ``~`` at a temp folder, so state files and logs never touch the real ones.

    Args:
        tmp_path: Pytest's per-test temporary folder.
        monkeypatch: Pytest's patcher.

    Returns:
        The temp home folder.
    """
    folder = tmp_path / "home"
    folder.mkdir()
    monkeypatch.setenv("HOME", str(folder))
    return folder


@pytest.fixture
def port() -> int:
    """A port nothing listens on.

    Returns:
        The port.
    """
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


@pytest.fixture
def config(tmp_path: Path) -> Path:
    """A config file for an empty library in a temp folder.

    Args:
        tmp_path: Pytest's per-test temporary folder.

    Returns:
        The config file.
    """
    path = tmp_path / "config.toml"
    path.write_text(f'library = "{tmp_path / "library"}"\n')
    return path
