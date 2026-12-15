# MNT Operational Domain Explorer

[![PyPI](https://img.shields.io/pypi/v/mnt-ode?logo=pypi&style=flat-square)](https://pypi.org/project/mnt-ode/)

Which variations in material parameters can a silicon dangling bond (SiDB) gate tolerate while it still computes the right output?

The Operational Domain Explorer opens SiQAD layouts and uses [fiction](https://github.com/cda-tum/fiction) to test them against a target Boolean function. Plot where a gate works for every input pattern, inspect its simulated charge states, and compare its critical temperature across the same material parameters.

The explorer is part of the [Munich Nanotech Toolkit](https://www.cda.cit.tum.de/research/nanotech/mnt/) at the [Chair for Design Automation](https://www.cda.cit.tum.de/) at the Technical University of Munich.

## Start with your task

Install the explorer with `uv tool install mnt-ode` and launch it with `mnt-ode`. See {doc}`installation` for setup and platform requirements.

::::{container} task-grid

:::{container} task-card
**Simulate your first gate**

Follow the {doc}`OR gate walkthrough <guide>` and inspect the charge states at a sampled point.
:::

:::{container} task-card
**Use your own gate**

{doc}`Prepare a SiQAD layout <layouts>` and choose its input encoding.
:::

:::{container} task-card
**Find boundaries faster**

{doc}`Compare four searches <methods>` and see how to distinguish failed points from gaps in the sampling.
:::

:::{container} task-card
**Explore a third parameter**

{doc}`Rotate a 3D domain <volume>`, inspect a slice and map critical temperature across a volume.
:::

:::{container} task-card
**Plan or interpret a sweep**

Choose {doc}`analysis settings <analysis>` and [compare thermal robustness](guide.md#explore-critical-temperature).
:::

:::{container} task-card
**Work on the explorer**

Set up {doc}`local checks <contributing>` and follow the {doc}`simulation workflow through the code <development>`.
:::

::::

![OR gate charge distribution beside a two-dimensional operational domain, with one parameter point selected](_static/or-gate-domain.png)

```{toctree}
:maxdepth: 1
:caption: User Guide
:hidden:

installation
guide
methods
volume
layouts
analysis
references
```

```{toctree}
:maxdepth: 1
:caption: Developers
:hidden:

contributing
development
```
