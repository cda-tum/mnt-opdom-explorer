# Explore a 3D domain

The [2D walkthrough](guide.md) holds the energy μ₋ fixed at −0.28 eV. What happens when that energy changes? Sweep it along Z, rotate the resulting point cloud, then check a slice at a specific energy.

3D sweeps require OpenGL 2.1 or later. If the Explorer cannot initialize OpenGL, it keeps your settings and stops before starting the sweep. Follow the [3D graphics instructions](installation.md#3d-graphics) and restart the Explorer, or set **Z** to **None** to continue in 2D.

## Turn on the third axis

1. Open [or_gate.sqd](https://raw.githubusercontent.com/cda-tum/mnt-opdom-explorer/main/test/resources/or_gate.sqd) with **File → Open Layout**. Choose **QuickExact**, **OR**, **Distance Encoding**, **Grid Search** and **Tolerate Kinks**. Clear **Critical temperature**.
2. Under **Parameter Sweep Settings**, keep εᵣ on X and λ<sub>TF</sub> on Y. Set both steps to **0.1** before adding Z.
3. Change **Z-Axis** from **None** to `μ_ [eV]`. Keep the default energy range and step. All three fixed values under **Physical Simulation** are now disabled.

| Axis | Parameter            |   Min |   Max | Step | Samples |
| ---- | -------------------- | ----: | ----: | ---: | ------: |
| X    | εᵣ                   |     1 |    10 |  0.1 |      91 |
| Y    | λ<sub>TF</sub> in nm |     1 |    10 |  0.1 |      91 |
| Z    | μ₋ in eV             | −0.50 | −0.10 | 0.01 |      41 |

![OR settings with all three parameters swept. The Z axis runs from −0.50 to −0.10 eV in steps of 0.01 eV.](_static/or-gate-3d-settings.png)

Check the steps before selecting **Run Operational Domain Simulation**. These settings give 91 × 91 × 41 = **339,521 points**. Retaining the fine 0.01 steps from the 2D walkthrough would give 33,283,841 points, with much higher memory and simulation costs.

## Read and rotate the result

Drag inside the plot to rotate it. Look along Z to see how the working regions overlap, then turn the plot sideways to see how the band shifts between energy levels.

![The 3D OR domain forms a curved band of operational points across the 41 energy levels.](_static/or-gate-3d.png)

This view shows only the **54,589 operational points**. The color gradient follows the Y and Z coordinates. Every visible marker passes the chosen test. Points behind the front layer can be hard to see, so check more than one angle.

For less work up front, select **Run Another Simulation** and try [Random Sampling or Flood Fill](methods.md) on the same grid. With these methods, a gap may contain untested points. Adding Z disables logarithmic axes. Choose **Contour Tracing** to follow the boundary surface in 3D.

## Inspect a 2D slice

Point inspection is available in two dimensions. To investigate one layer of the 3D result, run it as a separate sweep.

1. Select **Run Another Simulation**. Keep **Grid Search** selected and change Z back to **None**.
2. Under **Physical Simulation**, set μ₋ to **−0.28 eV**. This is 22 steps above the lower Z bound of −0.50 eV.
3. Keep X and Y at 1 to 10 with steps of 0.1 to match the layer exactly. Run the simulation and [inspect the point](guide.md#inspect-a-point) at **(5.50, 5.00)**.
4. For a finer view of the same layer, return to settings, reduce both steps to 0.01 and run again.

![The finer 2D slice at −0.28 eV with input 10 selected and a failed output at (5.50, 5.00).](_static/or-gate-domain.png)

Repeat with another energy from the Z grid, leaving the other settings unchanged. Compare the same input and coordinates in both plots.

## Map critical temperature in 3D

Switch to the [Bestagon OR gate](https://raw.githubusercontent.com/cda-tum/fiction/v0.9.0/experiments/sidb_gate_libraries/bestagon_gates/or.sqd) to see how thermal tolerance varies across the volume.

1. Select **QuickExact**, **OR**, **Distance Encoding** and **Tolerate Kinks**. Choose **Flood Fill** and set **Random Samples** to 1,000.
2. Set X to εᵣ and Y to λ<sub>TF</sub> in nm. Sweep both from 1 to 10 in steps of **0.15**. Select μ₋ for Z and sweep −0.50 to −0.10 eV in steps of **0.01 eV**.
3. Enable **Critical temperature**. Check the settings below and run the simulation.

![Bestagon settings with Critical temperature enabled and 1,000 initial samples for Flood Fill on a 61 × 61 × 41 grid.](_static/bestagon-or-3d-settings.png)

A complete **Grid Search** over this range found 2,621 working points among 152,561 samples. The other 149,940 points can hide the working region in the 3D temperature view. Flood Fill focuses on connected working regions reached from its initial samples. Your result can vary if the seeds miss an island.

![Bestagon OR temperature sweep in 3D with evaluated failures in gray and a scale in kelvin for operational points.](_static/bestagon-or-3d.png)

This time the colors give **critical temperature in kelvin**. The temperature view also draws failed samples in gray. Rotate the plot, then [repeat the 2D temperature sweep](guide.md#explore-critical-temperature) with **Grid Search** at a fixed energy to see the variation within a layer.
