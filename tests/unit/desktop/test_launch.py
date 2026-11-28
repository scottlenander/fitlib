"""What a click on the Dock icon does, with the build, servers and browser faked."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path

from fitlib.desktop.launch import Outcome, Parts, launch
from fitlib.desktop.server import NOT_FITLIB, CantStop, NotFitlib, Running, ServerFailed
from fitlib.desktop.webbuild import BuildFailed

PORT = 8000
BUILD = "newbuild0001"


@dataclass
class Told:
    """Records what the launcher told the person.

    Attributes:
        progress: Notifications, in order.
        errors: Error dialogs, in order.
    """

    progress: list[str] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)


class Notifier:
    """A notifier writing into a ``Told``.

    Args:
        told: Where to record messages.
    """

    def __init__(self, told: Told) -> None:
        self.told = told

    def progress(self, text: str) -> None:
        """Record a notification.

        Args:
            text: The message.
        """
        self.told.progress.append(text)

    def error(self, text: str, log: Path) -> None:
        """Record an error dialog.

        Args:
            text: The message.
            log: The log offered.
        """
        self.told.errors.append(text)


@dataclass
class World:
    """The faked surroundings of a launch, and what the launch did to them.

    Attributes:
        on_port: What answers on the port before the launch.
        rebuild: Whether the browser app's sources changed.
        build_fails: Whether building fails.
        stop_refused: Whether the running server refuses to stop (started in a terminal).
        start_fails: Whether a new server fails to start.
        calls: What the launch did, in order: ``"build"``, ``"stop"``, ``"start"`` and
            ``"open <url>"``.
    """

    on_port: Running | NotFitlib | None = None
    rebuild: bool = False
    build_fails: bool = False
    stop_refused: bool = False
    start_fails: bool = False
    calls: list[str] = field(default_factory=list)

    def prepare(self, told: Callable[[], None]) -> None:
        """Rebuild if the sources changed.

        Args:
            told: Called before building.

        Raises:
            BuildFailed: When ``build_fails``.
        """
        if self.rebuild or self.build_fails:
            told()
            self.calls.append("build")
        if self.build_fails:
            raise BuildFailed("Building the browser app failed:\nerror TS2304")

    def stop(self, port: int) -> bool:
        """Stop the running server.

        Args:
            port: Its port.

        Returns:
            True.

        Raises:
            CantStop: When ``stop_refused``.
        """
        if self.stop_refused:
            raise CantStop("started from a terminal")
        self.calls.append("stop")
        return True

    def start(self, port: int, build: str) -> int:
        """Start a server.

        Args:
            port: Its port.
            build: Its build id.

        Returns:
            A process id.

        Raises:
            ServerFailed: When ``start_fails``.
        """
        if self.start_fails:
            raise ServerFailed("fitlib stopped as it started:\nConfigError")
        self.calls.append("start")
        return 1234

    def parts(self) -> Parts:
        """The launch's parts, all faked.

        Returns:
            The parts.
        """
        return Parts(
            start=self.start,
            prepare=self.prepare,
            build=lambda: BUILD,
            running=lambda port: self.on_port,
            stop=self.stop,
            open_browser=lambda url: self.calls.append(f"open {url}"),
        )


def run(world: World) -> tuple[Outcome, Told]:
    """Launch in a faked world.

    Args:
        world: The surroundings.

    Returns:
        How it ended, and what the person was told.
    """
    told = Told()
    return launch(PORT, Notifier(told), world.parts()), told


def fitlib(build: str, can_quit: bool = True) -> Running:
    """A fitlib server on the port.

    Args:
        build: The code it runs.
        can_quit: Whether it was started by the launcher.

    Returns:
        Its details.
    """
    return Running(version="0.1.0", build=build, can_quit=can_quit)


def test_nothing_running_starts_fitlib_and_opens_it():
    """The first click starts fitlib and opens it in the browser.

    Given: nothing on the port; the app already built.
    Expect: started, then the browser opened at localhost; no messages.
    """
    world = World()

    outcome, told = run(world)

    assert outcome == Outcome.STARTED
    assert world.calls == ["start", "open http://localhost:8000/"]
    assert (told.progress, told.errors) == ([], [])


def test_the_same_code_reuses_the_running_server():
    """Clicking again while fitlib runs only opens the browser.

    Given: fitlib running from the same code.
    Expect: reused: nothing stopped or started, the browser opened.
    """
    world = World(on_port=fitlib(BUILD))

    outcome, _ = run(world)

    assert outcome == Outcome.REUSED
    assert world.calls == ["open http://localhost:8000/"]


def test_after_an_update_the_app_is_rebuilt_and_the_server_restarted():
    """After a ``git pull``, the app is rebuilt and the old server replaced.

    Given: changed browser app sources and a server running older code.
    Expect: told about the update and the restart; built, stopped, started, opened.
    """
    world = World(on_port=fitlib("oldbuild0001"), rebuild=True)

    outcome, told = run(world)

    assert outcome == Outcome.RESTARTED
    assert world.calls == ["build", "stop", "start", "open http://localhost:8000/"]
    assert told.progress == [
        "Updating fitlib's app after an update…",
        "Restarting fitlib after an update…",
    ]


def test_an_old_server_from_a_terminal_is_left_and_explained():
    """An older server started in a terminal can't be restarted; the person is told how.

    Given: a server running older code, started without ``--allow-quit``.
    Expect: failed, with a dialog saying to stop it with Ctrl+C; nothing started or opened.
    """
    world = World(on_port=fitlib("oldbuild0001", can_quit=False), stop_refused=True)

    outcome, told = run(world)

    assert outcome == Outcome.FAILED
    assert "Ctrl+C" in told.errors[0]
    assert world.calls == [], "nothing should be started or opened"


def test_another_program_on_the_port():
    """Another program on the port is reported, not touched.

    Given: something other than fitlib on port 8000.
    Expect: failed, with a dialog naming the port; nothing stopped, started or opened.
    """
    world = World(on_port=NOT_FITLIB)

    outcome, told = run(world)

    assert outcome == Outcome.FAILED
    assert "Port 8000 is used by another program" in told.errors[0]
    assert world.calls == []


def test_a_failed_build_starts_nothing():
    """A browser app that doesn't build isn't served, so it never runs against a newer server.

    Given: changed sources that fail to build, with an older server running.
    Expect: failed, with the build's error in the dialog; the old server not stopped,
    nothing started or opened.
    """
    world = World(on_port=fitlib("oldbuild0001"), build_fails=True)

    outcome, told = run(world)

    assert outcome == Outcome.FAILED
    assert "couldn't be built" in told.errors[0]
    assert "TS2304" in told.errors[0]
    assert world.calls == ["build"]


def test_a_server_that_fails_to_start():
    """A server that can't start is reported with its log, and the browser isn't opened.

    Given: nothing on the port; starting fails.
    Expect: failed, with the reason in the dialog.
    """
    world = World(start_fails=True)

    outcome, told = run(world)

    assert outcome == Outcome.FAILED
    assert "ConfigError" in told.errors[0]
    assert world.calls == []


def test_without_the_browser():
    """``--no-browser`` starts fitlib without opening it.

    Given: nothing on the port, ``open_browser=False``.
    Expect: started, nothing opened.
    """
    world = World()

    outcome = launch(PORT, Notifier(Told()), world.parts(), open_browser=False)

    assert outcome == Outcome.STARTED
    assert world.calls == ["start"]
