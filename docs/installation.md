# Installation

The explorer runs in a graphical desktop session. For the PyPI release, use standard CPython 3.11–3.15 with the following platforms.

| Operating system | Python architecture   | Requirements for the locked wheels                         |
| ---------------- | --------------------- | ---------------------------------------------------------- |
| Linux            | x86-64                | glibc 2.34 or newer                                        |
| Linux            | Arm64                 | glibc 2.39 or newer                                        |
| macOS            | Arm64 (Apple Silicon) | macOS 14 or newer                                          |
| Windows          | x86-64                | x86-64 Python, including under emulation on Windows on Arm |

The available PyQt6 and `mnt.pyfiction` wheels determine platform support. On Windows on Arm, install with `uv tool install --python cpython-3.14-windows-x86_64 mnt-ode` to select [x86-64 Python](https://docs.astral.sh/uv/concepts/python-versions/#requesting-a-version).

## Install from PyPI

Install [uv](https://docs.astral.sh/uv/getting-started/installation/), then run these commands to install the [PyPI package](https://pypi.org/project/mnt-ode/) and launch the explorer.

```sh
uv tool install mnt-ode
mnt-ode
```

The welcome screen appears when the desktop application is ready. Download the [example OR layout](https://raw.githubusercontent.com/cda-tum/mnt-opdom-explorer/main/test/resources/or_gate.sqd) and [run your first simulation](guide.md).

![The explorer opens with a drop area for SQD files and a Browse Files button.](_static/welcome.png)

To update an installation managed by uv, close the explorer and run `uv tool upgrade mnt-ode`. Relaunch with `mnt-ode` and check **Help → About** for the installed version.

## Run from a checkout

This checkout pins the development version of fiction by Git commit. The first run compiles its Python bindings. Install Git, a C++20 compiler, and the [Z3 development libraries](https://github.com/Z3Prover/z3/releases). If you unpack a Z3 binary distribution, set `Z3_ROOT` to the directory containing its headers and libraries. On Windows, use a Visual Studio Developer shell for your Python architecture. Native Arm64 Python is supported for this checkout on Windows on Arm.

Run these commands from a terminal in your desktop session. uv caches the compiled fiction wheel for later runs.

```sh
git clone https://github.com/cda-tum/mnt-opdom-explorer.git
cd mnt-opdom-explorer
uv run --locked --no-dev mnt-ode
```

The lockfile pins the dependencies used by the checkout. The repository also includes the OR gate used in the [first simulation](guide.md).

## Troubleshooting

- If your shell cannot find `mnt-ode` after installation, run `uv tool update-shell` and open a new terminal.
- If uv reports a missing wheel, check the Python version, architecture, and operating system against the table above.
- If Qt reports a missing platform plugin or display, launch from your desktop session and use the exact Qt error to identify any missing distribution libraries. The [Qt requirements for Linux](https://doc.qt.io/qt-6/linux-requirements.html) list the X11 platform dependencies.
- If the application opens but cannot load a gate, check the [layout requirements](layouts.md).
- For help, use **Help → Documentation** to open the README, **Email Support** to open your mail client or **Report an Issue** to open the [GitHub issue tracker](https://github.com/cda-tum/mnt-opdom-explorer/issues). Include your OS, application and Python versions, and the exact error message.
