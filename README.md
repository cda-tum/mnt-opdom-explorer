# MNT Operational Domain Explorer

<p align="center">
  <a href="https://www.cda.cit.tum.de/research/nanotech/mnt/">
    <picture>
      <source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/cda-tum/mnt-opdom-explorer/main/docs/_static/mnt_light.svg" width="60%">
      <img src="https://raw.githubusercontent.com/cda-tum/mnt-opdom-explorer/main/docs/_static/mnt_dark.svg" width="60%" alt="Munich Nanotech Toolkit">
    </picture>
  </a>
</p>

<p align="center">
  <a href="https://github.com/cda-tum/mnt-opdom-explorer/releases"><picture><source media="(prefers-color-scheme: dark)"
    srcset="https://img.shields.io/github/v/release/cda-tum/mnt-opdom-explorer?label=Release&amp;color=0071b8&amp;style=flat-square&amp;logo=github&amp;logoColor=f0f6fc&amp;labelColor=212830"><img
    src="https://img.shields.io/github/v/release/cda-tum/mnt-opdom-explorer?label=Release&amp;color=0071b8&amp;style=flat-square&amp;logo=github&amp;logoColor=181717&amp;labelColor=e9eef4" alt="Latest MNT Operational Domain Explorer release"></picture></a>
  <a href="https://mnt-opdom-explorer.readthedocs.io/"><picture><source media="(prefers-color-scheme: dark)"
    srcset="https://img.shields.io/readthedocs/mnt-opdom-explorer?label=Docs&amp;style=flat-square&amp;logo=readthedocs&amp;logoColor=f0f6fc&amp;labelColor=212830"><img
    src="https://img.shields.io/readthedocs/mnt-opdom-explorer?label=Docs&amp;style=flat-square&amp;logo=readthedocs&amp;logoColor=000000&amp;labelColor=e9eef4" alt="Documentation build status"></picture></a>
  <a href="https://github.com/cda-tum/mnt-opdom-explorer/actions/workflows/ci.yml"><picture><source media="(prefers-color-scheme: dark)"
    srcset="https://img.shields.io/github/actions/workflow/status/cda-tum/mnt-opdom-explorer/ci.yml?branch=main&amp;event=push&amp;label=CI&amp;style=flat-square&amp;logo=githubactions&amp;labelColor=212830"><img
    src="https://img.shields.io/github/actions/workflow/status/cda-tum/mnt-opdom-explorer/ci.yml?branch=main&amp;event=push&amp;label=CI&amp;style=flat-square&amp;logo=githubactions&amp;labelColor=e9eef4" alt="CI status on main"></picture></a>
  <a href="https://codecov.io/gh/cda-tum/mnt-opdom-explorer"><picture><source media="(prefers-color-scheme: dark)"
    srcset="https://img.shields.io/codecov/c/github/cda-tum/mnt-opdom-explorer?label=Coverage&amp;style=flat-square&amp;logo=codecov&amp;labelColor=212830"><img
    src="https://img.shields.io/codecov/c/github/cda-tum/mnt-opdom-explorer?label=Coverage&amp;style=flat-square&amp;logo=codecov&amp;labelColor=e9eef4" alt="Code coverage"></picture></a>
  <a href="https://github.com/cda-tum/mnt-opdom-explorer/blob/main/LICENSE.md"><picture><source media="(prefers-color-scheme: dark)"
    srcset="https://img.shields.io/github/license/cda-tum/mnt-opdom-explorer?label=License&amp;color=0071b8&amp;style=flat-square&amp;logo=opensourceinitiative&amp;labelColor=212830"><img
    src="https://img.shields.io/github/license/cda-tum/mnt-opdom-explorer?label=License&amp;color=0071b8&amp;style=flat-square&amp;logo=opensourceinitiative&amp;labelColor=e9eef4" alt="MIT license"></picture></a>
  <a href="https://doi.org/10.1109/NANO63165.2025.11113672"><picture><source media="(prefers-color-scheme: dark)"
    srcset="https://img.shields.io/static/v1?label=IEEE%20NANO&amp;message=2025&amp;color=0071b8&amp;style=flat-square&amp;logo=ieee&amp;logoColor=f0f6fc&amp;labelColor=212830"><img
    src="https://img.shields.io/static/v1?label=IEEE%20NANO&amp;message=2025&amp;color=0071b8&amp;style=flat-square&amp;logo=ieee&amp;logoColor=00629b&amp;labelColor=e9eef4" alt="Operational Domain Explorer paper at IEEE NANO 2025"></picture></a>
</p>

<p align="center">
  <picture><source media="(prefers-color-scheme: dark)"
    srcset="https://img.shields.io/badge/Ubuntu-212830?style=flat-square&amp;logo=ubuntu"><img
    src="https://img.shields.io/badge/Ubuntu-e9eef4?style=flat-square&amp;logo=ubuntu" alt="Ubuntu"></picture>
  <picture><source media="(prefers-color-scheme: dark)"
    srcset="https://img.shields.io/badge/macOS-212830?style=flat-square&amp;logo=apple&amp;logoColor=f0f6fc"><img
    src="https://img.shields.io/badge/macOS-e9eef4?style=flat-square&amp;logo=apple&amp;logoColor=000000" alt="macOS"></picture>
  <picture><source media="(prefers-color-scheme: dark)"
    srcset="https://img.shields.io/badge/Windows-212830?logo=data%3Aimage%2Fsvg%2Bxml%3Bbase64%2CPD94bWwgdmVyc2lvbj0iMS4wIiBlbmNvZGluZz0iVVRGLTgiPz4KPHN2ZyB2ZXJzaW9uPSIxLjEiIHZpZXdCb3g9IjAgMCAyMyAyMyIgeG1sbnM9Imh0dHA6Ly93d3cudzMub3JnLzIwMDAvc3ZnIj4KIDxwYXRoIGQ9Ik0xIDFoMTB2MTBIMXoiIGZpbGw9IiNmMzUzMjUiLz4KIDxwYXRoIGQ9Ik0xMiAxaDEwdjEwSDEyeiIgZmlsbD0iIzgxYmMwNiIvPgogPHBhdGggZD0iTTEgMTJoMTB2MTBIMXoiIGZpbGw9IiMwNWE2ZjAiLz4KIDxwYXRoIGQ9Ik0xMiAxMmgxMHYxMEgxMnoiIGZpbGw9IiNmZmJhMDgiLz4KPC9zdmc%2BCg%3D%3D&amp;style=flat-square"><img
    src="https://img.shields.io/badge/Windows-e9eef4?logo=data%3Aimage%2Fsvg%2Bxml%3Bbase64%2CPD94bWwgdmVyc2lvbj0iMS4wIiBlbmNvZGluZz0iVVRGLTgiPz4KPHN2ZyB2ZXJzaW9uPSIxLjEiIHZpZXdCb3g9IjAgMCAyMyAyMyIgeG1sbnM9Imh0dHA6Ly93d3cudzMub3JnLzIwMDAvc3ZnIj4KIDxwYXRoIGQ9Ik0xIDFoMTB2MTBIMXoiIGZpbGw9IiNmMzUzMjUiLz4KIDxwYXRoIGQ9Ik0xMiAxaDEwdjEwSDEyeiIgZmlsbD0iIzgxYmMwNiIvPgogPHBhdGggZD0iTTEgMTJoMTB2MTBIMXoiIGZpbGw9IiMwNWE2ZjAiLz4KIDxwYXRoIGQ9Ik0xMiAxMmgxMHYxMEgxMnoiIGZpbGw9IiNmZmJhMDgiLz4KPC9zdmc%2BCg%3D%3D&amp;style=flat-square" alt="Windows"></picture>
  <a href="https://pypi.org/project/mnt-ode/"><picture><source media="(prefers-color-scheme: dark)"
    srcset="https://img.shields.io/static/v1?label=PyPI&amp;message=mnt-ode&amp;color=0071b8&amp;style=flat-square&amp;logo=pypi&amp;labelColor=212830"><img
    src="https://img.shields.io/static/v1?label=PyPI&amp;message=mnt-ode&amp;color=0071b8&amp;style=flat-square&amp;logo=pypi&amp;labelColor=e9eef4" alt="mnt-ode on PyPI"></picture></a>
  <a href="https://mnt-opdom-explorer.readthedocs.io/en/latest/installation.html"><picture><source media="(prefers-color-scheme: dark)"
    srcset="https://img.shields.io/python/required-version-toml?tomlFilePath=https%3A%2F%2Fraw.githubusercontent.com%2Fcda-tum%2Fmnt-opdom-explorer%2Fmain%2Fpyproject.toml&amp;label=Python&amp;style=flat-square&amp;logo=python&amp;labelColor=212830"><img
    src="https://img.shields.io/python/required-version-toml?tomlFilePath=https%3A%2F%2Fraw.githubusercontent.com%2Fcda-tum%2Fmnt-opdom-explorer%2Fmain%2Fpyproject.toml&amp;label=Python&amp;style=flat-square&amp;logo=python&amp;labelColor=e9eef4" alt="Supported Python versions"></picture></a>
</p>

Which variations in material parameters can a silicon dangling bond (SiDB) gate tolerate while it still computes the right output?

The Operational Domain Explorer is a desktop application for answering that question. Open a SiQAD gate layout, choose the Boolean function it should implement, and sweep two or three physical parameters. The explorer uses [fiction](https://github.com/cda-tum/fiction) to check where the gate works for every input pattern, visualize individual charge states, and map the gate's critical temperature across the sweep.

<p align="center">
  <a href="https://mnt-opdom-explorer.readthedocs.io/en/latest/">
    <img src="https://img.shields.io/badge/documentation-0071b8?style=for-the-badge&amp;logo=readthedocs&amp;logoColor=white" width="30%" alt="Documentation">
  </a>
</p>

## Start with your task

Use [uv](https://docs.astral.sh/uv/getting-started/installation/) to install the explorer, then launch it from a desktop session. See the [installation guide](https://mnt-opdom-explorer.readthedocs.io/en/latest/installation.html) for supported platforms.

```sh
uv tool install mnt-ode
mnt-ode
```

| Task                           | Start here                                                                                                                                                                                                                |
| ------------------------------ | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| **Simulate your first gate**   | Run a two-dimensional grid search on the [example OR gate](https://mnt-opdom-explorer.readthedocs.io/en/latest/guide.html).                                                                                               |
| **Analyze your own layout**    | [Prepare an SQD file](https://mnt-opdom-explorer.readthedocs.io/en/latest/layouts.html) and choose the matching input encoding.                                                                                           |
| **Explain why a gate fails**   | [Inspect individual charge states](https://mnt-opdom-explorer.readthedocs.io/en/latest/guide.html#inspect-a-point) and compare both kink policies.                                                                        |
| **Compare thermal robustness** | Map [critical temperature](https://mnt-opdom-explorer.readthedocs.io/en/latest/guide.html#explore-critical-temperature) for a Bestagon OR gate.                                                                           |
| **Plan a sweep**               | Compare [search algorithms, simulation engines, and sweep dimensions](https://mnt-opdom-explorer.readthedocs.io/en/latest/analysis.html).                                                                                 |
| **Contribute to the explorer** | Set up [local checks](https://mnt-opdom-explorer.readthedocs.io/en/latest/contributing.html) and follow the [simulation workflow through the code](https://mnt-opdom-explorer.readthedocs.io/en/latest/development.html). |

## Getting Started

1. Download the [example OR gate](https://raw.githubusercontent.com/cda-tum/mnt-opdom-explorer/main/test/resources/or_gate.sqd) and open it with **Browse Files**. Choose **OR**, **Distance Encoding**, **QuickExact**, **Grid Search** and **Tolerate Kinks**.
2. Keep μ₋ at −0.28 eV and Z at **None**. Sweep relative permittivity on X and screening length in nm on Y, both from 1 to 10 in steps of 0.01.
3. Select **Run Operational Domain Simulation**. Purple points pass for all inputs. Click a gray point near (5.50, 5.00) and move the input slider. At that coordinate, `00` and `11` pass while `01` and `10` fail.
4. Select **Run Another Simulation**. Set X and Y steps to 0.1 and select μ₋ on Z. Keep the default range of −0.50 to −0.10 eV in steps of 0.01 eV. Run again and drag the plot to rotate it.

[![Guided OR gate simulation from opening the layout through checking four input patterns and rotating the 3D result](https://raw.githubusercontent.com/cda-tum/mnt-opdom-explorer/main/docs/_static/or-gate-walkthrough.gif)](https://mnt-opdom-explorer.readthedocs.io/en/latest/guide.html)

Follow the same steps at your own pace with the [illustrated 2D guide](https://mnt-opdom-explorer.readthedocs.io/en/latest/guide.html). Then [compare search methods](https://mnt-opdom-explorer.readthedocs.io/en/latest/methods.html) or [explore a 3D temperature map](https://mnt-opdom-explorer.readthedocs.io/en/latest/volume.html).

## Development

From a checkout, run the tests on your current Python version.

```sh
uv run --locked --group test pytest
```

The [contribution guide](https://mnt-opdom-explorer.readthedocs.io/en/latest/contributing.html) covers headless Qt, lint, documentation builds, and test selection. The [development guide](https://mnt-opdom-explorer.readthedocs.io/en/latest/development.html) explains the application architecture and release process. Use [GitHub issues](https://github.com/cda-tum/mnt-opdom-explorer/issues) for bug reports, questions, and feature requests.

## Contributors and Supporters

The Operational Domain Explorer is part of the [Munich Nanotech Toolkit](https://www.cda.cit.tum.de/research/nanotech/mnt/), developed at the [Chair for Design Automation](https://www.cda.cit.tum.de/) at the [Technical University of Munich](https://www.tum.de/).

<p align="center">
  <a href="https://github.com/cda-tum/mnt-opdom-explorer/graphs/contributors">
    <img src="https://contrib.rocks/image?repo=cda-tum/mnt-opdom-explorer" alt="Operational Domain Explorer contributors">
  </a>
</p>

## Cite This

Cite the [explorer paper](https://doi.org/10.1109/NANO63165.2025.11113672) when using the tool or its critical-temperature analysis.

```bibtex
@inproceedings{walter2025operationaldomainexplorer,
  title = {The Operational Domain Explorer: A Comprehensive Framework to Unveil the Thermal Landscape of Silicon Dangling Bond Logic Beyond Conventional Operability},
  author = {Walter, Marcel and Drewniok, Jan and Wille, Robert},
  booktitle = {2025 IEEE 25th International Conference on Nanotechnology (NANO)},
  year = {2025},
  pages = {28--33},
  doi = {10.1109/NANO63165.2025.11113672}
}
```

For the operational-domain search algorithms, cite the [NANOARCH 2023 paper](https://doi.org/10.1145/3611315.3633246). See the [references](https://mnt-opdom-explorer.readthedocs.io/en/latest/references.html) for both publications.

## License

See the [license terms](https://github.com/cda-tum/mnt-opdom-explorer/blob/main/LICENSE.md).

---

<a id="acknowledgements"></a>

## 🙏 Acknowledgements

The Munich Nanotech Toolkit has been supported by the Bavarian State Ministry for Science and Arts through the Distinguished Professorship Program.

<p align="center">
  <a href="https://www.tum.de/en/">
    <picture>
      <source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/cda-tum/mnt-opdom-explorer/main/docs/_static/tum_dark.svg">
      <img src="https://raw.githubusercontent.com/cda-tum/mnt-opdom-explorer/main/docs/_static/tum_light.svg" width="140" alt="Technical University of Munich">
    </picture>
  </a>
  &nbsp;&nbsp;&nbsp;
  <a href="https://www.stmwk.bayern.de/">
    <img src="https://raw.githubusercontent.com/cda-tum/mnt-opdom-explorer/main/docs/_static/logo-bavaria.svg" width="80" alt="Coat of arms of Bavaria">
  </a>
</p>
