# Contributing

Use [GitHub issues](https://github.com/cda-tum/mnt-opdom-explorer/issues) for questions, bug reports, and feature requests. For a simulation bug, include the smallest SQD layout that reproduces it, the target function and encoding, the engine and sweep settings, and the expected and observed behavior.

## Set up a checkout

Install [uv](https://docs.astral.sh/uv/getting-started/installation/) 0.13.10 or newer and use a Python version listed under [Installation](installation.md).

```sh
git clone https://github.com/cda-tum/mnt-opdom-explorer.git
cd mnt-opdom-explorer
uv sync --locked
uv run --locked prek install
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

The `minimums` session checks the declared minimum direct dependencies on the oldest supported Python version. The `lint` session runs the repository's hooks with prek.

The `docs` dependency group requires Python 3.13 or newer. The Nox `docs` session uses Python 3.14 and builds the Sphinx site into `docs/_build/html/` with warnings treated as errors.

## Refresh the GUI walkthroughs

Whenever you change the interface, compare the affected screens with the README animation and the [2D](guide.md), [search](methods.md), [3D](volume.md), [layout](layouts.md) and [engine](analysis.md) examples. Update changed screenshots, instructions, captions and alternative text in the same pull request.

1. Launch the checkout with `uv run --locked mnt-ode`. Use the bundled `test/resources/or_gate.sqd` and the [versioned Bestagon layout](guide.md#explore-critical-temperature) for the temperature examples. Reproduce the settings on each page. Verify the input, coordinates, units and status before capturing the window. Recheck counts if you rerun a randomized search.
2. Capture the application alone as PNG, without desktop notifications or local paths. The current images use a 1260 × 960 window at 100% scale. Keep labels and controls visible. Drag the divider or rotate a 3D plot if the color scale covers an axis. Replace the corresponding files in `docs/_static/`.
3. Rebuild `docs/_static/or-gate-walkthrough.gif` when any frame changes. Follow **Getting Started** in the README. Capture the welcome screen, gate and engine choices, search settings, axis ranges, Run button and finished grid. Inspect (5.50, 5.00) at all four slider positions. Finish with **Run Another Simulation**, the third-axis settings and a rotated 3D result.
4. In a GIF editor, add a short instruction above each frame and outline the relevant control. Leave each step visible for roughly three seconds, skip simulation waits and loop the sequence. Export at about 920 pixels wide and keep it under 500 KiB. Check the first and last frames and every transition at README width. Keep the numbered text usable with animation disabled.
5. Run the docs and lint checks above. Open `docs/_build/html/index.html`, follow the walkthroughs and inspect the images at full size. The README uses an absolute URL for PyPI, so preview the local GIF directly before merging.

## Submit a change

Exercise the relevant workflow using `test/resources/or_gate.sqd` if you change the interface. Add coverage at the layer that owns the changed behavior and check the end-to-end workflow when changing how layers connect. Describe the behavior change and the checks you ran in your pull request. Include an updated screenshot when the visual change matters to users.

See [Development](development.md) for where the simulation, plotting, and Qt code live.
