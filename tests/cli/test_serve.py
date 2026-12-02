"""``fitlib serve``: the app on localhost, the watcher, recompute, quitting and e2e mode."""

from __future__ import annotations

from pathlib import Path

import pytest
import uvicorn
from fastapi.testclient import TestClient

from fitlib.cli import EXIT_ERROR
from fitlib.services.recompute import BackgroundRecompute
from fitlib.services.watching import Watcher
from tests.cli.conftest import run
from tests.clients import LOCAL
from tests.fixtures.generate import FIT_DIR


@pytest.fixture
def served(monkeypatch: pytest.MonkeyPatch) -> dict:
    """Stop ``fitlib serve`` from really starting a server, and record what it would run.

    Args:
        monkeypatch: Pytest's patcher.

    Returns:
        Filled in by ``serve`` with the ``app``, ``host`` and ``port`` it would run.
    """
    calls: dict = {}

    def fake_run(server: uvicorn.Server) -> None:
        """Record the server's settings instead of running it.

        Args:
            server: The server ``serve`` would run.
        """
        calls.update(
            app=server.config.app, host=server.config.host, port=server.config.port, server=server
        )

    monkeypatch.setattr(uvicorn.Server, "run", fake_run)
    monkeypatch.delenv("FITLIB_E2E", raising=False)
    return calls


def status(web, path: str) -> int:
    """Ask an app for a path, without a real server.

    Args:
        web: The FastAPI app.
        path: The path to GET.

    Returns:
        The response's status code.
    """
    with TestClient(web, base_url=LOCAL) as client:
        return client.get(path).status_code


def test_serve_runs_the_app_on_localhost(config: Path, tmp_path: Path, served: dict):
    """``fitlib serve`` runs the app for the configured library on 127.0.0.1:8000.

    Given: a config file and no options.
    Expect: the server runs on 127.0.0.1:8000 over the configured library, without the
    ``/e2e`` routes, and says where it's serving.
    """
    result = run(config, "serve")

    assert result.exit_code == 0, result.output
    assert (served["host"], served["port"]) == ("127.0.0.1", 8000)
    assert served["app"].state.config.library == tmp_path / "library"
    assert status(served["app"], "/api/health") == 200
    assert status(served["app"], "/e2e/rides") == 404, "no test shortcuts outside e2e mode"
    with TestClient(served["app"], base_url="http://rebind.example") as client:
        assert client.get("/api/health").status_code == 421, "should answer only localhost"
    assert "http://localhost:8000/" in result.output


def test_serve_watches_folders_unless_told_not_to(config: Path, served: dict):
    """``fitlib serve`` watches the watched folders, unless given ``--no-watch``.

    Given: ``serve``, then ``serve --no-watch``.
    Expect: a watcher in the first app, none in the second.
    """
    run(config, "serve")
    watching = served["app"].state.watcher
    run(config, "serve", "--no-watch")

    assert isinstance(watching, Watcher)
    assert served["app"].state.watcher is None


def test_serve_recomputes_outdated_rides_unless_told_not_to(config: Path, served: dict):
    """``fitlib serve`` brings outdated rides up to date in the background, unless told not to.

    Given: ``serve``, then ``serve --no-recompute``.
    Expect: a background recompute in the first app, none in the second.
    """
    run(config, "serve")
    recomputing = served["app"].state.recompute
    run(config, "serve", "--no-recompute")

    assert isinstance(recomputing, BackgroundRecompute)
    assert served["app"].state.recompute is None


def test_serve_lets_the_browser_app_quit_only_when_asked(config: Path, served: dict):
    """``fitlib serve --allow-quit`` lets the Quit button stop this server; plain serve doesn't.

    Given: ``serve``, then ``serve --allow-quit``.
    Expect: health says ``can_quit`` false, then true; quitting the second tells its server
    to exit.
    """
    run(config, "serve")
    with TestClient(served["app"], base_url=LOCAL) as client:
        plain = client.get("/api/health").json()["can_quit"]
    run(config, "serve", "--allow-quit")
    with TestClient(served["app"], base_url=LOCAL) as client:
        allowed = client.get("/api/health").json()["can_quit"]
        client.post("/api/app/quit")

    assert (plain, allowed) == (False, True)
    assert served["server"].should_exit, "the server should be told to exit"


def test_serve_warns_when_listening_beyond_this_computer(config: Path, served: dict):
    """Listening on a non-local address prints a warning, since there is no login.

    Given: ``--host 0.0.0.0 --port 9000``.
    Expect: the server runs there, after a warning, answering requests for any host name
    (it can't know which names reach it).
    """
    result = run(config, "serve", "--host", "0.0.0.0", "--port", "9000")

    assert (served["host"], served["port"]) == ("0.0.0.0", 9000)
    with TestClient(served["app"], base_url="http://192.168.1.5:9000") as client:
        assert client.get("/api/health").status_code == 200
    assert "anyone who can reach this address" in result.output


def test_serve_in_e2e_mode_adds_the_test_shortcuts(
    config: Path, served: dict, monkeypatch: pytest.MonkeyPatch
):
    """With ``FITLIB_E2E=1`` and a fixtures folder, the ``/e2e`` routes are mounted.

    Given: e2e mode, the fixture folder, and a library in the temp folder.
    Expect: the app answers ``/e2e/rides``.
    """
    monkeypatch.setenv("FITLIB_E2E", "1")
    monkeypatch.setenv("FITLIB_E2E_FIXTURES", str(FIT_DIR))

    result = run(config, "serve")

    assert result.exit_code == 0, result.output
    assert status(served["app"], "/e2e/rides") == 200


def test_serve_in_e2e_mode_needs_the_fixtures_folder(
    config: Path, served: dict, monkeypatch: pytest.MonkeyPatch
):
    """E2E mode without a fixtures folder refuses to start.

    Given: ``FITLIB_E2E=1`` and no ``FITLIB_E2E_FIXTURES``.
    Expect: exit code 2 naming the missing variable, and no server.
    """
    monkeypatch.setenv("FITLIB_E2E", "1")
    monkeypatch.delenv("FITLIB_E2E_FIXTURES", raising=False)

    result = run(config, "serve")

    assert result.exit_code == EXIT_ERROR
    assert "FITLIB_E2E_FIXTURES" in result.output
    assert served == {}, "no server should start"


def test_serve_in_e2e_mode_refuses_a_library_outside_temp(
    tmp_path: Path, served: dict, monkeypatch: pytest.MonkeyPatch
):
    """E2E mode won't serve a library that could be real, because reset deletes it.

    Given: e2e mode with a config whose library is under the home folder.
    Expect: exit code 2 explaining why, and no server.
    """
    path = tmp_path / "home.toml"
    path.write_text(f'library = "{Path.home() / ".fitlib" / "library"}"\n')
    monkeypatch.setenv("FITLIB_E2E", "1")
    monkeypatch.setenv("FITLIB_E2E_FIXTURES", str(FIT_DIR))

    result = run(path, "serve")

    assert result.exit_code == EXIT_ERROR
    assert "e2e mode only serves a library inside" in result.output
    assert served == {}, "no server should start"
