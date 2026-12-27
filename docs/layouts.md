# Prepare a SiQAD layout

The explorer accepts Si(100) and Si(111) silicon dangling bond layouts in [SiQAD's SQD format](https://github.com/siqad/siqad). Start with a gate from [fiction's SiDB gate libraries](https://github.com/cda-tum/fiction/tree/main/experiments/sidb_gate_libraries), or export one from SiQAD.

## Mark the input and output dots

A binary-dot logic (BDL) pair uses two dots to represent one bit. The explorer's built-in functions are the two-input, single-output AND, OR, NAND, NOR, XOR, and XNOR. Lay out two input BDL pairs on independent input wires and one output BDL pair.

Inside each relevant `<dbdot>` element, mark the role of the SiDB with `<type>input</type>` or `<type>output</type>`.

```xml
<dbdot>
    <latcoord n="15" m="3" l="0"/>
    <type>input</type>
</dbdot>
```

The [bundled OR layout](https://github.com/cda-tum/mnt-opdom-explorer/blob/main/test/resources/or_gate.sqd) contains full examples of both types. The explorer uses the lattice vectors and two basis sites recorded in the SQD file. If the file supplies only a lattice name, use `Si(100) 2x1` or `Si(111) 1x1`. Without a name or geometry, the reader defaults to Si(100). Incomplete geometry and unknown names without geometry cause a parsing error.

## Match the input encoding

| Encoding              | Logic 0                           | Logic 1                        |
| --------------------- | --------------------------------- | ------------------------------ |
| **Distance Encoding** | A perturber farther from the gate | A perturber closer to the gate |
| **Presence Encoding** | No perturber                      | A perturber present            |

To see the difference, try both encodings before running a simulation.

1. Open [or_gate.sqd](https://raw.githubusercontent.com/cda-tum/mnt-opdom-explorer/main/test/resources/or_gate.sqd) with **File → Open Layout**. Set the slider under **Layout** all the way to the left for `00`.
2. Select **Distance Encoding**. Look for the two outermost dots under the `0` labels.
3. Switch to **Presence Encoding**. Those two dots disappear. Move the slider to `11` to see both perturbers again.

![With Presence Encoding and input 00, both input perturbers are absent. The settings also show QuickSim and Random Sampling.](_static/or-gate-presence.png)

The preview responds to the encoding and slider even before you run the selected [engine and search](analysis.md). Switch back to **Distance Encoding** for the [OR walkthrough](guide.md). For your own layout, use the encoding the designer intended.

## Test your own layout

1. Open your SQD file. Under **Gate Function**, verify **Target Boolean Function**. The explorer looks for the first recognized gate name among underscore-separated parts of the filename, ignoring case. For example, `test_nor_gate.sqd` selects **NOR**. If it finds no match, it selects **AND**. You can override this choice.
2. Select the input encoding. Check that the input slider shows all four combinations and that the perturbers move or disappear as expected.
3. For a first check, choose **QuickExact**, **Grid Search** and **Tolerate Kinks**. Hold μ₋ at −0.28 eV and set Z to **None**. Sweep εᵣ on X from 1 to 10 and λ<sub>TF</sub> on Y from 1 to 10 nm, each in steps of 0.1. Clear **Log Scale** and **Critical temperature**. Check these values when changing files because settings can carry over.
4. Select **Run Operational Domain Simulation**. [Inspect one point](guide.md#inspect-a-point) and compare the four inputs with your intended truth table. If the grid is all gray, recheck the target and encoding before trying finer steps.

## Resolve layout errors

If the welcome screen reports a parsing error, check that you saved the raw SQD file. A saved web page can have the same filename but contain HTML. After correcting the file, use **Browse Files** to load it again. If a sweep returns to settings, read the status message along the bottom.

If validation reports an unexpected number of pairs or wires, check the dot labels, BDL geometry, and input wire spacing. Layout parsing and BDL detection come from fiction. Its [BDL input iterator documentation](https://fiction.readthedocs.io/en/latest/technology/sidb/simulation/logic/bdl_input_iterator.html) describes how input patterns are generated.
