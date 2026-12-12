# Explore an OR gate

An OR gate should output `1` whenever at least one input is `1`. Where does the gate actually do that? Run a two-dimensional sweep, inspect the input that causes a failure, then apply a stricter test to the same layout.

## Open the example layout

1. [Install and launch the explorer](installation.md).
2. Save [or_gate.sqd](https://raw.githubusercontent.com/cda-tum/mnt-opdom-explorer/main/test/resources/or_gate.sqd) to your computer. In a checkout, use `test/resources/or_gate.sqd`.
3. Select **Browse Files** and open the file, or drag it onto the welcome screen.

![Welcome screen with the drop area and Browse Files button.](_static/welcome.png)

When the layout appears, move the slider underneath it. From left to right the labels above the two input pairs read `00`, `01`, `10`, and `11`. Watch the input dots move as the bits change. At this stage the preview shows the geometry for each input. You'll see the charge states after selecting a point in the plot.

## Sweep two physical parameters

1. Under **Physical Simulation**, choose **QuickExact** and set μ₋ to −0.28 eV.
2. Under **Gate Function**, choose **OR** and **Distance Encoding**.
3. Under **Operational Domain Calculation**, choose **Grid Search** and **Tolerate Kinks**. Leave **Critical temperature** and **Log Scale** off.
4. Scroll down to **Parameter Sweep Settings**. Change both step sizes from 0.1 to 0.01.

| Axis | Parameter                                             | Min | Max | Step |
| ---- | ----------------------------------------------------- | --: | --: | ---: |
| X    | Relative permittivity (εᵣ)                            |   1 |  10 | 0.01 |
| Y    | Thomas–Fermi screening length (λ<sub>TF</sub>), in nm |   1 |  10 | 0.01 |
| Z    | None                                                  |     |     |      |

![OR gate layout beside the QuickExact settings for a two-dimensional grid search. Only the fixed energy is editable under Physical Simulation.](_static/or-gate-settings.png)

The explorer takes εᵣ and λ<sub>TF</sub> from the sweep, so their fixed values are disabled. Hover over the question marks for help with a setting. Drag the divider between the panes to give a plot or layout more space.

Select **Run Operational Domain Simulation** or **Run → Run Operational Domain**. The status bar shows when the explorer is calculating the domain and preparing the plot. This grid has 901 × 901 = 811,801 points. For a faster first run over the same ranges, leave both steps at 0.1 for 8,281 points.

![Complete OR gate sweep with a purple operational region surrounded by gray failed points.](_static/or-gate-grid.png)

A purple point passes for **all four inputs**. A gray point fails for at least one. In the 0.01 sweep shown here, 211,269 points pass. The step size determines which coordinates the explorer tested. Even a solid-looking patch tells you only about its sampled coordinates.

## Inspect a point

Click near εᵣ = 5.50 and λ<sub>TF</sub> = 5.00 nm. The yellow marker snaps to the nearest grid coordinate. Read its label to check your selection, then wait for the status bar to confirm the charge views are ready. If the fine grid makes a point hard to select, widen the plot or rerun with 0.1 steps.

![Input 00 passes at (5.50, 5.00). The green check marks the output pair in the layout.](_static/or-gate-passing.png)

The slider starts at `00`. The green check beside the output pair means this input passes. Move the slider to the third position, `10`. The point stays fixed, but the output now has a red cross.

![Input 10 fails at the same point. A red cross marks the output pair while the yellow marker stays at (5.50, 5.00).](_static/or-gate-domain.png)

Teal dots carry negative charge, gray dots are neutral and red dots carry positive charge. The box and symbol beside the output report the result for the displayed pattern. Check each slider position against the OR truth table.

| Input | Expected output | Result at (5.50, 5.00) |
| ----- | --------------- | ---------------------- |
| `00`  | 0               | Pass                   |
| `01`  | 1               | Fail                   |
| `10`  | 1               | Fail                   |
| `11`  | 1               | Pass                   |

That explains why the point is gray even though the first input passed. Click near **(6.00, 5.00)** and check all four positions again. This time they all pass. Remember the result for `11` for the next comparison.

## Check for kinks

A kink is a change in the bit carried by neighboring pairs on a binary-dot logic (BDL) wire. The output can still be correct when a wire contains a kink.

1. Select **Run Another Simulation** to return to the same layout and settings. This replaces the plot, so record any coordinates you want to compare first.
2. Change only **Operational Condition** to **Reject Kinks**.

![The same OR layout and grid settings with Reject Kinks selected.](_static/or-gate-reject.png)

Run the simulation again. On the 0.01 grid, the purple area has shrunk to 176,026 points. Click **(6.00, 5.00)** and move the slider to `11`.

![With Reject Kinks, the lightning symbol beside the output marks a kink failure for input 11 at (6.00, 5.00).](_static/or-gate-kink.png)

The lightning symbol flags a kink. This point now fails under the stricter [operational condition](analysis.md#compare-kink-policies). Return to **Tolerate Kinks** for the remaining examples.

## Explore critical temperature

Two points can both pass the OR truth table yet tolerate different amounts of thermal excitation. Use a second design, the Bestagon OR gate, to see that difference.

1. Download [or.sqd from the Bestagon library](https://raw.githubusercontent.com/cda-tum/fiction/v0.9.0/experiments/sidb_gate_libraries/bestagon_gates/or.sqd) and open it with **File → Open Layout**. Check the filename in the window title.
2. Choose **QuickExact**, **OR**, **Distance Encoding**, **Grid Search** and **Tolerate Kinks**. Keep μ₋ fixed at −0.28 eV.
3. Set X to εᵣ and Y to λ<sub>TF</sub> in nm. Sweep both from 1 to 10 with a step of 0.05. Leave Z at **None** and both axes linear.
4. Enable **Critical temperature** under **Figure of merit**. Keep **Confidence level** at 0.99 and **Maximum temperature** at 400 K.

![The Bestagon layout with two active axes and Critical temperature checked under Figure of merit.](_static/bestagon-or-2d-settings.png)

Select **Run Operational Domain Simulation**. Look for the colored band near the center and the small separate cluster below it.

![Bestagon OR gate beside a critical-temperature map spanning 1 to 10 on both axes with a color scale in kelvin.](_static/bestagon-or-critical-temperature.png)

Of the 32,761 points in this 181 × 181 sweep, 1,001 pass. Their calculated critical temperatures range from 0.32 K to 11.36 K. Read the scale on the right. Yellow indicates a higher critical temperature than purple. Gray points failed the operational test. If none pass, the scale is absent.

Look at the top edge of the colored band. At (7.60, 6.10) the gate has a critical temperature of 0.32 K. Just to its right, at (7.70, 6.10), the value rises to 10.71 K. Both points implement OR, even though their [calculated thermal tolerances](analysis.md#critical-temperature-and-operability) differ. Use this scale to compare temperatures. Clicking a point runs a separate ground-state calculation, which can take longer on this larger layout.

## Try a third axis

Follow the [3D walkthrough](volume.md) to vary μ₋, rotate the domain and investigate a two-dimensional slice. To explore the same ranges with fewer evaluations, [compare search methods](methods.md).

## Start over or stop a run

Use **Run Another Simulation** after a sweep finishes to keep the current layout. The back arrow at the upper left returns to the welcome screen and discards the current run. Opening another file also replaces the current layout and results. To close the application, use **File → Exit** or press **Esc** in the main window.
