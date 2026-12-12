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

Download the [example OR layout](https://raw.githubusercontent.com/cda-tum/mnt-opdom-explorer/main/test/resources/or_gate.sqd) to follow the walkthrough with the installed application.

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
- For help, open a [GitHub issue](https://github.com/cda-tum/mnt-opdom-explorer/issues) with your OS, Python version, and terminal output.

## 3D graphics

3D plots require OpenGL 2.1 or later. Before a 3D sweep starts, the Explorer checks that PyOpenGL can use Qt’s graphics context. If the check fails, the Explorer keeps your settings and explains how to restore 3D plotting.

- On Windows, install or update the graphics driver for your GPU. Qt’s software driver can report OpenGL support even when PyOpenGL cannot use it.
- On Linux, install or update the OpenGL driver for your graphics hardware, such as Mesa.
- On macOS, check for system updates.
- If you’re using a remote desktop, try a local desktop session with OpenGL support.

Restart the Explorer after changing the graphics setup. To continue in 2D without OpenGL, set **Z** to **None**.
