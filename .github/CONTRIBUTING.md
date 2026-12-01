# Contributing to the MNT Operational Domain Explorer

Use [GitHub Discussions](https://github.com/cda-tum/mnt-opdom-explorer/discussions) to ask questions or discuss an idea. Use the [issue tracker](https://github.com/cda-tum/mnt-opdom-explorer/issues) for reproducible bugs and concrete feature requests.

## Set up the checkout

Install [uv](https://docs.astral.sh/uv/getting-started/installation/) and run these commands from the repository root.

```sh
uv sync --locked
uv run --locked prek install
uv run --locked nox -s tests --force-python 3.14
uv run --locked nox -s lint
```

Run `uv run --locked mnt-ode` in a desktop session to verify changes to the GUI. Run `uv run --locked nox -s docs` for documentation changes. The [documentation](../docs/) and [agent guide](../AGENTS.md) describe the application layers and checks.

In your pull request, explain the user-visible change and the checks you ran. For a simulation or plotting change, include a small shareable SQD layout, the target Boolean function, the simulator and search settings, and the expected result.
