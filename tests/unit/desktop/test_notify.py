"""Notifications and dialogs: messages reach osascript safely."""

from __future__ import annotations

import subprocess
from pathlib import Path

import pytest

from fitlib.desktop import notify
from fitlib.desktop.notify import MacNotifier, PrintNotifier, default_notifier

# A message that would break out of an AppleScript string if pasted into the script.
TRICKY = 'Port 8000 is used" & (do shell script "echo hacked") & "'


class FakeRun:
    """Records the commands run, answering dialogs with a chosen button.

    Args:
        button: The button the dialog "returns".

    Attributes:
        commands: Each command run.
    """

    def __init__(self, button: str = "OK") -> None:
        self.button = button
        self.commands: list[list[str]] = []

    def __call__(self, command: list[str], **kwargs: object) -> subprocess.CompletedProcess[str]:
        """Record a command.

        Args:
            command: The command.
            **kwargs: ``subprocess.run``'s other arguments.

        Returns:
            A finished process whose output is the button.
        """
        self.commands.append(command)
        return subprocess.CompletedProcess(command, 0, stdout=self.button + "\n", stderr="")


def test_messages_are_arguments_not_script(monkeypatch: pytest.MonkeyPatch):
    """A message is passed after ``--``, so nothing in it runs as AppleScript.

    Given: a notification whose text contains AppleScript.
    Expect: the text only as the last argument, after ``--``; never in an ``-e`` line.
    """
    fake = FakeRun()
    monkeypatch.setattr(notify.subprocess, "run", fake)

    MacNotifier().progress(TRICKY)

    command = fake.commands[0]
    assert command[0] == "osascript"
    assert command[-2:] == ["--", TRICKY]
    script = [command[i + 1] for i, part in enumerate(command) if part == "-e"]
    assert all(TRICKY not in line for line in script), "the message should not be in the script"


def test_open_log_shows_the_log_in_finder(monkeypatch: pytest.MonkeyPatch, tmp_path: Path):
    """Choosing "Open log" in an error dialog shows the log in Finder.

    Given: an error dialog answered with "Open log".
    Expect: ``open -R`` on the log after the dialog.
    """
    fake = FakeRun(button="Open log")
    monkeypatch.setattr(notify.subprocess, "run", fake)
    log = tmp_path / "fitlib.log"

    MacNotifier().error("fitlib couldn't start.", log)

    assert fake.commands[1] == ["open", "-R", str(log)]


def test_ok_leaves_the_log_closed(monkeypatch: pytest.MonkeyPatch, tmp_path: Path):
    """Choosing OK just closes the dialog.

    Given: an error dialog answered with "OK".
    Expect: only the dialog was run.
    """
    fake = FakeRun(button="OK")
    monkeypatch.setattr(notify.subprocess, "run", fake)

    MacNotifier().error("fitlib couldn't start.", tmp_path / "fitlib.log")

    assert len(fake.commands) == 1


def test_printed_messages_name_the_log(capsys: pytest.CaptureFixture[str], tmp_path: Path):
    """On the command line, messages are printed, errors with where the log is.

    Given: a progress message and an error.
    Expect: both on standard error, the error followed by the log's path.
    """
    PrintNotifier().progress("Restarting fitlib after an update…")
    PrintNotifier().error("fitlib couldn't start.", tmp_path / "fitlib.log")

    err = capsys.readouterr().err
    assert "Restarting fitlib after an update…" in err
    assert f"Log: {tmp_path / 'fitlib.log'}" in err


def test_dialogs_only_from_the_app_on_macos(monkeypatch: pytest.MonkeyPatch):
    """Dialogs are for the app on macOS; the command line and other systems print.

    Given: the app or the command line, on macOS or Linux.
    Expect: notifications only for the app on macOS.
    """
    monkeypatch.setattr(notify.sys, "platform", "darwin")
    mac_app = default_notifier(gui=True)
    mac_cli = default_notifier(gui=False)
    monkeypatch.setattr(notify.sys, "platform", "linux")
    linux_app = default_notifier(gui=True)

    assert isinstance(mac_app, MacNotifier)
    assert isinstance(mac_cli, PrintNotifier)
    assert isinstance(linux_app, PrintNotifier)
