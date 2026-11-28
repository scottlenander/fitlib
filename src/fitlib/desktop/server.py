"""Find, start and stop the fitlib server the launcher runs.

The server runs in the background, detached from the launcher, writing to its log. It's
found and stopped through its own API (``/api/health`` and ``/api/app/quit``), so a
server started some other way is recognised too.
"""

from __future__ import annotations

import json
import os
import signal
import subprocess
import sys
import time
import urllib.request
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from urllib.error import HTTPError, URLError

from fitlib.desktop.paths import server_log, state_file

HOST = "127.0.0.1"
START_TIMEOUT_S = 30.0
STOP_TIMEOUT_S = 15.0
POLL_S = 0.2
LOG_TAIL_LINES = 20


@dataclass(frozen=True)
class Running:
    """A fitlib server answering on the port.

    Attributes:
        version: fitlib's version it runs.
        build: Which code it was started from (see ``fitlib.api.build``).
        can_quit: Whether it can be stopped through its API (started with ``--allow-quit``).
    """

    version: str
    build: str
    can_quit: bool


class NotFitlib:
    """Something other than fitlib answers on the port."""


NOT_FITLIB = NotFitlib()


class ServerFailed(RuntimeError):
    """The server didn't start; the message ends with the end of its log."""


class CantStop(RuntimeError):
    """The server can't be stopped from here: it was started without ``--allow-quit``."""


def url(port: int, path: str = "/") -> str:
    """Build a URL on the local server.

    Args:
        port: The server's port.
        path: The path, starting with ``/``.

    Returns:
        ``http://127.0.0.1:<port><path>``.
    """
    return f"http://{HOST}:{port}{path}"


def running(port: int, timeout: float = 2.0) -> Running | NotFitlib | None:
    """Ask whatever listens on the port whether it's fitlib.

    Args:
        port: The port.
        timeout: Longest to wait for an answer, in seconds.

    Returns:
        The fitlib server's details, ``NOT_FITLIB`` if something else answers, or ``None``
        if nothing listens.
    """
    try:
        with urllib.request.urlopen(url(port, "/api/health"), timeout=timeout) as response:
            body = json.loads(response.read())
        return Running(
            version=str(body["version"]), build=str(body["build"]), can_quit=bool(body["can_quit"])
        )
    except HTTPError:
        return NOT_FITLIB
    except URLError as exc:
        # Refused: nothing listens. Anything else (no answer in time...): something does.
        return None if isinstance(exc.reason, ConnectionRefusedError) else NOT_FITLIB
    except ConnectionRefusedError:
        return None
    except ValueError, KeyError, TypeError, OSError:
        return NOT_FITLIB


def _rotate(log: Path) -> None:
    """Keep the previous run's log as ``<log>.1`` and start a new one.

    Args:
        log: The log file.
    """
    log.parent.mkdir(parents=True, exist_ok=True)
    if log.exists():
        log.replace(log.with_name(log.name + ".1"))


def log_tail(log: Path, lines: int = LOG_TAIL_LINES) -> str:
    """Read the end of a log.

    Args:
        log: The log file.
        lines: How many lines to keep.

    Returns:
        Its last lines, or an empty string if there's no log.
    """
    try:
        return "\n".join(log.read_text(errors="replace").splitlines()[-lines:])
    except OSError:
        return ""


def start(
    port: int,
    config: Path | None,
    build: str,
    log: Path | None = None,
    timeout: float = START_TIMEOUT_S,
) -> int:
    """Start ``fitlib serve --allow-quit`` in the background and wait until it answers.

    Args:
        port: The port to serve on.
        config: The config file to pass on, if one was given to the launcher.
        build: The code's build id, recorded in the state file.
        log: Where the server's output goes; ``~/Library/Logs/fitlib/fitlib.log`` by
            default.
        timeout: Longest to wait for it to answer, in seconds.

    Returns:
        The server's process id.

    Raises:
        ServerFailed: It exited, or didn't answer in time (it's stopped then).
    """
    log = log or server_log()
    _rotate(log)
    command = [sys.executable, "-m", "fitlib"]
    if config is not None:
        command += ["--config", str(config)]
    command += ["serve", "--port", str(port), "--allow-quit"]
    with log.open("ab") as output:
        process = subprocess.Popen(
            command,
            stdin=subprocess.DEVNULL,
            stdout=output,
            stderr=subprocess.STDOUT,
            start_new_session=True,
        )
    if not _wait_until_up(port, process, timeout):
        if process.poll() is not None:
            raise ServerFailed(f"fitlib stopped as it started:\n{log_tail(log)}")
        process.terminate()
        raise ServerFailed(f"fitlib didn't answer within {timeout:.0f} s:\n{log_tail(log)}")
    write_state(process.pid, port, build)
    return process.pid


def _wait_until_up(
    port: int, process: subprocess.Popen[bytes], timeout: float = START_TIMEOUT_S
) -> bool:
    """Wait for a just-started server to answer.

    Args:
        port: Its port.
        process: Its process, to stop waiting if it exits.
        timeout: Longest to wait, in seconds.

    Returns:
        Whether it answers; false if it exited or didn't answer in time.
    """
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if process.poll() is not None:
            return False
        if isinstance(running(port, timeout=1), Running):
            return True
        time.sleep(POLL_S)
    return False


def write_state(pid: int, port: int, build: str) -> None:
    """Record the server the launcher started.

    Args:
        pid: Its process id.
        port: Its port.
        build: Its build id.
    """
    path = state_file()
    path.parent.mkdir(parents=True, exist_ok=True)
    started = datetime.now(UTC).isoformat(timespec="seconds")
    path.write_text(json.dumps({"pid": pid, "port": port, "build": build, "started": started}))


def read_state() -> dict | None:
    """Read what the launcher recorded about the server it started.

    Returns:
        ``pid``, ``port``, ``build`` and ``started``, or ``None`` if nothing is recorded.
    """
    try:
        data = json.loads(state_file().read_text())
        return data if isinstance(data, dict) else None
    except OSError, ValueError:
        return None


def is_fitlib_process(pid: int) -> bool:
    """Check that a process is still a fitlib server, not an unrelated one reusing its id.

    Args:
        pid: The process id.

    Returns:
        Whether it runs ``fitlib ... serve``.
    """
    done = subprocess.run(["ps", "-p", str(pid), "-o", "command="], capture_output=True, text=True)
    command = done.stdout
    return done.returncode == 0 and "fitlib" in command and "serve" in command


def stop(
    port: int,
    timeout: float = STOP_TIMEOUT_S,
    is_ours: Callable[[int], bool] = is_fitlib_process,
) -> bool:
    """Stop the fitlib server on the port, as its Quit button does.

    Args:
        port: The server's port.
        timeout: Longest to wait for it to stop, in seconds.
        is_ours: Checks a recorded process id is still the server (for tests).

    Returns:
        Whether a server was stopped (false if none was running).

    Raises:
        CantStop: It was started without ``--allow-quit`` (from a terminal), or it's
            something other than fitlib.
    """
    found = running(port)
    if found is None:
        return False
    if not isinstance(found, Running) or not found.can_quit:
        raise CantStop("fitlib was started from a terminal: stop it there with Ctrl+C.")
    try:
        request = urllib.request.Request(url(port, "/api/app/quit"), method="POST")
        with urllib.request.urlopen(request, timeout=5):
            pass
    except URLError, ConnectionError:
        pass  # it may have stopped before answering
    if _wait_until_free(port, timeout):
        return True
    # Didn't stop in time: end the process the launcher started, if it's still that one.
    state = read_state()
    if state and state.get("port") == port and is_ours(int(state["pid"])):
        os.kill(int(state["pid"]), signal.SIGTERM)
        if _wait_until_free(port, timeout):
            return True
    raise CantStop(f"fitlib didn't stop within {timeout:.0f} s.")


def _wait_until_free(port: int, timeout: float) -> bool:
    """Wait for nothing to answer on the port.

    Args:
        port: The port.
        timeout: Longest to wait, in seconds.

    Returns:
        Whether the port is free.
    """
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if running(port, timeout=1) is None:
            return True
        time.sleep(POLL_S)
    return False
