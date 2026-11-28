"""Write and remove ``Fitlib.app``, the macOS app that runs ``fitlib app start``.

The app is a small bundle: ``Info.plist``, a shell script and an icon. Apps opened from
Finder or the Dock get a bare ``PATH`` (and Node usually comes from a version manager), so
the full paths to ``uv`` and Node's folder are written into the script when it's installed.
"""

from __future__ import annotations

import plistlib
import shlex
import shutil
import subprocess
import tempfile
from pathlib import Path

from fitlib.desktop.paths import PACKAGE_DIR, log_dir

APP_NAME = "Fitlib.app"
BUNDLE_ID = "local.fitlib.launcher"
EXECUTABLE = "fitlib"
ICON_NAME = "fitlib"
ICON_PNG = PACKAGE_DIR / "desktop" / "icon.png"
SYSTEM_PATH = "/usr/bin:/bin:/usr/sbin:/sbin"
# The sizes macOS wants in an icon set, each at 1x and 2x.
ICON_SIZES = (16, 32, 128, 256, 512)


class NotOurs(RuntimeError):
    """The folder at the app's place isn't an app fitlib installed, so it's left alone."""


def info_plist() -> dict[str, object]:
    """Describe the app to macOS.

    Returns:
        The ``Info.plist`` entries. ``LSUIElement`` keeps it out of the Dock while it runs
        (it only opens the browser and exits); a Dock item you add stays.
    """
    return {
        "CFBundleName": "fitlib",
        "CFBundleDisplayName": "fitlib",
        "CFBundleIdentifier": BUNDLE_ID,
        "CFBundleExecutable": EXECUTABLE,
        "CFBundleIconFile": ICON_NAME,
        "CFBundlePackageType": "APPL",
        "CFBundleVersion": "1",
        "CFBundleShortVersionString": "1.0",
        "LSUIElement": True,
    }


def launch_script(root: Path, uv: Path, node_dir: Path | None, port: int) -> str:
    """Write the script the app runs.

    Args:
        root: The fitlib checkout.
        uv: The ``uv`` program.
        node_dir: The folder holding ``node`` and ``npm``, if found.
        port: The port fitlib serves on.

    Returns:
        A bash script that runs ``fitlib app start --gui`` in the checkout, logging to
        ``~/Library/Logs/fitlib/launcher.log``. If ``uv`` or the checkout has gone, it
        says to install the app again.
    """
    folders = [str(node_dir)] if node_dir else []
    path = ":".join([*folders, str(uv.parent), SYSTEM_PATH])
    q = shlex.quote
    log = log_dir() / "launcher.log"
    gone = (
        "fitlib can't start: uv or the fitlib folder has moved. "
        "Run `fitlib app install` again from the fitlib folder."
    )
    return f"""#!/bin/bash
# Written by `fitlib app install`. Starts fitlib and opens it in the browser.
export PATH={q(path)}
if [ ! -x {q(str(uv))} ] || [ ! -d {q(str(root))} ]; then
  /usr/bin/osascript -e 'on run argv' \\
    -e 'display dialog (item 1 of argv) with title "fitlib" buttons {{"OK"}} with icon caution' \\
    -e 'end run' -- {q(gone)}
  exit 1
fi
mkdir -p {q(str(log.parent))}
cd {q(str(root))} || exit 1
exec {q(str(uv))} run --project {q(str(root))} \\
  fitlib app start --gui --port {port} >> {q(str(log))} 2>&1
"""


def make_icns(png: Path, icns: Path) -> bool:
    """Turn the 1024 px icon into a macOS ``.icns``, with ``sips`` and ``iconutil``.

    Args:
        png: The 1024 px PNG.
        icns: Where to write the ``.icns``.

    Returns:
        Whether it was made; false where the tools are missing (not macOS).
    """
    sips, iconutil = shutil.which("sips"), shutil.which("iconutil")
    if not sips or not iconutil:
        return False
    with tempfile.TemporaryDirectory() as tmp:
        iconset = Path(tmp) / "fitlib.iconset"
        iconset.mkdir()
        for size in ICON_SIZES:
            for scale, suffix in ((1, ""), (2, "@2x")):
                out = iconset / f"icon_{size}x{size}{suffix}.png"
                pixels = str(size * scale)
                subprocess.run(
                    [sips, "-z", pixels, pixels, str(png), "--out", str(out)],
                    check=True,
                    capture_output=True,
                )
        subprocess.run(
            [iconutil, "-c", "icns", str(iconset), "-o", str(icns)],
            check=True,
            capture_output=True,
        )
    return True


def is_ours(app: Path) -> bool:
    """Check that an app bundle is one fitlib installed.

    Args:
        app: The bundle's folder.

    Returns:
        Whether its ``Info.plist`` has fitlib's bundle id.
    """
    try:
        with (app / "Contents" / "Info.plist").open("rb") as handle:
            return plistlib.load(handle).get("CFBundleIdentifier") == BUNDLE_ID
    except OSError, plistlib.InvalidFileException, ValueError:
        return False


def install(dest: Path, root: Path, uv: Path, node_dir: Path | None, port: int) -> Path:
    """Write ``Fitlib.app`` into a folder, replacing one fitlib installed there before.

    Args:
        dest: The folder for the app, e.g. ``~/Applications``.
        root: The fitlib checkout.
        uv: The ``uv`` program.
        node_dir: The folder holding ``node`` and ``npm``, if found.
        port: The port fitlib serves on.

    Returns:
        The app's folder.

    Raises:
        NotOurs: Something else is already at ``dest/Fitlib.app``.
    """
    app = dest / APP_NAME
    if app.exists():
        if not is_ours(app):
            raise NotOurs(f"{app} is already there and isn't fitlib's app, so it was left alone.")
        shutil.rmtree(app)
    contents = app / "Contents"
    (contents / "MacOS").mkdir(parents=True)
    (contents / "Resources").mkdir()
    with (contents / "Info.plist").open("wb") as handle:
        plistlib.dump(info_plist(), handle)
    script = contents / "MacOS" / EXECUTABLE
    script.write_text(launch_script(root, uv, node_dir, port))
    script.chmod(0o755)
    make_icns(ICON_PNG, contents / "Resources" / f"{ICON_NAME}.icns")
    app.touch()  # so Finder and the Dock pick up the icon
    return app


def uninstall(dest: Path) -> bool:
    """Remove ``Fitlib.app`` from a folder, if fitlib installed it.

    Args:
        dest: The folder the app is in.

    Returns:
        Whether it was removed (false if there was none).

    Raises:
        NotOurs: Something else is at ``dest/Fitlib.app``.
    """
    app = dest / APP_NAME
    if not app.exists():
        return False
    if not is_ours(app):
        raise NotOurs(f"{app} isn't fitlib's app, so it was left alone.")
    shutil.rmtree(app)
    return True
