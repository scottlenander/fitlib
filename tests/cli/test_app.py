"""The ``fitlib app`` commands."""

from __future__ import annotations

import socket
from pathlib import Path

import pytest
from typer.testing import CliRunner

from fitlib.cli import app
from fitlib.cli import desktop as desktop_cli
from fitlib.desktop.launch import Outcome
from fitlib.desktop.server import NOT_FITLIB, Running

runner = CliRunner(env={"COLUMNS": "200"})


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


def test_app_help_lists_the_commands():
    """``fitlib app --help`` lists the launcher's commands.

    Given: ``fitlib app --help``.
    Expect: start, stop and status.
    """
    result = runner.invoke(app, ["app", "--help"])

    assert result.exit_code == 0
    for command in ("start", "stop", "status"):
        assert command in result.output


def test_status_and_stop_when_nothing_runs(port: int):
    """With nothing running, status and stop say so.

    Given: a free port.
    Expect: "isn't running" from both, exit code 0, and the log's path from status.
    """
    status = runner.invoke(app, ["app", "status", "--port", str(port)])
    stop = runner.invoke(app, ["app", "stop", "--port", str(port)])

    assert f"fitlib isn't running on port {port}." in status.output
    assert "Log: " in status.output
    assert (stop.exit_code, stop.output.strip()) == (0, "fitlib isn't running.")


def test_status_of_a_running_server(monkeypatch: pytest.MonkeyPatch):
    """Status says how fitlib was started and whether it runs the current code.

    Given: fitlib started by the app from older code.
    Expect: "started by the app" and that opening the app restarts it.
    """
    old = Running(version="0.1.0", build="oldbuild0001", can_quit=True)
    monkeypatch.setattr(desktop_cli.server, "running", lambda port: old)

    result = runner.invoke(app, ["app", "status"])

    assert "fitlib 0.1.0 is running on port 8000, started by the app" in result.output
    assert "older code: open the app to restart it" in result.output


def test_status_with_another_program_on_the_port(monkeypatch: pytest.MonkeyPatch):
    """Status says when the port is taken by something else.

    Given: another program on port 8000.
    Expect: "Another program is using port 8000."
    """
    monkeypatch.setattr(desktop_cli.server, "running", lambda port: NOT_FITLIB)

    result = runner.invoke(app, ["app", "status"])

    assert "Another program is using port 8000." in result.output


def test_stop_refuses_a_server_started_in_a_terminal(monkeypatch: pytest.MonkeyPatch):
    """``fitlib app stop`` doesn't stop a server started in a terminal, and says where to.

    Given: fitlib started without ``--allow-quit``.
    Expect: exit code 2 and "Ctrl+C" in the message.
    """
    terminal = Running(version="0.1.0", build="b", can_quit=False)
    monkeypatch.setattr("fitlib.desktop.server.running", lambda port, timeout=2.0: terminal)

    result = runner.invoke(app, ["app", "stop"])

    assert result.exit_code == 2
    assert "Ctrl+C" in result.output


@pytest.mark.parametrize(
    ("outcome", "said"),
    [
        (Outcome.STARTED, "Started fitlib at http://localhost:8000/"),
        (Outcome.REUSED, "fitlib was already running at http://localhost:8000/"),
        (Outcome.RESTARTED, "Restarted fitlib with the updated code at http://localhost:8000/"),
    ],
)
def test_start_says_what_it_did(monkeypatch: pytest.MonkeyPatch, outcome: Outcome, said: str):
    """``fitlib app start`` says whether it started, reused or restarted fitlib.

    Given: a launch ending each way.
    Expect: the matching sentence and exit code 0.
    """
    monkeypatch.setattr(desktop_cli, "launch", lambda *args, **kwargs: outcome)

    result = runner.invoke(app, ["app", "start", "--no-browser"])

    assert result.exit_code == 0
    assert said in result.output


def test_start_passes_the_config_and_port_on(monkeypatch: pytest.MonkeyPatch, config: Path):
    """The launcher starts the server with the same config file and the chosen port.

    Given: ``fitlib --config <file> app start --port 9100 --no-browser``.
    Expect: the launch on port 9100, with the browser off, and the server started with the
    config's full path.
    """
    seen: dict = {}

    def fake_launch(port, notifier, parts, open_browser):
        seen.update(port=port, open_browser=open_browser)
        monkeypatch.setattr(
            "fitlib.desktop.server.start", lambda port, config, build: seen.update(config=config)
        )
        parts.start(port, "build")
        return Outcome.STARTED

    monkeypatch.setattr(desktop_cli, "launch", fake_launch)

    runner.invoke(app, ["--config", str(config), "app", "start", "--port", "9100", "--no-browser"])

    assert seen == {"port": 9100, "open_browser": False, "config": config.resolve()}


def test_a_failed_start_exits_with_an_error(monkeypatch: pytest.MonkeyPatch):
    """A launch that failed (already reported) ends with exit code 2.

    Given: a launch that fails.
    Expect: exit code 2.
    """
    monkeypatch.setattr(desktop_cli, "launch", lambda *args, **kwargs: Outcome.FAILED)

    assert runner.invoke(app, ["app", "start", "--no-browser"]).exit_code == 2
