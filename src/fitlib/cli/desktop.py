"""The ``fitlib app`` commands: the desktop launcher and its server."""

from __future__ import annotations

from typing import Annotated

import typer

from fitlib.api.build import build_id
from fitlib.cli.common import app, fail, out
from fitlib.desktop import server
from fitlib.desktop.launch import Outcome, default_parts, launch
from fitlib.desktop.notify import default_notifier
from fitlib.desktop.paths import server_log
from fitlib.desktop.server import CantStop, Running

DEFAULT_PORT = 8000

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
