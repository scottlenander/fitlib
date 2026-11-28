"""Finding, starting and stopping the server, with real server processes."""

from __future__ import annotations

import subprocess
import sys
import threading
from collections.abc import Generator
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

import pytest

from fitlib.desktop import server
from fitlib.desktop.paths import state_file
from fitlib.desktop.server import NOT_FITLIB, CantStop, Running, ServerFailed


class Other(BaseHTTPRequestHandler):
    """Another program's web server: answers every request with a plain page."""

    def do_GET(self) -> None:
        """Answer with a page that isn't fitlib's health."""
        self.send_response(200)
        self.end_headers()
        self.wfile.write(b"<html>something else</html>")

    def log_message(self, format: str, *args: object) -> None:
        """Keep quiet.

        Args:
            format: The message format.
            *args: Its values.
        """


@pytest.fixture
def other_program(port: int) -> Generator[int]:
    """Run another program's web server on a port.

    Args:
        port: The port.

    Yields:
        The port; the server stops after the test.
    """
    httpd = HTTPServer(("127.0.0.1", port), Other)
    thread = threading.Thread(target=httpd.serve_forever, daemon=True)
    thread.start()
    yield port
    httpd.shutdown()
    httpd.server_close()


def test_start_find_and_stop_a_server(port: int, config: Path, tmp_path: Path):
    """The launcher starts a server, finds it, and stops it through its API.

    Given: a free port and an empty library.
    Expect: ``start`` returns once it answers and records it; ``running`` gives its build and
    that it can quit; ``stop`` frees the port.
    """
    log = tmp_path / "fitlib.log"
    nothing = server.running(port)

    pid = server.start(port, config, build="abc", log=log)
    try:
        found = server.running(port)
        state = server.read_state()
    finally:
        stopped = server.stop(port)

    assert nothing is None
    assert isinstance(found, Running) and found.can_quit
    assert len(found.build) == 12
    assert state is not None and (state["pid"], state["port"], state["build"]) == (pid, port, "abc")
    assert stopped, "the server should be stopped"
    assert server.running(port) is None, "the port should be free"


def test_stopping_when_nothing_runs(port: int):
    """Stopping with no server running does nothing.

    Given: a free port.
    Expect: ``stop`` returns false.
    """
    assert server.stop(port) is False


def test_another_program_on_the_port(other_program: int):
    """Another program answering on the port isn't taken for fitlib, nor stopped.

    Given: a plain web server on the port.
    Expect: ``running`` says it's not fitlib; ``stop`` refuses.
    """
    assert server.running(other_program) is NOT_FITLIB
    with pytest.raises(CantStop):
        server.stop(other_program)


def test_a_server_started_in_a_terminal_is_left_alone(port: int, config: Path):
    """A server started without ``--allow-quit`` (in a terminal) isn't stopped by the launcher.

    Given: ``fitlib serve`` started directly on the port.
    Expect: ``running`` finds it but it can't quit; ``stop`` raises ``CantStop``, and it's
    still running.
    """
    process = subprocess.Popen(
        [sys.executable, "-m", "fitlib", "--config", str(config), "serve", "--port", str(port)],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    try:
        server._wait_until_up(port, process)
        found = server.running(port)
        with pytest.raises(CantStop, match="Ctrl\\+C"):
            server.stop(port)
        still = server.running(port)
    finally:
        process.kill()
        process.wait()

    assert isinstance(found, Running) and not found.can_quit
    assert isinstance(still, Running), "the terminal's server should still run"


def test_a_server_that_fails_to_start_says_why(port: int, tmp_path: Path):
    """A server that exits as it starts is reported with the end of its log.

    Given: a config file fitlib can't read.
    Expect: ``ServerFailed`` with the log's complaint about the config; no state recorded.
    """
    config = tmp_path / "broken.toml"
    config.write_text("library = [unclosed\n")

    with pytest.raises(ServerFailed, match="stopped as it started") as failure:
        server.start(port, config, build="abc", log=tmp_path / "fitlib.log")

    assert "broken.toml" in str(failure.value)
    assert not state_file().exists(), "a failed start should record nothing"


def test_each_start_keeps_the_previous_log(port: int, tmp_path: Path):
    """The previous run's log is kept as ``.1`` when a new one starts.

    Given: an existing log, then a start that fails.
    Expect: the old log's text in ``fitlib.log.1``, the new run's in ``fitlib.log``.
    """
    log = tmp_path / "fitlib.log"
    log.write_text("the last run\n")
    config = tmp_path / "broken.toml"
    config.write_text("library = [unclosed\n")

    with pytest.raises(ServerFailed):
        server.start(port, config, build="abc", log=log)

    assert (tmp_path / "fitlib.log.1").read_text() == "the last run\n"
    assert "the last run" not in log.read_text()
