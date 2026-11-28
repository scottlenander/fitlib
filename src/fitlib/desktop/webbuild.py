"""Keep the browser app built: rebuild it when its sources changed since the last build.

A content fingerprint of the sources is kept next to the build. Comparing contents rather
than file times works after a ``git pull``, which gives every changed file a new time.
"""

from __future__ import annotations

import hashlib
import json
import subprocess
from collections.abc import Callable, Iterable
from dataclasses import dataclass
from enum import StrEnum
from pathlib import Path

from fitlib.api.build import WEB_STAMP

# What the build is made from, inside web/. Tests and dependencies are left out.
SOURCE_DIRS = ("src", "public")
SOURCE_FILES = ("index.html", "package.json", "package-lock.json", "vite.config.ts")
SOURCE_GLOBS = ("tsconfig*.json",)
SKIPPED_SUFFIXES = (".test.ts", ".test.tsx")
LOCK = "package-lock.json"
# How much of a failed build's output to keep for the error.
TAIL_LINES = 20

# Runs a command in a folder and returns its exit code and output (stdout and stderr).
Runner = Callable[[list[str], Path], tuple[int, str]]


class Built(StrEnum):
    """What ``prepare_web`` did."""

    UP_TO_DATE = "up_to_date"
    BUILT = "built"
    SKIPPED = "skipped"


class BuildFailed(RuntimeError):
    """Installing the browser app's packages or building it failed.

    The message names the step and ends with the last lines of its output.
    """


@dataclass(frozen=True)
class Stamp:
    """What the browser app was last built from.

    Attributes:
        fingerprint: The sources' fingerprint.
        lock: The package lock's hash, to know when to reinstall packages.
    """

    fingerprint: str
    lock: str


def _hash_files(root: Path, files: Iterable[Path]) -> str:
    """Hash files by their paths (relative to ``root``) and contents.

    Args:
        root: The folder the paths are taken from.
        files: The files.

    Returns:
        The sha256, as hex.
    """
    digest = hashlib.sha256()
    for path in sorted(files):
        digest.update(path.relative_to(root).as_posix().encode())
        digest.update(b"\0")
        digest.update(path.read_bytes())
        digest.update(b"\0")
    return digest.hexdigest()


def source_files(web: Path) -> list[Path]:
    """List the files the browser app's build is made from.

    Args:
        web: The ``web/`` folder.

    Returns:
        The files, in no particular order.
    """
    files = [
        path
        for folder in SOURCE_DIRS
        if (web / folder).is_dir()
        for path in (web / folder).rglob("*")
        if path.is_file() and not path.name.endswith(SKIPPED_SUFFIXES)
    ]
    files += [web / name for name in SOURCE_FILES if (web / name).is_file()]
    files += [path for pattern in SOURCE_GLOBS for path in web.glob(pattern)]
    return files


def current_stamp(web: Path) -> Stamp:
    """Fingerprint the browser app's sources as they are now.

    Args:
        web: The ``web/`` folder.

    Returns:
        The sources' fingerprint and the package lock's hash.
    """
    lock = web / LOCK
    return Stamp(
        fingerprint=_hash_files(web, source_files(web)),
        lock=_hash_files(web, [lock]) if lock.is_file() else "",
    )


def read_stamp(path: Path) -> Stamp | None:
    """Read the stamp written after the last build.

    Args:
        path: The stamp file.

    Returns:
        The stamp, or ``None`` when there isn't a readable one.
    """
    try:
        data = json.loads(path.read_text())
        return Stamp(fingerprint=str(data["fingerprint"]), lock=str(data["lock"]))
    except OSError, ValueError, KeyError, TypeError:
        return None


def run_command(command: list[str], cwd: Path) -> tuple[int, str]:
    """Run a command and collect its output.

    Args:
        command: The command and its arguments.
        cwd: The folder to run it in.

    Returns:
        Its exit code and its combined output.
    """
    try:
        done = subprocess.run(
            command, cwd=cwd, capture_output=True, text=True, stdin=subprocess.DEVNULL
        )
    except FileNotFoundError:
        return 127, f"{command[0]} was not found."
    return done.returncode, done.stdout + done.stderr


def _tail(output: str) -> str:
    """Keep the end of a command's output.

    Args:
        output: The whole output.

    Returns:
        Its last ``TAIL_LINES`` lines.
    """
    return "\n".join(output.strip().splitlines()[-TAIL_LINES:])


def prepare_web(
    root: Path | None,
    package_dir: Path,
    run: Runner = run_command,
    on_build: Callable[[], None] | None = None,
) -> Built:
    """Build the browser app if its sources changed since the last build.

    Args:
        root: The checkout, or ``None`` for an installed package (nothing to build).
        package_dir: The ``fitlib`` package's folder, where the build goes.
        run: Runs a command (for tests).
        on_build: Called once it's clear a build is needed, before it starts.

    Returns:
        Whether it was up to date, built, or skipped.

    Raises:
        BuildFailed: ``npm ci`` or ``npm run build`` failed; the stamp is left as it was,
            so the next try builds again.
    """
    if root is None or not (root / "web").is_dir():
        return Built.SKIPPED
    web = root / "web"
    stamp_path = package_dir / WEB_STAMP
    old = read_stamp(stamp_path)
    new = current_stamp(web)
    if old == new and (package_dir / "web_dist" / "index.html").is_file():
        return Built.UP_TO_DATE
    if on_build is not None:
        on_build()
    if not (web / "node_modules").is_dir() or old is None or old.lock != new.lock:
        code, output = run(["npm", "ci"], web)
        if code != 0:
            raise BuildFailed(f"Installing the browser app's packages failed:\n{_tail(output)}")
    code, output = run(["npm", "run", "build"], web)
    if code != 0:
        raise BuildFailed(f"Building the browser app failed:\n{_tail(output)}")
    stamp_path.parent.mkdir(parents=True, exist_ok=True)
    stamp_path.write_text(json.dumps({"fingerprint": new.fingerprint, "lock": new.lock}))
    return Built.BUILT
