# Contributing

Use [GitHub issues](https://github.com/cda-tum/mnt-opdom-explorer/issues) for bugs and feature requests and [GitHub discussions](https://github.com/cda-tum/mnt-opdom-explorer/discussions) for questions. For a simulation bug, include the smallest SQD layout that reproduces it, the target function and encoding, the engine and sweep settings, and the expected and observed behavior.

## Set up a checkout

Install [uv](https://docs.astral.sh/uv/getting-started/installation/) 0.13.10 or newer and use a Python version listed under {doc}`installation`.

```sh
git clone https://github.com/cda-tum/mnt-opdom-explorer.git
cd mnt-opdom-explorer
uv sync --locked
uv run --locked mnt-ode
```

## Run the checks

Use pytest for a fast iteration on your current Python version.

```sh
uv run --locked --group test pytest
uv run --locked --group test pytest test/views/test_application_workflow.py
```

On headless Linux, set `QT_QPA_PLATFORM=offscreen` for direct pytest runs. The Nox test session sets it automatically and runs against a wheel installation.

```sh
uv run --locked nox -s tests
uv run --locked nox -s minimums
uv run --locked nox -s lint
uv run --locked nox -s docs
```

The `minimums` session checks the declared minimum direct dependencies on the oldest supported Python version. The `lint` session runs the repository's hooks with prek. The `docs` session builds the Sphinx site into `docs/_build/html/` with warnings treated as errors.

## Submit a change

Exercise the relevant workflow using `test/resources/or_gate.sqd` if you change the interface. Add coverage at the layer that owns the changed behavior and check the end-to-end workflow when changing how layers connect. Describe the behavior change and the checks you ran in your pull request. Include an updated screenshot when the visual change matters to users.

See {doc}`development` for where the simulation, plotting, and Qt code live.
