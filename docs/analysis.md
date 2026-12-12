# Plan and interpret a sweep

An **operational domain** is the set of physical parameter combinations where a given gate layout implements its target Boolean function under the chosen operational condition. The explorer estimates this set at discrete grid points. At each evaluated point, a gate only passes if all input patterns pass.

## Choose parameters and resolution

| Parameter      | Meaning                                                                                                   |
| -------------- | --------------------------------------------------------------------------------------------------------- |
| εᵣ             | Relative permittivity of the material, dimensionless                                                      |
| λ<sub>TF</sub> | Thomas–Fermi screening length, in nanometres                                                              |
| μ₋             | Energy difference between the Fermi level and the neutral-to-negative charge transition, in electronvolts |

Choose distinct parameters on X and Y and pick the third parameter on Z for a three-dimensional analysis. For a two-dimensional slice, set Z to **None** and set the unused parameter in **Physical Simulation**. Logarithmic display is available for two-dimensional axes with positive endpoints.

To move a parameter to another axis, first free it by choosing an unused parameter on its current axis. For example, to swap X and Y in a 2D sweep, temporarily set X to μ₋, set Y to εᵣ, then set X to λ<sub>TF</sub>. Changing the parameter resets that axis to its default range and step. Check both axes again before running.

Each active dimension starts at **Min** and advances by **Step**. A step that would exceed **Max** stops the sweep short of that endpoint. Choose a step that divides the span evenly to include both endpoints. For example, a span from 1 to 10 in steps of 0.05 has 180 intervals and 181 samples.

For Grid Search, multiply the sample counts across axes. Halving both X and Y steps approximately quadruples the work. Adding 41 Z levels multiplies that cost by 41. To check for narrow regions, reduce the step where a coarse grid might miss them. See the [3D example](volume.md) for a comparison of sample counts.

## Choose a search method

| Method                | Use it to                                                                 | Coverage                                                                         |
| --------------------- | ------------------------------------------------------------------------- | -------------------------------------------------------------------------------- |
| **Grid Search**       | Establish a baseline or resolve an isolated region at a known step size   | Every grid point in the selected ranges                                          |
| **Random Sampling**   | Survey a large grid with a fixed sampling budget                          | Up to the specified **Random Samples**                                           |
| **Adaptive Sampling** | Look for operational regions within a fixed budget                        | Starts across the grid, then samples more densely around operational points      |
| **Flood Fill**        | Map connected regions efficiently when operational seeds are easy to find | Expands from operational points found by the initial **Random Samples**          |
| **Contour Tracing**   | Trace a region's outline in 2D or its boundary surface in 3D              | Traces boundaries from operational seeds found by the initial **Random Samples** |

**Random Samples** sets the total budget for Random and Adaptive Sampling, or the initial sample count for Flood Fill and Contour Tracing. To repeat sample selection, enter the same **Sampling seed** (including zero) and use the same settings and fiction build. Leave it blank for a fresh draw each run. Grid Search ignores both controls.

The [search examples](methods.md) use the same OR layout and ranges. On a dense, complete 2D grid with linear axes, each measurement occupies a cell centered on its grid coordinate. Sparse searches and logarithmic axes use individual markers. Each marker locates an evaluated point and can overlap nearby unsampled coordinates. Seed-based searches can miss disconnected regions if no initial sample reaches them. Use a grid search to check gaps or to validate the results of a faster search. See the [algorithm paper](https://doi.org/10.1145/3611315.3633246) for the reconstruction strategies.

## Choose a simulation engine

| Engine         | Role                                                                        |
| -------------- | --------------------------------------------------------------------------- |
| **QuickExact** | The default exact ground-state simulator                                    |
| **QuickSim**   | A heuristic ground-state simulator for exploratory runs                     |
| **ExGS**       | An exhaustive ground-state simulator for small layouts and reference checks |

To compare engines, pick a small layout such as [or_gate.sqd](https://raw.githubusercontent.com/cda-tum/mnt-opdom-explorer/main/test/resources/or_gate.sqd). Use the [2D walkthrough settings](guide.md#sweep-two-physical-parameters) with both axes from 1 to 10 in steps of 0.1. Run **QuickExact**, record the result at (6.00, 5.00), then select **Run Another Simulation**. Change only **Simulation Engine** to **QuickSim**.

![QuickSim selected for the same OR gate, fixed energy and 91 × 91 grid.](_static/or-gate-quicksim-settings.png)

Run the sweep and select the same point. Move the slider to `11` and compare the output pair with your first run.

![QuickSim shows a green check for input 11 at (6.00, 5.00) in this run.](_static/or-gate-quicksim-point.png)

If the heuristic gives a different result, check the same coordinate with an exact engine. A heuristic can still take longer than QuickExact on a small layout. Reserve **ExGS** for small reference cases because its cost grows quickly with the number of dots.

Keep the engine fixed when comparing settings or search algorithms. See [fiction's simulation engines](https://fiction.readthedocs.io/en/latest/technology/sidb/simulation/engines/engines.html) for the underlying methods.

## Compare kink policies

**Tolerate Kinks** accepts an input pattern when the output matches the truth table, even if a BDL wire carries a kink. A kink occurs when the bit represented along a BDL wire changes between adjacent pairs. **Reject Kinks** also requires the wires to carry their expected signals without kinks. The [kink walkthrough](guide.md#check-for-kinks) shows a coordinate where the policy changes the result for input `11`.

## Critical temperature and operability

The ordinary sweep classifies each evaluated point by ground-state operability. With **Critical temperature** selected, each operational point also gets a temperature estimate in kelvin. The analysis considers the thermal occupation of simulated charge states and uses the least thermally robust input pattern at each point. The result depends on the layout, selected settings, simulation model, and the required probability of a correct output.

**Confidence level** sets that probability (default 0.99). **Maximum temperature** stops the search at a specified temperature in kelvin (default 400 K). A result at the ceiling means the gate may tolerate higher temperatures. Raise the limit to check.

A high critical temperature identifies a point whose simulated logic tolerates more thermal excitation. Compare it with neighboring points computed under the same settings. The color scale appears when the sweep contains at least one operational point. Its range depends on the plotted data. Compare kelvin values across the [2D](guide.md#explore-critical-temperature) and [3D](volume.md#map-critical-temperature-in-3d) maps, as the same color can represent different temperatures. See the [critical-temperature paper](https://doi.org/10.1109/NANO63165.2025.11113672) for the model and limitations.
