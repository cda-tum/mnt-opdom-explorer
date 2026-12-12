# Development

The application uses PyQt6 for the desktop interface, Pydantic for settings, Qt SVG for layout previews, PyQtGraph for operational-domain charts, and fiction for layout parsing and SiDB simulation.

## Find the code

| Path (relative to the repository)                              | Responsibility                                                                       |
| -------------------------------------------------------------- | ------------------------------------------------------------------------------------ |
| `src/mnt/ode/app.py` and `container.py`                        | Start Qt, assemble services and view models, and show the main window.               |
| `src/mnt/ode/models/`                                          | Define layouts, validated settings, results, and visualization options.              |
| `src/mnt/ode/services/`                                        | Load SQD files, validate gate geometry, configure fiction, and prepare sampled data. |
| `src/mnt/ode/viewmodels/`                                      | Own application state, navigation, worker coordination, and signals to the views.    |
| `src/mnt/ode/views/`                                           | Bind Qt widgets to view models and display layouts, settings, and plots.             |
| `src/mnt/ode/simulation_process.py` and `simulation_worker.py` | Run domain and point simulations in a child process and return their results.        |
| `src/mnt/ode/tasks.py`                                         | Run background loading, preview, and plotting tasks for the desktop application.     |

## Follow a simulation request

1. After an SQD file opens, the main window view model connects the layout preview to the selected gate function and input encoding. The renderer encodes the lattice background as a repeating SVG pattern and places each SiDB at its physical position. Qt draws the selected preview at the display’s pixel density. The settings view model keeps sweep axes distinct and applies the relevant ranges and options.
2. When the user runs a sweep, the application gives the results view model the current layout and a settings snapshot. The simulation process starts `python -m mnt.ode.simulation_worker` with that snapshot. The worker validates the geometry and calls the selected fiction search.
3. The worker reports progress and returns only sampled points. Both domain types export named NumPy arrays to an uncompressed NPZ archive. A background task reads the named arrays and indexes complete, uniformly spaced grids. On the GUI thread PyQtGraph displays a grid as an image and irregular samples as individual markers. The view paints the selection separately and maps log-axis clicks back to physical units before snapping.
4. Clicking a 2D plot snaps the coordinates to the grid and starts a point simulation. The worker returns SVGs of the charge configurations for the input patterns, and the preview shows the selected pattern. Leaving the results view cancels the worker and discards late results.

3D plots use shared OpenGL contexts so PyQtGraph can reuse shaders after a result window closes. The native rendering test creates two successive scenes and checks the framebuffer for colored samples and rotation. Linux CI runs it under Xvfb with Mesa. Both Run controls check the shared context before starting a 3D sweep. If PyOpenGL cannot access the context, the application shows a warning and keeps the settings visible. The renderer also checks the context before creating a 3D widget.

Keep widget access on the Qt GUI thread. Put mappings from application settings to fiction in the models and services, and keep native simulation work in the child process so the window can respond during a long sweep.

## Locate the tests

- `test/models/` and `test/services/` cover settings, layout parsing, simulation, and plot data.
- `test/viewmodels/` and `test/views/` cover Qt signal delivery, user actions, and the workflow from a layout to a selected plot point.
- `test/test_simulation_process.py` and `test/test_simulation_worker.py` cover child process behavior and the worker's results.
- `test/test_startup.py` launches the installed application and is used by the release smoke test.

See [Contributing](contributing.md) for the local check commands.

## Publish a release

This checkout builds `mnt-pyfiction` from a fixed Git commit. Before publishing the explorer, update the dependency to a tested fiction release available on PyPI, remove its Git override from `[tool.uv.sources]`, and regenerate `uv.lock`. Pull requests test the built explorer wheel with the checkout's locked dependencies. Manual dry runs and release jobs install the wheel with dependencies resolved from PyPI. The upload requires that installation to succeed on every release platform.

Publish a GitHub Release from a version tag such as `v1.2.3`. The [CD workflow](https://github.com/cda-tum/mnt-opdom-explorer/actions/workflows/cd.yml) builds the wheel from the source distribution and smoke-tests the installed application across the release platform matrix. After the checks pass, the release workflow publishes both artifacts using PyPI Trusted Publishing.

The [trusted publisher](https://docs.pypi.org/trusted-publishers/adding-a-publisher/) for `mnt-ode` must identify repository `cda-tum/mnt-opdom-explorer`, workflow `cd.yml`, and environment `pypi`.
