"""Nox sessions."""

from __future__ import annotations

import os
import shutil
from pathlib import Path

import nox

nox.needs_version = ">=2024.3.2"
nox.options.default_venv_backend = "uv"

nox.options.sessions = ["lint", "tests", "minimums"]

PYTHON_ALL_VERSIONS = ["3.10", "3.11", "3.12", "3.13"]

if os.environ.get("CI", None):
    nox.options.error_on_missing_interpreters = True


@nox.session(reuse_venv=True)
def lint(session: nox.Session) -> None:
    """Run the linter."""
    if shutil.which("pre-commit") is None:
        session.install("pre-commit")

    session.run("pre-commit", "run", "--all-files", *session.posargs, external=True)


@nox.session(reuse_venv=True, python=PYTHON_ALL_VERSIONS)
def tests(session: nox.Session) -> None:
    """Test the installed wheel using locked dependencies."""
    session.run(
        "uv",
        "sync",
        "--locked",
        "--python",
        str(session.python),
        "--reinstall-package",
        "mnt-ode",
        "--no-editable",
        "--group",
        "test",
        env={"UV_PROJECT_ENVIRONMENT": session.virtualenv.location},
        external=True,
    )
    session.run("pytest", *session.posargs, env={"QT_QPA_PLATFORM": "offscreen"})


@nox.session(reuse_venv=True, python=PYTHON_ALL_VERSIONS)
def minimums(session: nox.Session) -> None:
    """Test the minimum direct dependency versions in an isolated environment."""
    # Exercise application lower bounds with the same pytest and Qt plugin used in CI.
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
    session.run("pytest", "-Wdefault", *session.posargs, env={"QT_QPA_PLATFORM": "offscreen"})
