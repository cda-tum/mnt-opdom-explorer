"""Local and CI checks for the Operational Domain Explorer."""

from __future__ import annotations

import os
from pathlib import Path

import nox

nox.needs_version = ">=2026.10.20"
nox.options.default_venv_backend = "uv"
nox.options.error_on_missing_interpreters = bool(os.environ.get("CI"))
nox.options.sessions = ["lint", "tests", "minimums"]
PYTHON_VERSIONS = nox.project.python_versions(nox.project.load_toml("pyproject.toml"))


@nox.session(venv_backend="none")
def lint(session: nox.Session) -> None:
    """Run the same hooks locally and in CI."""
    session.run("uv", "run", "--locked", "prek", "run", "--all-files", *session.posargs)


@nox.session(reuse_venv=True, python=PYTHON_VERSIONS)
def tests(session: nox.Session) -> None:
    """Install the project as a wheel and run the test suite offscreen."""
    session.run(
        "uv",
        "sync",
        "--locked",
        "--no-default-groups",
        "--group",
        "test",
        "--python",
        str(session.python),
        "--no-editable",
        "--reinstall-package",
        "mnt-ode",
        env={"UV_PROJECT_ENVIRONMENT": session.virtualenv.location},
        external=True,
    )
    session.run("pytest", *session.posargs, env={"QT_QPA_PLATFORM": "offscreen"})


@nox.session(reuse_venv=True, python=["3.13t", "3.14t", "3.15t"])
def freethreaded(session: nox.Session) -> None:
    """Check packaging on free-threaded Python, then test the GUI if native wheels exist."""
    session.install("--no-deps", "--reinstall-package", "mnt-ode", ".", "packaging>=26.2")
    missing = session.run("python", "scripts/check_free_threaded_wheel.py", silent=True)
    if missing:
        session.warn(f"Full GUI tests need compatible wheels for {', '.join(missing.splitlines())}")
        return
    tests(session)


@nox.session(reuse_venv=True, python="3.11")
def minimums(session: nox.Session) -> None:
    """Exercise direct dependency lower bounds on the oldest supported Python."""
    test_tools = Path(session.create_tmp()) / "test-requirements.txt"
    session.run(
        "uv",
        "export",
        "--locked",
        "--only-group",
        "test",
        "--no-hashes",
        "--output-file",
        str(test_tools),
        "--quiet",
        external=True,
    )
    session.install(".", "--resolution=lowest-direct", "--reinstall-package", "mnt-ode", "-r", str(test_tools))
    session.run("pytest", *session.posargs, env={"QT_QPA_PLATFORM": "offscreen"})


@nox.session(reuse_venv=True, python="3.14")
def docs(session: nox.Session) -> None:
    """Build the user guide and fail on Sphinx warnings and missing references."""
    session.run(
        "uv",
        "sync",
        "--locked",
        "--only-group",
        "docs",
        env={"UV_PROJECT_ENVIRONMENT": session.virtualenv.location},
        external=True,
    )
    session.run("sphinx-build", "-n", "-W", "--keep-going", "-b", "html", "docs", "docs/_build/html", *session.posargs)
