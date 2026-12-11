# Installation

The explorer runs in a graphical desktop session. Use standard CPython 3.11–3.15 with the following platforms.

| Operating system | Python architecture   | Requirements for the locked wheels                         |
| ---------------- | --------------------- | ---------------------------------------------------------- |
| Linux            | x86-64                | glibc 2.34 or newer                                        |
| Linux            | Arm64                 | glibc 2.39 or newer                                        |
| macOS            | Arm64 (Apple Silicon) | macOS 14 or newer                                          |
| Windows          | x86-64                | x86-64 Python, including under emulation on Windows on Arm |

The available PyQt6 and `mnt.pyfiction` wheels determine platform support. On Windows on Arm, explicitly select [x86-64 Python](https://docs.astral.sh/uv/concepts/python-versions/#requesting-a-version) with `--python cpython-3.14-windows-x86_64` when using uv to install or run the explorer. For pip, create the virtual environment with x86-64 Python.

## Install from PyPI

Install [uv](https://docs.astral.sh/uv/getting-started/installation/), then install the [published release](https://pypi.org/project/mnt-ode/) and launch the explorer.

```sh
uv tool install mnt-ode
mnt-ode
```

For a one-time run, use `uvx mnt-ode`. If you already have an active Python virtual environment, you can install the same package with `python -m pip install mnt-ode` and launch it with `mnt-ode`.

Download the [example OR layout](https://raw.githubusercontent.com/cda-tum/mnt-opdom-explorer/main/test/resources/or_gate.sqd) to follow the walkthrough with the installed application.

## Run from a checkout

Install [Git](https://git-scm.com/install/) and uv. Run these commands from a terminal in your desktop session.

```sh
git clone https://github.com/cda-tum/mnt-opdom-explorer.git
cd mnt-opdom-explorer
uv run --locked --no-dev mnt-ode
```

The lockfile pins the dependencies used by the checkout. The repository also includes the OR gate used in the [first simulation](guide.md).

## Troubleshooting

- If uv reports a missing wheel, check the Python version, architecture, and operating system against the table above.
- If Qt reports a missing platform plugin or display, launch from your desktop session and use the exact Qt error to identify any missing distribution libraries. The [Qt requirements for Linux](https://doc.qt.io/qt-6/linux-requirements.html) list the X11 platform dependencies.
- For help, open a [GitHub issue](https://github.com/cda-tum/mnt-opdom-explorer/issues) with your OS, Python version, and terminal output.
