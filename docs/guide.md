# Explore an OR gate

## Open a layout

Select **Browse Files** or drag `test/resources/or_gate.sqd` from the repository into the window. The preview on the left shows the SiDB layout. Check that **Target Boolean Function** on the right is **OR**. The explorer selects a function from the filename when it recognizes a gate name and defaults to AND otherwise.

For your own gate, use a Si(100) or Si(111) layout in SiQAD's SQD format. Mark input and output SiDBs with `<type>input</type>` and `<type>output</type>` inside the corresponding `<dbdot>` elements. The [example OR layout](https://github.com/cda-tum/mnt-opdom-explorer/blob/main/test/resources/or_gate.sqd) shows both. More layouts are available in [fiction's SiDB gate libraries](https://github.com/cda-tum/fiction/tree/main/experiments/sidb_gate_libraries).

Under **Gate Function**, choose the input encoding used by the layout. Distance encoding uses a far or near perturber to represent 0 or 1. Presence encoding uses an absent or present perturber.

## Set up the sweep

For the example, use the default **QuickExact** simulation engine and **Grid Search**. Keep the dielectric constant on X, the Thomas–Fermi screening length on Y, and **None** on Z. Set the step size on both axes to 0.5 and select **Run Operational Domain Simulation**.

The default ranges span 1 to 10 on both axes. With a step of 0.5, the simulator evaluates 19 × 19 parameter combinations. Smaller steps give finer detail and take more time. Choose among the following physical parameters.

| Parameter | Meaning                                                                                                   |
| --------- | --------------------------------------------------------------------------------------------------------- |
| εᵣ        | Relative permittivity of the material                                                                     |
| λTF       | Thomas–Fermi screening length, in nanometres                                                              |
| μ₋        | Energy difference between the Fermi level and the neutral-to-negative charge transition, in electronvolts |

The **Physical Simulation** section supplies the values for parameters held fixed during a sweep. Set Z to the third parameter to see a three-dimensional domain.

## Read the results

Click the two-dimensional plot. The highlighted coordinates show the nearest point on the configured sweep grid. The layout now shows charge states at that point. Move the slider to compare the four input patterns of the OR gate.

![OR gate charge distribution at one selected point on the two-dimensional sweep](_static/or-gate-domain.png)

Purple points mark the operational domain. In the example above, the selected point (5.5, 5.0 nm) falls outside it. The red cross at the output binary-dot logic pair shows that input 10 gives the wrong output. A green check would indicate a correct output.

In the layout, teal SiDBs carry a negative charge, gray SiDBs are neutral, and red SiDBs carry a positive charge. A gate belongs to the operational domain only if all its input patterns pass the selected operational condition.

**Tolerate Kinks** accepts a correct output even if a wire contains a kink. **Reject Kinks** also requires the wires to be free of kinks. A lightning symbol marks a failure caused by a kink.

## Explore critical temperature

Select **Critical temperature** under **Operational Domain** and run the simulation again. The color of each operational point now gives its critical temperature in kelvin. Use the color scale beside the plot to compare temperatures across the sweep. Gray points represent non-operational parameter combinations. If the search finds no operational points, the plot has no temperature scale.

## Choose a search method

Select **Run Another Simulation** to return to the settings for the same layout.

| Method          | When to use it                                                                                |
| --------------- | --------------------------------------------------------------------------------------------- |
| Grid Search     | Evaluate every point on the configured grid, including isolated operational regions.          |
| Random Sampling | Explore a large grid with a fixed number of samples. Small operational regions can be missed. |
| Flood Fill      | Expand from random operational seeds to map the connected regions they reach.                 |
| Contour Tracing | Trace the boundaries of regions reached by random seeds in a two-dimensional sweep.           |

For a fuller account of the algorithms, see the [operational domain paper](https://doi.org/10.1145/3611315.3633246).
