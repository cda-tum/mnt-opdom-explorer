# Installation

The explorer runs in a graphical desktop session. Use standard CPython 3.11–3.15 with the following platforms.

| Operating system | Python architecture                                               |
| ---------------- | ----------------------------------------------------------------- |
| Linux            | x86-64 or Arm64                                                   |
| macOS            | Arm64 (Apple Silicon)                                             |
| Windows          | x86-64, including x86-64 Python under emulation on Windows on Arm |

The available PyQt6 and `mnt.pyfiction` wheels determine platform support. On Windows on Arm, explicitly select [x86-64 Python](https://docs.astral.sh/uv/concepts/python-versions/#requesting-a-version) with `--python cpython-3.14-windows-x86_64` when running the commands below.

## Run from a checkout

Install [Git](https://git-scm.com/install/) and [uv](https://docs.astral.sh/uv/getting-started/installation/). Run these commands from a terminal in your desktop session.

```sh
git clone https://github.com/cda-tum/mnt-opdom-explorer.git
cd mnt-opdom-explorer
uv run --locked --no-dev mnt-ode
```

The lockfile pins the dependencies used by the checkout. The repository also includes the OR gate used in the {doc}`first simulation <guide>`.

## Run a published release

When a release is available on [PyPI](https://pypi.org/project/mnt-ode/), run it without a checkout.

```sh
uvx --from mnt-ode mnt-ode
```

Download the [example OR layout](https://raw.githubusercontent.com/cda-tum/mnt-opdom-explorer/main/test/resources/or_gate.sqd) to follow the walkthrough with the installed application.

## Troubleshooting

- If uv reports a missing wheel, check the Python version and architecture against the table above.
- If Qt reports a missing platform plugin or display, launch from your desktop session and use the exact Qt error to identify any missing distribution libraries. The [Qt requirements for Linux](https://doc.qt.io/qt-6/linux-requirements.html) list the X11 platform dependencies.
- For help, open a [GitHub discussion](https://github.com/cda-tum/mnt-opdom-explorer/discussions) with your OS, Python version, and terminal output.
