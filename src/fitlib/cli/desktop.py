"""The ``fitlib app`` commands: the desktop launcher and its server."""

from __future__ import annotations

import os
import shutil
import sys
from pathlib import Path
from typing import Annotated

import typer

from fitlib.api.build import build_id
from fitlib.cli.common import app, err, fail, out
from fitlib.desktop import server
from fitlib.desktop.bundle import NotOurs, install, uninstall
from fitlib.desktop.launch import Outcome, default_parts, launch
from fitlib.desktop.notify import default_notifier
from fitlib.desktop.paths import server_log, source_root
from fitlib.desktop.server import CantStop, Running

DEFAULT_PORT = 8000
DEFAULT_DEST = Path("~/Applications")

desktop_app = typer.Typer(
    help="The desktop app: start fitlib in the background and open it, stop it, install it.",
    no_args_is_help=True,
)
app.add_typer(desktop_app, name="app")

PortOption = Annotated[int, typer.Option(min=1, max=65535, help="The port fitlib serves on.")]


@desktop_app.command(
    "start",
    help="Start fitlib in the background (rebuilding the browser app and restarting an older "
    "server if needed) and open it. This is what the desktop app runs.",
)
def app_start(
    ctx: typer.Context,
    port: PortOption = DEFAULT_PORT,
    browser: Annotated[
        bool, typer.Option("--browser/--no-browser", help="Open fitlib in the browser.")
    ] = True,
    gui: Annotated[
        bool,
        typer.Option("--gui", hidden=True, help="Report with notifications and dialogs (the app)."),
    ] = False,
) -> None:
    """Make sure an up-to-date fitlib runs in the background, and open it.

    Args:
        ctx: Typer context holding the config path.
        port: The port fitlib serves on.
        browser: Open it in the browser (``--no-browser`` to not).
        gui: Report through notifications and dialogs, as the desktop app does.

    Raises:
        typer.Exit: It couldn't be started (code 2); the reason has been reported.
    """
    config = ctx.obj.expanduser().resolve() if ctx.obj is not None else None
    outcome = launch(port, default_notifier(gui), default_parts(config), open_browser=browser)
    if outcome is Outcome.FAILED:
        raise typer.Exit(2)
    out.print(
        {
            Outcome.STARTED: "Started fitlib",
            Outcome.REUSED: "fitlib was already running",
            Outcome.RESTARTED: "Restarted fitlib with the updated code",
        }[outcome]
        + f" at {server.url(port).replace(server.HOST, 'localhost')}"
    )


@desktop_app.command("stop", help="Stop fitlib, as its Quit button does.")
def app_stop(port: PortOption = DEFAULT_PORT) -> None:
    """Stop the fitlib server on the port.

    Args:
        port: The port fitlib serves on.

    Raises:
        typer.Exit: It can't be stopped from here (started in a terminal, or not fitlib)
            (code 2).
    """
    try:
        stopped = server.stop(port)
    except CantStop as exc:
        raise fail(str(exc)) from None
    out.print("Stopped fitlib." if stopped else "fitlib isn't running.")


@desktop_app.command("status", help="Say whether fitlib is running, and from which code.")
def app_status(port: PortOption = DEFAULT_PORT) -> None:
    """Report the server on the port.

    Args:
        port: The port fitlib serves on.
    """
    found = server.running(port)
    if found is None:
        out.print(f"fitlib isn't running on port {port}.")
    elif not isinstance(found, Running):
        out.print(f"Another program is using port {port}.")
    else:
        state = server.read_state()
        pid = state.get("pid") if state and state.get("port") == port else None
        how = "by the app" if found.can_quit else "from a terminal"
        current = (
            "up to date" if found.build == build_id() else "older code: open the app to restart it"
        )
        out.print(f"fitlib {found.version} is running on port {port}, started {how} ({current}).")
        if pid is not None and found.can_quit:
            out.print(f"Process {pid}.")
    out.print(f"Log: {server_log()}")


DestOption = Annotated[
    Path, typer.Option("--dest", help="The folder for Fitlib.app.", show_default=True)
]


def _mac_only() -> None:
    """Refuse on systems other than macOS.

    Raises:
        typer.Exit: Not on macOS (code 2).
    """
    if sys.platform != "darwin":
        raise fail("The desktop app is for macOS. Use `fitlib serve --open` instead.")


def find_uv() -> Path | None:
    """Find the ``uv`` program the app will run fitlib with.

    Returns:
        Its full path: the one running this command (``$UV``, set by ``uv run``), else the
        first on ``PATH``; ``None`` if there's none. Links are kept as they are, so an
        upgrade (Homebrew's versioned folders) doesn't leave the app pointing at an old uv.
    """
    found = os.environ.get("UV") or shutil.which("uv")
    return Path(found).absolute() if found else None


@desktop_app.command(
    "install",
    help="Install Fitlib.app (in ~/Applications by default), which starts fitlib and opens it. "
    "Run it from the fitlib folder, and again if you move that folder or change Node.",
)
def app_install(port: PortOption = DEFAULT_PORT, dest: DestOption = DEFAULT_DEST) -> None:
    """Write Fitlib.app for this checkout.

    Args:
        port: The port the app starts fitlib on.
        dest: The folder for the app.

    Raises:
        typer.Exit: Not on macOS, not run from a checkout, no ``uv``, or something else is
            already at the app's place (code 2).
    """
    _mac_only()
    root = source_root()
    if root is None:
        raise fail(
            "The desktop app runs fitlib from its source folder, and this fitlib was "
            "installed as a package. Use `fitlib serve --open` instead."
        )
    uv = find_uv()
    if uv is None:
        raise fail("uv wasn't found. Install it, then run this again.")
    # The folder npm is found in holds node too; npm's link target (inside node_modules)
    # doesn't.
    npm = shutil.which("npm")
    node_dir = Path(npm).absolute().parent if npm else None
    folder = dest.expanduser()
    folder.mkdir(parents=True, exist_ok=True)
    try:
        bundle = install(folder, root, uv, node_dir, port)
    except NotOurs as exc:
        raise fail(str(exc)) from None
    out.print(f"Installed {bundle}.")
    out.print("Drag it from Finder to the Dock to keep it there. Click it to open fitlib.")
    if node_dir is None:
        err.print(
            "[yellow]npm wasn't found, so the app can't rebuild the browser app after an "
            "update. Install Node, then run this again.[/yellow]"
        )


@desktop_app.command("uninstall", help="Remove Fitlib.app. The library is kept.")
def app_uninstall(dest: DestOption = DEFAULT_DEST) -> None:
    """Remove Fitlib.app.

    Args:
        dest: The folder the app is in.

    Raises:
        typer.Exit: Not on macOS, or what's there isn't fitlib's app (code 2).
    """
    _mac_only()
    try:
        removed = uninstall(dest.expanduser())
    except NotOurs as exc:
        raise fail(str(exc)) from None
    out.print("Removed Fitlib.app." if removed else f"Fitlib.app isn't in {dest}.")
