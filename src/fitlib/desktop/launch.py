"""What one click on the Dock icon does: an up-to-date app in the browser.

1. Rebuild the browser app if its sources changed (a ``git pull``), and stop if that fails,
   so an old browser app never runs against a newer server.
2. Reuse a running server started from the same code; restart one started from older code;
   start one if none runs.
3. Open the browser. Rides needing new figures are updated by the server itself.
"""

from __future__ import annotations

import webbrowser
from collections.abc import Callable
from dataclasses import dataclass, field
from enum import StrEnum
from pathlib import Path

from fitlib.api.build import build_id
from fitlib.desktop import server
from fitlib.desktop.notify import Notifier
from fitlib.desktop.paths import PACKAGE_DIR, server_log, source_root
from fitlib.desktop.server import CantStop, NotFitlib, Running, ServerFailed
from fitlib.desktop.webbuild import BuildFailed, prepare_web


class Outcome(StrEnum):
    """How a launch ended."""

    STARTED = "started"
    REUSED = "reused"
    RESTARTED = "restarted"
    FAILED = "failed"


@dataclass
class Parts:
    """What a launch uses, replaceable in tests.

    Attributes:
        start: Starts a server on a port, given the build id.
        prepare: Rebuilds the browser app if needed; takes a callback for when it builds.
        build: The code's build id, worked out after preparing.
        running: Asks what runs on a port.
        stop: Stops the server on a port.
        open_browser: Opens a URL.
    """

    start: Callable[[int, str], int]
    prepare: Callable[[Callable[[], None]], object] = field(
        default=lambda told: prepare_web(source_root(), PACKAGE_DIR, on_build=told)
    )
    build: Callable[[], str] = build_id
    running: Callable[[int], Running | NotFitlib | None] = server.running
    stop: Callable[[int], bool] = server.stop
    open_browser: Callable[[str], object] = webbrowser.open


def default_parts(config: Path | None) -> Parts:
    """The real parts, starting servers with a config file if one was given.

    Args:
        config: The config file the launcher was given, if any.

    Returns:
        The parts.
    """
    return Parts(start=lambda port, build: server.start(port, config, build))


def launch(port: int, notifier: Notifier, parts: Parts, open_browser: bool = True) -> Outcome:
    """Make sure an up-to-date fitlib runs on the port, and open it.

    Args:
        port: The port fitlib serves on.
        notifier: Where progress and errors go.
        parts: What the launch uses.
        open_browser: Open the app in the browser at the end.

    Returns:
        How it went. Failures have been told to ``notifier``.
    """
    log = server_log()
    try:
        parts.prepare(lambda: notifier.progress("Updating fitlib's app after an update…"))
    except BuildFailed as exc:
        notifier.error(f"fitlib's app couldn't be built, so fitlib wasn't started.\n\n{exc}", log)
        return Outcome.FAILED

    build = parts.build()
    found = parts.running(port)
    if isinstance(found, NotFitlib):
        notifier.error(
            f"Port {port} is used by another program, so fitlib can't start there. "
            f"Close it, or install the app with another port (fitlib app install --port).",
            log,
        )
        return Outcome.FAILED

    outcome = Outcome.STARTED
    if isinstance(found, Running):
        if found.build == build:
            outcome = Outcome.REUSED
        else:
            notifier.progress("Restarting fitlib after an update…")
            try:
                parts.stop(port)
            except CantStop:
                notifier.error(
                    "fitlib is running from a terminal with older code. Stop it there "
                    "(Ctrl+C) and open fitlib again.",
                    log,
                )
                return Outcome.FAILED
            outcome = Outcome.RESTARTED

    if outcome is not Outcome.REUSED:
        try:
            parts.start(port, build)
        except ServerFailed as exc:
            notifier.error(f"fitlib couldn't start.\n\n{exc}", log)
            return Outcome.FAILED

    if open_browser:
        parts.open_browser(server.url(port).replace(server.HOST, "localhost"))
    return outcome
