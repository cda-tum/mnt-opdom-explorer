# Compare search methods

A full grid is a useful reference. If you're surveying a large parameter space, you might only need examples of working points, the extent of a connected region or its boundary. Run the same OR gate with each search to see what information you keep.

## Establish a reference

Use the [OR gate grid search](guide.md#sweep-two-physical-parameters) as the reference. Reopen [or_gate.sqd](https://raw.githubusercontent.com/cda-tum/mnt-opdom-explorer/main/test/resources/or_gate.sqd) if you switched layouts. Check these settings before continuing.

- Choose **OR**, **Distance Encoding**, **QuickExact** and **Tolerate Kinks**.
- Set μ₋ to −0.28 eV and Z to **None**. Leave **Critical temperature** and **Log Scale** off.
- Sweep εᵣ on X from 1 to 10 and λ<sub>TF</sub> on Y from 1 to 10 nm. Use a step of 0.01 on each axis.

![Grid Search tests every point and reveals a narrow lower tip and a broader region toward the top right.](_static/or-gate-grid.png)

Look for the thin purple tip near the bottom of the plot. How much of it can you recover with each method? Select **Run Another Simulation** between runs. Choose the **Algorithm** first because changing it resets **Random Samples** to the method's default.

## Survey the grid with Random Sampling

1. Choose **Random Sampling**. Increase **Random Samples** from 1,000 to 10,000.
2. Select **Run Operational Domain Simulation**. Compare the purple and gray dots with the reference above.
3. Run the same settings a second time. Look at where the dots fall near the tip.

![Random Sampling places individual purple and gray markers across the full rectangle, leaving unsampled space between them.](_static/or-gate-random.png)

The budget applies to the whole search. A coordinate can be sampled more than once. The exact sample locations can change between runs. Gray means a tested point failed. Empty space between markers gives no verdict. Large markers may also overlap neighboring grid positions.

You can click inside a gap. The explorer runs a separate [point simulation](guide.md#inspect-a-point) at the nearest grid coordinate. This lets you inspect the inputs while keeping the original map unchanged.

## Focus the sampling budget with Adaptive Sampling

Choose **Adaptive Sampling** and set **Random Samples** to 10,000. Compare the spacing of the points near the boundary with the random sample above. The search uses initial results to decide where to spend the remaining budget.

To repeat a search, enter a **Sampling seed** such as 133 and run twice with the same settings and fiction build. Clear the seed to let the next run choose a new one.

## Follow connected regions with Flood Fill

1. Choose **Flood Fill**. Set **Random Samples** to 100 and run.
2. Look for filled areas where Random Sampling left gaps. Check how far the lower tip extends.
3. Repeat with 1,000 seeds if a region is missing.

![Flood Fill covers connected operational points and tests nearby points along the boundary, leaving much of the exterior blank.](_static/or-gate-flood.png)

Here the 100 samples are starting points, also called seeds. When a seed passes, Flood Fill checks its neighbors and continues from passing points. The total number of evaluations can far exceed 100. A disconnected region may be absent if no seed reached it.

## Trace the outline with Contour Tracing

1. Keep Z at **None**. Choose **Contour Tracing**, set **Random Samples** to 100 and run.
2. Follow the two sides of the purple band. Compare the interior with Flood Fill.
3. Check any unexpected gap by switching to **Grid Search** and rerunning the same ranges.

![Contour Tracing follows the edge of the operational region and leaves most of the interior untested.](_static/or-gate-contour.png)

Contour Tracing also starts from random seeds. It follows the boundary, so an empty interior can be part of a working region. Use the complete grid to verify which points pass. For the algorithms behind these searches, see [operational-domain computation](references.md#operational-domain-computation).

## Compare coverage

These are the distinct points returned for the screenshots above. Your counts for the three randomized methods can vary.

| Search          | Random samples | Evaluated points | Operational points |
| --------------- | -------------: | ---------------: | -----------------: |
| Grid Search     |              — |          811,801 |            211,269 |
| Random Sampling |         10,000 |            9,934 |              2,487 |
| Flood Fill      |            100 |          214,369 |            211,269 |
| Contour Tracing |            100 |            5,627 |              2,532 |

In this run Flood Fill found every operational point while evaluating about a quarter of the grid. Contour Tracing tested fewer points but left most of the working area unexamined. To estimate the fraction of the full grid that works, use the complete grid as your reference. The other methods deliberately visit different subsets.

## Change the scale of a plot

1. Choose **Grid Search** again. Keep both ranges at 1 to 10, set both steps to 0.05 and run once on linear axes.
2. Select **Run Another Simulation** and enable **Log Scale** beside X and Y. Run again.
3. Compare the spacing near 1 with the spacing near 10. On a log axis, moving from 1 to 2 takes the same distance as moving from 4 to 8.

![The OR grid with both axes displayed logarithmically. The markers are farther apart near 1 and closer together near 10.](_static/or-gate-log.png)

The two runs sample the same 181 × 181 grid with constant increments of 0.05. Only the display changes. Each axis can use **Log Scale** independently when its endpoints are positive and Z is **None**. To vary all three parameters together, continue with the [3D walkthrough](volume.md).
