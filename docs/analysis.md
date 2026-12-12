# Plan and interpret a sweep

An **operational domain** is the set of physical parameter combinations where a given gate layout implements its target Boolean function under the chosen operational condition. The explorer estimates this set at discrete grid points. At each evaluated point, a gate only passes if all input patterns pass.

## Choose parameters and resolution

| Parameter      | Meaning                                                                                                   |
| -------------- | --------------------------------------------------------------------------------------------------------- |
| εᵣ             | Relative permittivity of the material, dimensionless                                                      |
| λ<sub>TF</sub> | Thomas–Fermi screening length, in nanometres                                                              |
| μ₋             | Energy difference between the Fermi level and the neutral-to-negative charge transition, in electronvolts |

Choose distinct parameters on X and Y and pick the third parameter on Z for a three-dimensional analysis. For a two-dimensional slice, set Z to **None** and set the unused parameter in **Physical Simulation**. Logarithmic display is available for two-dimensional axes with positive endpoints.

Each active dimension uses a minimum, maximum, and step size. Grid cost grows with the product of the axis sample counts, so adding a Z axis or reducing a step can add many simulations. Use a coarse grid to find a region of interest, then narrow the bounds or reduce the step. A coarse grid can miss an operational region smaller than the grid spacing.

## Choose a search method

| Method                | Use it to                                                                 | Coverage                                                                         |
| --------------------- | ------------------------------------------------------------------------- | -------------------------------------------------------------------------------- |
| **Grid Search**       | Establish a baseline or resolve an isolated region at a known step size   | Every grid point in the selected ranges                                          |
| **Random Sampling**   | Survey a large grid with a fixed sampling budget                          | Up to the specified **Random Samples**                                           |
| **Adaptive Sampling** | Look for operational regions within a fixed budget                        | Starts across the grid, then samples more densely around operational points      |
| **Flood Fill**        | Map connected regions efficiently when operational seeds are easy to find | Expands from operational points found by the initial **Random Samples**          |
| **Contour Tracing**   | Trace a region's outline in 2D or its boundary surface in 3D              | Traces boundaries from operational seeds found by the initial **Random Samples** |

**Random Samples** sets the total budget for Random and Adaptive Sampling, or the initial sample count for Flood Fill and Contour Tracing. To repeat sample selection, enter the same **Sampling seed** (including zero) and use the same settings and fiction build. Leave it blank for a fresh draw each run. Grid Search ignores both controls.

With linear axes and default marker sizes, a complete, dense, uniform 2D sweep shows each measurement in a cell centered on its grid coordinate. Sparse searches, logarithmic axes, and custom marker sizes use individual markers. Each marker locates an evaluated point and can overlap nearby unsampled coordinates. Seed-based searches can miss disconnected regions if no initial sample reaches them. Use a grid search to check gaps or to validate the results of a faster search. See the [algorithm paper](https://doi.org/10.1145/3611315.3633246) for the reconstruction strategies.

## Choose a simulation engine

| Engine         | Role                                                                        |
| -------------- | --------------------------------------------------------------------------- |
| **QuickExact** | The default exact ground-state simulator                                    |
| **QuickSim**   | A heuristic ground-state simulator for rapid exploration                    |
| **ExGS**       | An exhaustive ground-state simulator for small layouts and reference checks |

Keep the engine fixed when comparing settings or search algorithms. See [fiction's simulation engines](https://fiction.readthedocs.io/en/latest/technology/sidb/simulation/engines/engines.html) for the underlying methods.

## Compare kink policies

**Tolerate Kinks** accepts an input pattern when the output matches the truth table, even if a BDL wire carries a kink. A kink occurs when the bit represented along a BDL wire changes between adjacent pairs. **Reject Kinks** also requires the wires to carry their expected signals without kinks. When comparing the policies, use the same search settings and examine points that change classification.

## Critical temperature and operability

The ordinary sweep classifies each evaluated point by ground-state operability. With **Critical temperature** selected, each operational point also gets a temperature estimate in kelvin. The analysis considers the thermal occupation of simulated charge states and uses the least thermally robust input pattern at each point. The result depends on the layout, selected settings, simulation model, and the required probability of a correct output.

**Confidence level** sets that probability (default 0.99). **Maximum temperature** stops the search at a specified temperature in kelvin (default 400 K). A result at the ceiling means the gate may tolerate higher temperatures. Raise the limit to check.

A high critical temperature identifies a point whose simulated logic tolerates more thermal excitation. Compare it with neighboring points computed under the same settings. The color scale appears when the sweep contains at least one operational point. See the [critical-temperature paper](https://doi.org/10.1109/NANO63165.2025.11113672) for the model and limitations.
