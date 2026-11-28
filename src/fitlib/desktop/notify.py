"""Tell the person what the launcher is doing: macOS notifications and dialogs.

The launcher runs from the Dock with no terminal, so progress goes to notifications and
failures to a dialog. Messages are passed to ``osascript`` as arguments, never pasted into
the script.
"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path
from typing import Protocol

TITLE = "fitlib"
NOTIFY_SCRIPT = [
    "on run argv",
    'display notification (item 1 of argv) with title "fitlib"',
    "end run",
]
DIALOG_SCRIPT = [
    "on run argv",
    'set answer to display dialog (item 1 of argv) with title "fitlib" '
    'buttons {"Open log", "OK"} default button "OK" with icon caution',
    "return button returned of answer",
    "end run",
]


class Notifier(Protocol):
    """Where the launcher's messages go."""

    def progress(self, text: str) -> None:
        """Say what's happening, without waiting.

        Args:
            text: The message.
        """
        ...

    def error(self, text: str, log: Path) -> None:
        """Say what went wrong, offering to show the log.

        Args:
            text: The message.
            log: The log with the details.
        """
        ...


def _osascript(lines: list[str], *args: str) -> str:
    """Run an AppleScript with arguments.

    Args:
        lines: The script's lines.
        *args: Its arguments (``argv`` in the script).

    Returns:
        What the script returned, or an empty string if it couldn't run.
    """
    command = ["osascript"]
    for line in lines:
        command += ["-e", line]
    try:
        done = subprocess.run([*command, "--", *args], capture_output=True, text=True)
    except FileNotFoundError:
        return ""
    return done.stdout.strip()


class MacNotifier:
    """Notifications and dialogs on macOS."""

    def progress(self, text: str) -> None:
        """Show a notification.

        Args:
            text: The message.
        """
        _osascript(NOTIFY_SCRIPT, text)

    def error(self, text: str, log: Path) -> None:
        """Show a dialog; "Open log" shows the log in Finder.

        Args:
            text: The message.
            log: The log with the details.
        """
        if _osascript(DIALOG_SCRIPT, text) == "Open log":
            subprocess.run(["open", "-R", str(log)], capture_output=True)


class PrintNotifier:
    """Messages on standard error, for the command line and other systems."""

    def progress(self, text: str) -> None:
        """Print what's happening.

        Args:
            text: The message.
        """
        print(text, file=sys.stderr)

    def error(self, text: str, log: Path) -> None:
        """Print what went wrong and where the log is.

        Args:
            text: The message.
            log: The log with the details.
        """
        print(f"{text}\nLog: {log}", file=sys.stderr)


def default_notifier(gui: bool) -> Notifier:
    """Choose where messages go.

    Args:
        gui: Whether the launcher was started from the app (no terminal to print to).

    Returns:
        Notifications and dialogs on macOS from the app; printed messages otherwise.
    """
    return MacNotifier() if gui and sys.platform == "darwin" else PrintNotifier()
