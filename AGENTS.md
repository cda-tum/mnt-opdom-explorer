# MNT Operational Domain Explorer Agent Guide

Read the [contribution guide](.github/CONTRIBUTING.md) and the [documentation](docs/) relevant to the change.

## Repository layout

- `src/mnt/ode/` contains the PyQt6 application. `app.py` starts the GUI and `container.py` wires its dependencies.
- `models/` defines application data and settings. `services/` owns layout I/O, simulation, and plotting. `viewmodels/` coordinates those services and exposes state through Qt signals. `views/` owns widgets and presentation.
- `simulation_process.py` manages the Qt-side worker boundary. `simulation_worker.py` runs native simulation in a separate process.
- `test/` mirrors the application layers. `test/resources/` holds reusable layouts, including the OR gate used by the user guide.
- `docs/` contains the Sphinx and MyST site. `pyproject.toml` defines supported Python versions, packaging, and dependency groups. `noxfile.py` defines local and CI checks.

## Working principles

- Inspect the working tree and preserve existing edits. Keep the diff focused on the assigned task.
- Trace changes through the owning layer and its callers. Keep widgets out of simulation services and keep native work off the Qt GUI thread. Preserve cancellation and reject stale output when changing the worker lifecycle.
- Preserve units, sweep bounds, sampling steps, and the distinction between operational, non-operational, and unsampled points. Show results with the layout, target Boolean function, and simulator settings that produced them.
- Use the pinned `mnt.pyfiction` version when verifying simulator behavior. Check the actual versioned bindings before adopting a new symbol or assumption about the solver.
- Use Google-style Python docstrings for public interfaces. Document units, ownership, and failure behavior where they affect callers. Use clear, established terminology and runnable examples.
- Place tests alongside the relevant layer. Use Qt tests for visible behavior, subprocess tests for the worker boundary, and small SQD fixtures for simulation regressions.
- Keep generated output and local machine settings out of changes. Keep `uv.lock` aligned with changes to dependency groups or constraints.

## Build and validation

| Task                                | Command                                            |
| ----------------------------------- | -------------------------------------------------- |
| Install the development environment | `uv sync --locked`                                 |
| Launch the GUI from the checkout    | `uv run --locked mnt-ode`                          |
| Run the tests on Python 3.14        | `uv run --locked nox -s tests --force-python 3.14` |
| Build the documentation             | `uv run --locked nox -s docs`                      |
| Run repository lint                 | `uv run --locked nox -s lint`                      |
| Check the dependency lockfile       | `uv lock --check`                                  |

Select the Nox test interpreter for the behavior you are verifying. Inspect the final diff and report which checks ran, which passed, and any verification still pending.
