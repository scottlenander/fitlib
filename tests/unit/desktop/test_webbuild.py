"""Keeping the browser app built: the source fingerprint and when to run npm."""

from __future__ import annotations

from pathlib import Path

import pytest

from fitlib.api.build import WEB_STAMP
from fitlib.desktop.webbuild import (
    BuildFailed,
    Built,
    current_stamp,
    prepare_web,
    read_stamp,
)


class FakeNpm:
    """Records npm commands, and builds by writing ``web_dist/index.html`` (as Vite does).

    Args:
        package: The package folder the build goes into.
        fail: The command that fails (``"ci"`` or ``"build"``), if any.

    Attributes:
        commands: The npm subcommands run, in order (``"ci"``, ``"build"``).
    """

    def __init__(self, package: Path, fail: str | None = None) -> None:
        self.package = package
        self.fail = fail
        self.commands: list[str] = []

    def __call__(self, command: list[str], cwd: Path) -> tuple[int, str]:
        """Run an npm command, as far as the launcher can tell.

        Args:
            command: ``["npm", "ci"]`` or ``["npm", "run", "build"]``.
            cwd: The ``web/`` folder.

        Returns:
            Exit code 1 with long output for the failing step, else 0.
        """
        step = command[-1]
        self.commands.append(step)
        if step == self.fail:
            return 1, "first line\n" + "\n".join(f"line {n}" for n in range(30)) + "\nboom"
        if step == "build":
            dist = self.package / "web_dist"
            # Vite empties the folder first, stamp included.
            if dist.exists():
                for path in dist.iterdir():
                    path.unlink()
            dist.mkdir(exist_ok=True)
            (dist / "index.html").write_text("<html>")
        return 0, ""


@pytest.fixture
def checkout(tmp_path: Path) -> Path:
    """A checkout with a small browser app and its installed packages.

    Args:
        tmp_path: Pytest's per-test temporary folder.

    Returns:
        The checkout's folder; the package is ``src/fitlib`` inside it.
    """
    web = tmp_path / "web"
    (web / "src").mkdir(parents=True)
    (web / "public").mkdir()
    (web / "node_modules").mkdir()
    (web / "src" / "main.tsx").write_text("main")
    (web / "src" / "format.test.ts").write_text("test")
    (web / "public" / "favicon.svg").write_text("<svg/>")
    (web / "index.html").write_text("<html>")
    (web / "package.json").write_text("{}")
    (web / "package-lock.json").write_text("lock 1")
    (web / "vite.config.ts").write_text("config")
    (web / "tsconfig.json").write_text("{}")
    (tmp_path / "src" / "fitlib").mkdir(parents=True)
    return tmp_path


def package(checkout: Path) -> Path:
    """The package folder inside a checkout.

    Args:
        checkout: The checkout.

    Returns:
        ``src/fitlib``.
    """
    return checkout / "src" / "fitlib"


def built(checkout: Path) -> FakeNpm:
    """Build once, so the checkout starts up to date.

    Args:
        checkout: The checkout.

    Returns:
        The fake npm used.
    """
    npm = FakeNpm(package(checkout))
    prepare_web(checkout, package(checkout), run=npm)
    return npm


@pytest.mark.parametrize(
    "changed",
    ["src/main.tsx", "public/favicon.svg", "index.html", "package-lock.json", "vite.config.ts"]
    + ["tsconfig.json", "src/new.tsx"],
)
def test_a_changed_source_changes_the_fingerprint(checkout: Path, changed: str):
    """Any file the build is made from changes the fingerprint.

    Given: the checkout's fingerprint, then one source file changed or added.
    Expect: a different fingerprint.
    """
    before = current_stamp(checkout / "web").fingerprint

    (checkout / "web" / changed).write_text("changed")

    assert current_stamp(checkout / "web").fingerprint != before


@pytest.mark.parametrize("changed", ["src/format.test.ts", "node_modules/react/index.js"])
def test_tests_and_installed_packages_leave_the_fingerprint(checkout: Path, changed: str):
    """Files that don't go into the build leave the fingerprint alone.

    Given: the checkout's fingerprint, then a test or an installed package changed.
    Expect: the same fingerprint.
    """
    before = current_stamp(checkout / "web").fingerprint

    path = checkout / "web" / changed
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("changed")

    assert current_stamp(checkout / "web").fingerprint == before


def test_first_build_installs_builds_and_stamps(checkout: Path):
    """With no stamp yet, the packages are installed and the app built and stamped.

    Given: a checkout never built by the launcher.
    Expect: ``npm ci`` then ``npm run build``; the stamp matches the sources.
    """
    npm = FakeNpm(package(checkout))

    result = prepare_web(checkout, package(checkout), run=npm)

    assert result == Built.BUILT
    assert npm.commands == ["ci", "build"]
    assert read_stamp(package(checkout) / WEB_STAMP) == current_stamp(checkout / "web")


def test_nothing_runs_when_up_to_date(checkout: Path):
    """An unchanged checkout isn't built again.

    Given: a built checkout.
    Expect: up to date, nothing run, and ``on_build`` not called.
    """
    built(checkout)
    npm = FakeNpm(package(checkout))
    told: list[str] = []

    result = prepare_web(checkout, package(checkout), run=npm, on_build=lambda: told.append("x"))

    assert result == Built.UP_TO_DATE
    assert (npm.commands, told) == ([], [])


def test_a_source_change_builds_without_reinstalling(checkout: Path):
    """A changed source file rebuilds, keeping the installed packages.

    Given: a built checkout, then ``src/main.tsx`` changed.
    Expect: only ``npm run build``, after ``on_build`` is told.
    """
    built(checkout)
    (checkout / "web" / "src" / "main.tsx").write_text("new")
    npm = FakeNpm(package(checkout))
    told: list[str] = []

    result = prepare_web(checkout, package(checkout), run=npm, on_build=lambda: told.append("x"))

    assert result == Built.BUILT
    assert (npm.commands, told) == (["build"], ["x"])


def test_a_new_lock_reinstalls_the_packages(checkout: Path):
    """New package versions (a changed lock) are installed before building.

    Given: a built checkout, then the lock file changed.
    Expect: ``npm ci`` then ``npm run build``.
    """
    built(checkout)
    (checkout / "web" / "package-lock.json").write_text("lock 2")
    npm = FakeNpm(package(checkout))

    prepare_web(checkout, package(checkout), run=npm)

    assert npm.commands == ["ci", "build"]


def test_missing_packages_are_installed(checkout: Path):
    """A checkout without ``node_modules`` (a fresh clone) gets its packages first.

    Given: a built checkout, then ``node_modules`` removed and a source changed.
    Expect: ``npm ci`` then ``npm run build``.
    """
    built(checkout)
    (checkout / "web" / "node_modules").rmdir()
    (checkout / "web" / "src" / "main.tsx").write_text("new")
    npm = FakeNpm(package(checkout))

    prepare_web(checkout, package(checkout), run=npm)

    assert npm.commands == ["ci", "build"]


def test_a_missing_build_is_built_even_with_a_stamp(checkout: Path):
    """A stamp without the built app (deleted by hand) still builds.

    Given: a built checkout, then ``web_dist/index.html`` removed (the stamp kept).
    Expect: built again.
    """
    built(checkout)
    (package(checkout) / "web_dist" / "index.html").unlink()

    assert prepare_web(checkout, package(checkout), run=FakeNpm(package(checkout))) == Built.BUILT


@pytest.mark.parametrize(
    ("step", "message"),
    [("ci", "Installing the browser app's packages failed"), ("build", "Building")],
)
def test_a_failed_step_says_why_and_leaves_no_stamp(checkout: Path, step: str, message: str):
    """A failed install or build raises with the end of its output, and the next try builds.

    Given: a checkout never built, with ``npm ci`` or ``npm run build`` failing.
    Expect: ``BuildFailed`` naming the step, with the last lines of output (not the first);
    no stamp written.
    """
    npm = FakeNpm(package(checkout), fail=step)

    with pytest.raises(BuildFailed, match=message) as failure:
        prepare_web(checkout, package(checkout), run=npm)

    assert "boom" in str(failure.value)
    assert "first line" not in str(failure.value), "only the end of the output should be kept"
    assert read_stamp(package(checkout) / WEB_STAMP) is None


def test_no_checkout_means_nothing_to_build(tmp_path: Path):
    """An installed package has no sources to build from.

    Given: no checkout.
    Expect: skipped, nothing run.
    """
    npm = FakeNpm(tmp_path)

    assert prepare_web(None, tmp_path, run=npm) == Built.SKIPPED
    assert npm.commands == []
