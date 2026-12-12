# Installation

The explorer runs in a graphical desktop session. Use standard CPython 3.11–3.15 with the following platforms.

| Operating system | Python architecture   | Requirements for the locked wheels       |
| ---------------- | --------------------- | ---------------------------------------- |
| Linux            | x86-64                | glibc 2.34 or newer                      |
| Linux            | Arm64                 | glibc 2.39 or newer                      |
| macOS            | Arm64 (Apple Silicon) | macOS 14 or newer                        |
| Windows          | x86-64, Arm64         | Use Python for your Windows architecture |

On Windows on Arm, use native Arm64 Python. The `mnt-pyfiction` 0.9.0 wheels support it directly.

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

Install [Git](https://git-scm.com/install/) and uv. Run these commands from a terminal in your desktop session.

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

## 3D graphics

3D plots require OpenGL 2.1 or later. Before a 3D sweep starts, the Explorer checks that PyOpenGL can use Qt’s graphics context. If the check fails, the Explorer keeps your settings and explains how to restore 3D plotting.

- On Windows, install or update the graphics driver for your GPU. Qt’s software driver can report OpenGL support even when PyOpenGL cannot use it.
- On Linux, install or update the OpenGL driver for your graphics hardware, such as Mesa.
- On macOS, check for system updates.
- If you’re using a remote desktop, try a local desktop session with OpenGL support.

Restart the Explorer after changing the graphics setup. To continue in 2D without OpenGL, set **Z** to **None**.
