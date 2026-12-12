# Explore an OR gate

This walkthrough maps a two-input OR gate over relative permittivity and screening length. You'll then inspect the charge state at a point in the plot and compare temperatures across a second OR layout.

## Open the example layout

1. [Launch the explorer](installation.md).
2. Select **Browse Files** or drag `test/resources/or_gate.sqd` from the repository into the window. If you installed a release, [download the same SQD file](https://raw.githubusercontent.com/cda-tum/mnt-opdom-explorer/main/test/resources/or_gate.sqd).
3. Confirm that the layout appears on the left. Under **Gate Function**, choose **OR** and **Distance Encoding**.

## Sweep two physical parameters

Under **Physical Simulation**, keep **QuickExact** and the default μ₋ value of −0.28 eV. Under **Operational Domain**, choose **Grid Search** and **Tolerate Kinks**, then set these ranges.

| Axis | Parameter                                             | Min | Max | Step |
| ---- | ----------------------------------------------------- | --: | --: | ---: |
| X    | Relative permittivity (εᵣ)                            |   1 |  10 |  0.5 |
| Y    | Thomas–Fermi screening length (λ<sub>TF</sub>), in nm |   1 |  10 |  0.5 |
| Z    | None                                                  |     |     |      |

Leave **Critical temperature** unchecked and select **Run Operational Domain Simulation**. Grid Search evaluates 19 × 19 parameter combinations with this configuration. The purple markers identify combinations where every input pattern passes. The gray markers identify evaluated combinations where at least one pattern fails.

## Inspect a point

Click the plot at εᵣ = 5.5 and λ<sub>TF</sub> = 5.0 nm. The explorer snaps the selection to the sweep grid and simulates that point. Move the slider beneath the layout to switch between the four OR input patterns, `00`, `01`, `10`, and `11`.

![OR gate charge distribution beside the sweep. The selected point is at a relative permittivity of 5.5 and a screening length of 5 nanometres.](_static/or-gate-domain.png)

To reproduce the screenshot, keep the same ranges and reduce both steps to 0.01. The 901 × 901 grid contains 811,801 sampled points, of which 211,269 are operational. At the selected point, input `10` has the wrong output. The red cross highlights the failing output binary-dot logic (BDL) pair. A green check indicates a correct output for the displayed pattern. Teal SiDBs carry a negative charge, gray SiDBs are neutral, and red SiDBs carry a positive charge.

Select **Run Another Simulation** to return to the settings for the same layout. To compare the effect of kinks, choose **Reject Kinks** and rerun the sweep with the same ranges. A lightning symbol in the layout identifies a failure caused by a kink. See [analysis settings](analysis.md) for the two operational conditions.

## Explore critical temperature

The bundled OR gate reaches the default 400 K upper limit at every operational point in the sweep above. Use the Bestagon OR gate to see a wider range of critical temperatures.

1. [Download the Bestagon OR layout](https://raw.githubusercontent.com/cda-tum/fiction/v0.8.0/experiments/sidb_gate_libraries/bestagon_gates/or.sqd) from fiction v0.8.0 and open it with **File → Open Layout**.
2. Select **OR**, **QuickExact**, **Distance Encoding**, **Grid Search**, and **Tolerate Kinks**. Keep the fixed μ₋ value of −0.28 eV and Z at **None**.
3. Sweep relative permittivity on X from 4.5 to 8.5 and screening length on Y from 4 to 7 nm. Use a step of 0.01 on both axes.
4. Select **Critical temperature**. Keep **Confidence level** at 0.99 and **Maximum temperature** at 400 K, then select **Run Operational Domain Simulation**.

![Bestagon OR critical-temperature sweep with a kelvin color scale](_static/bestagon-or-critical-temperature.png)

The color scale gives the calculated critical temperature of each operational point in kelvin. In this example, 25,622 of the 120,701 grid points are operational, with calculated temperatures from 0.06 K to 11.46 K. Gray points are evaluated combinations that fail the operational condition. If no evaluated points pass, the plot has no temperature color scale.

Compare two differently colored operational points. Both implement OR under the selected condition, but their calculated tolerance for thermal excitation differs. See [critical temperature and operability](analysis.md#critical-temperature-and-operability) for how to interpret the difference.

## Try a third axis

Reopen the bundled OR gate. Under **Operational Domain**, disable **Critical temperature**, and choose **μ₋** on Z. For a small first run, use the original X and Y ranges and 0.5 steps and set Z to −0.4 through −0.2 eV with a step of 0.1 eV. Run **Grid Search**, then drag the 3D plot to rotate it. If the Explorer cannot initialize OpenGL, it keeps your settings and stops before starting the sweep. Follow the [3D graphics instructions](installation.md#3d-graphics) and restart the Explorer, or set **Z** to **None** to continue in 2D. To inspect charge states at a particular μ₋, set it as a fixed value in **Physical Simulation** and return to a two-dimensional sweep.
