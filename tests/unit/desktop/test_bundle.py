"""Fitlib.app: the bundle written by ``fitlib app install``, and removing it."""

from __future__ import annotations

import plistlib
import shutil
import subprocess
from pathlib import Path

import pytest
from typer.testing import CliRunner

from fitlib.cli import app as cli
from fitlib.cli import desktop as desktop_cli
from fitlib.desktop import bundle
from fitlib.desktop.bundle import APP_NAME, BUNDLE_ID, NotOurs, install, uninstall

runner = CliRunner(env={"COLUMNS": "200"})

# Records how the app runs uv: its arguments (one a line), then the folder it ran in.
FAKE_UV = """#!/bin/bash
printf '%s\\n' "$@" > "$HOME/uv-args"
pwd >> "$HOME/uv-args"
"""


@pytest.fixture
def places(tmp_path: Path) -> dict[str, Path]:
    """A checkout, uv, Node's folder and Applications, all with spaces in their paths.

    Args:
        tmp_path: Pytest's per-test temporary folder.

    Returns:
        ``root``, ``uv``, ``node`` and ``dest``.
    """
    root = tmp_path / "my code" / "fitlib"
    root.mkdir(parents=True)
    uv = tmp_path / "my tools" / "uv"
    uv.parent.mkdir()
    uv.write_text(FAKE_UV)
    uv.chmod(0o755)
    node = tmp_path / "node 26" / "bin"
    node.mkdir(parents=True)
    dest = tmp_path / "Applications"
    dest.mkdir()
    return {"root": root, "uv": uv, "node": node, "dest": dest}


def installed(places: dict[str, Path], port: int = 8000) -> Path:
    """Install the app into the temp Applications folder.

    Args:
        places: The fixture's folders.
        port: The port.

    Returns:
        The app's folder.
    """
    return install(places["dest"], places["root"], places["uv"], places["node"], port)


def test_the_app_describes_itself_to_macos(places: dict[str, Path]):
    """The bundle has the Info.plist macOS needs to run and show it.

    Given: an installed app.
    Expect: fitlib's bundle id, name, executable and icon; kept out of the Dock while running.
    """
    app = installed(places)

    with (app / "Contents" / "Info.plist").open("rb") as handle:
        info = plistlib.load(handle)

    assert app.name == APP_NAME
    assert info["CFBundleIdentifier"] == BUNDLE_ID
    assert (info["CFBundleName"], info["CFBundleExecutable"]) == ("fitlib", "fitlib")
    assert info["CFBundlePackageType"] == "APPL"
    assert info["LSUIElement"] is True


def test_the_app_runs_fitlib_app_start_in_the_checkout(places: dict[str, Path], home: Path):
    """Clicking the app runs ``uv run fitlib app start`` in the checkout, spaces and all.

    Given: an installed app, with spaces in every path, on port 9100; uv faked to record.
    Expect: the script is executable and runs uv with ``run --project <checkout> fitlib app
    start --gui --port 9100`` from the checkout.
    """
    app = installed(places, port=9100)
    script = app / "Contents" / "MacOS" / "fitlib"

    done = subprocess.run([str(script)], capture_output=True, text=True, env={"HOME": str(home)})

    assert done.returncode == 0, done.stderr
    args = (home / "uv-args").read_text().splitlines()
    root = str(places["root"])
    expected = ["run", "--project", root, "fitlib", "app", "start", "--gui", "--port", "9100"]
    assert args == [*expected, root]


def test_the_app_puts_node_and_uv_on_its_path(places: dict[str, Path]):
    """Node's folder and uv's go on the app's PATH, since apps get a bare one.

    Given: an installed app.
    Expect: the script's PATH starts with Node's folder, then uv's, then the system's.
    """
    script = (installed(places) / "Contents" / "MacOS" / "fitlib").read_text()

    path = f"{places['node']}:{places['uv'].parent}:{bundle.SYSTEM_PATH}"
    assert f"export PATH='{path}'" in script


def test_a_moved_checkout_says_to_install_again(places: dict[str, Path]):
    """If uv or the checkout moves, the app says to install it again instead of failing silently.

    Given: an installed app's script.
    Expect: it checks uv and the checkout exist, with the message to run install again.
    """
    script = (installed(places) / "Contents" / "MacOS" / "fitlib").read_text()

    assert f"[ ! -x '{places['uv']}' ]" in script
    assert "Run `fitlib app install` again" in script


@pytest.mark.skipif(not shutil.which("iconutil"), reason="makes icons with macOS's iconutil")
def test_the_icon_is_made_on_macos(places: dict[str, Path]):
    """On macOS the app gets its icon.

    Given: an installed app, with ``sips`` and ``iconutil`` available.
    Expect: ``Contents/Resources/fitlib.icns``.
    """
    icns = installed(places) / "Contents" / "Resources" / "fitlib.icns"

    assert icns.is_file() and icns.read_bytes()[:4] == b"icns"


def test_no_icon_without_macos_tools(places: dict[str, Path], monkeypatch: pytest.MonkeyPatch):
    """Without macOS's icon tools the app is still installed, without its icon.

    Given: ``sips`` and ``iconutil`` missing.
    Expect: the app installed, with no ``.icns``.
    """
    monkeypatch.setattr(bundle.shutil, "which", lambda name: None)

    app = installed(places)

    assert (app / "Contents" / "MacOS" / "fitlib").is_file()
    assert not (app / "Contents" / "Resources" / "fitlib.icns").exists()


def test_installing_again_replaces_the_app(places: dict[str, Path]):
    """Installing again (another port, a moved folder) replaces fitlib's own app.

    Given: the app installed on port 8000, then again on 9100.
    Expect: one app, starting fitlib on 9100.
    """
    installed(places, port=8000)
    app = installed(places, port=9100)

    assert "--port 9100" in (app / "Contents" / "MacOS" / "fitlib").read_text()
    assert [p.name for p in places["dest"].iterdir()] == [APP_NAME]


def test_another_apps_folder_is_left_alone(places: dict[str, Path]):
    """An app at the same place that isn't fitlib's is never replaced or removed.

    Given: a ``Fitlib.app`` folder without fitlib's bundle id.
    Expect: install and uninstall refuse; the folder and its file stay.
    """
    other = places["dest"] / APP_NAME
    other.mkdir()
    (other / "keep.txt").write_text("mine")

    with pytest.raises(NotOurs):
        installed(places)
    with pytest.raises(NotOurs):
        uninstall(places["dest"])

    assert (other / "keep.txt").read_text() == "mine"


def test_uninstall_removes_the_app(places: dict[str, Path]):
    """Uninstalling removes fitlib's app; a second time there's nothing to remove.

    Given: an installed app.
    Expect: removed, then nothing to remove.
    """
    installed(places)

    assert uninstall(places["dest"]) is True
    assert not (places["dest"] / APP_NAME).exists()
    assert uninstall(places["dest"]) is False


def test_install_and_uninstall_from_the_command_line(
    places: dict[str, Path], monkeypatch: pytest.MonkeyPatch
):
    """``fitlib app install`` writes the app and says to drag it to the Dock.

    Given: macOS, uv found, ``--dest`` a temp folder; then ``fitlib app uninstall``.
    Expect: installed with the Dock hint, then removed.
    """
    monkeypatch.setattr(desktop_cli.sys, "platform", "darwin")
    monkeypatch.setenv("UV", str(places["uv"]))
    dest = str(places["dest"])

    put = runner.invoke(cli, ["app", "install", "--dest", dest, "--port", "9100"])
    removed = runner.invoke(cli, ["app", "uninstall", "--dest", dest])

    assert put.exit_code == 0, put.output
    assert "Drag it from Finder to the Dock" in put.output
    assert removed.output.strip() == "Removed Fitlib.app."


def test_install_keeps_the_links_to_node_and_uv(
    places: dict[str, Path], monkeypatch: pytest.MonkeyPatch, tmp_path: Path
):
    """The app uses the folders npm and uv are found in, not where their links point.

    npm is a link into ``node_modules`` (where there's no ``node``), and Homebrew's uv a link
    into a versioned folder that goes on the next upgrade.

    Given: ``bin/npm`` and ``bin/uv`` as links to files in versioned folders, ``bin`` on PATH.
    Expect: the script's PATH and uv are the ``bin`` folder's, not the link targets'.
    """
    real = tmp_path / "Cellar" / "1.0"
    real.mkdir(parents=True)
    for name in ("npm-cli.js", "uv"):
        (real / name).write_text(FAKE_UV)
        (real / name).chmod(0o755)
    links = tmp_path / "bin"
    links.mkdir()
    (links / "npm").symlink_to(real / "npm-cli.js")
    (links / "uv").symlink_to(real / "uv")
    monkeypatch.setattr(desktop_cli.sys, "platform", "darwin")
    monkeypatch.delenv("UV", raising=False)
    monkeypatch.setenv("PATH", f"{links}:/usr/bin:/bin")

    result = runner.invoke(cli, ["app", "install", "--dest", str(places["dest"])])
    script = (places["dest"] / APP_NAME / "Contents" / "MacOS" / "fitlib").read_text()

    assert result.exit_code == 0, result.output
    assert f"export PATH={links}:{links}:" in script
    assert f"exec {links / 'uv'} run" in script
    assert str(real) not in script, "the app should not point at the versioned folder"


def test_install_is_for_macos_only(places: dict[str, Path], monkeypatch: pytest.MonkeyPatch):
    """On other systems the app can't be installed, and the message says what to use.

    Given: Linux.
    Expect: exit code 2 pointing at ``fitlib serve --open``; nothing written.
    """
    monkeypatch.setattr(desktop_cli.sys, "platform", "linux")

    result = runner.invoke(cli, ["app", "install", "--dest", str(places["dest"])])

    assert result.exit_code == 2
    assert "fitlib serve --open" in result.output
    assert list(places["dest"].iterdir()) == []


def test_install_needs_the_source_folder(places: dict[str, Path], monkeypatch: pytest.MonkeyPatch):
    """An installed package (no checkout) can't make the app, and says what to use instead.

    Given: macOS, but no checkout found.
    Expect: exit code 2 pointing at ``fitlib serve --open``.
    """
    monkeypatch.setattr(desktop_cli.sys, "platform", "darwin")
    monkeypatch.setattr(desktop_cli, "source_root", lambda: None)

    result = runner.invoke(cli, ["app", "install", "--dest", str(places["dest"])])

    assert result.exit_code == 2
    assert "fitlib serve --open" in result.output


def test_the_bash_script_is_valid(places: dict[str, Path]):
    """The app's script is valid bash.

    Given: an installed app.
    Expect: ``bash -n`` finds no syntax errors.
    """
    script = installed(places) / "Contents" / "MacOS" / "fitlib"

    done = subprocess.run(["bash", "-n", str(script)], capture_output=True, text=True)

    assert done.returncode == 0, done.stderr


def test_the_icon_png_is_a_square_1024_image():
    """The committed icon is the 1024 px square macOS icons are made from.

    Given: ``desktop/icon.png``.
    Expect: a PNG, 1024 × 1024.
    """
    data = bundle.ICON_PNG.read_bytes()

    assert data[:8] == b"\x89PNG\r\n\x1a\n"
    width, height = int.from_bytes(data[16:20], "big"), int.from_bytes(data[20:24], "big")
    assert (width, height) == (1024, 1024)
