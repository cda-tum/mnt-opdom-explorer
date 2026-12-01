# MNT Operational Domain Explorer

[![CI](https://github.com/cda-tum/mnt-opdom-explorer/actions/workflows/ci.yml/badge.svg)](https://github.com/cda-tum/mnt-opdom-explorer/actions/workflows/ci.yml)
[![License](https://img.shields.io/badge/license-Prosperity%203.0.0-blue)](https://github.com/cda-tum/mnt-opdom-explorer/blob/main/LICENSE.md)

Which variations in material parameters can a silicon dangling bond (SiDB) gate tolerate while it still computes the right output?
The Operational Domain Explorer is a desktop application for answering that question. Open a SiQAD gate layout, choose the Boolean function it should implement, and sweep two or three physical parameters. The explorer uses the [fiction simulator](https://github.com/cda-tum/fiction) to map where the gate works for every input pattern.

![A simulated OR gate with its charge distribution next to its operational domain](https://raw.githubusercontent.com/cda-tum/mnt-opdom-explorer/main/docs/_static/or-gate-domain.png)

## Run your first simulation

Use standard CPython 3.11–3.15 on Linux (x86-64 or ARM64), macOS (Apple Silicon), or Windows (x86-64). Install [uv](https://docs.astral.sh/uv/getting-started/installation/), then run these commands in a desktop session.

```sh
git clone https://github.com/cda-tum/mnt-opdom-explorer.git
cd mnt-opdom-explorer
uv run --locked mnt-ode
```

1. Select **Browse Files** and open `test/resources/or_gate.sqd` from your checkout.
2. Check that **Target Boolean Function** is **OR**. Choose **Grid Search** and leave the Z axis at **None** for a two-dimensional plot. Set the X and Y step sizes to 0.5 for a coarse first pass.
3. Select **Run Operational Domain Simulation**. Click a point in the finished plot and use the slider beneath the layout to inspect the charge distribution for each input pattern.

Select **Critical temperature** under **Operational Domain** to color each operational point by its critical temperature in kelvin.

The [user guide](https://github.com/cda-tum/mnt-opdom-explorer/blob/main/docs/guide.md) covers preparing your own layout, choosing a search algorithm, and interpreting the plot.

## Development

From a checkout, run the tests on your current Python version.

```sh
uv run --locked --group test pytest
```

On a headless Linux machine, set `QT_QPA_PLATFORM=offscreen` before running tests. Run `uv run nox -s tests` for the supported Python versions, `uv run nox -s lint` for pre-commit checks, or `uv run nox -s docs` to build the user guide in `docs/_build/html/`.

CI also installs and checks the application wheel on free-threaded CPython 3.13t–3.15t. Running the GUI there requires free-threaded wheels for PyQt6 and mnt.pyfiction. The full tests run automatically when both locked packages supply compatible wheels.

## Releases

Publish a GitHub Release from a version tag such as `v1.2.3`. The CD workflow builds the wheel from the source distribution, launches the installed application on all four runner platforms, and publishes both artifacts using PyPI Trusted Publishing. The publisher for `mnt-ode` must identify the GitHub repository `cda-tum/mnt-opdom-explorer`, workflow `cd.yml`, and environment `pypi`.

## Citation and acknowledgements

If you use the explorer in research, cite Marcel Walter, Jan Drewniok, Samuel Sze Hang Ng, Konrad Walus, and Robert Wille, “Reducing the Complexity of Operational Domain Computation in Silicon Dangling Bond Logic,” NANOARCH 2023. [Paper](https://doi.org/10.1145/3611315.3633246) · [Citation metadata](https://github.com/cda-tum/mnt-opdom-explorer/blob/main/CITATION.cff)

The Operational Domain Explorer is part of the Munich Nanotech Toolkit, developed at the [Chair for Design Automation](https://www.cda.cit.tum.de/) at the [Technical University of Munich](https://www.tum.de/). The toolkit has received support from the Bavarian State Ministry for Science and Arts through the Distinguished Professorship Program.

The software is distributed under the [Prosperity Public License 3.0.0](https://github.com/cda-tum/mnt-opdom-explorer/blob/main/LICENSE.md).
