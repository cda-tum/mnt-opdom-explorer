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

The [bundled OR layout](https://github.com/cda-tum/mnt-opdom-explorer/blob/main/test/resources/or_gate.sqd) contains full examples of both types. The explorer uses the lattice orientation in the SQD file. Files without a lattice designation default to Si(100).

## Match the input encoding

| Encoding              | Logic 0                           | Logic 1                        |
| --------------------- | --------------------------------- | ------------------------------ |
| **Distance Encoding** | A perturber farther from the gate | A perturber closer to the gate |
| **Presence Encoding** | No perturber                      | A perturber present            |

Open the layout and confirm the selected **Target Boolean Function**. The explorer uses the filename to suggest a known gate function and defaults to AND when it finds no match.

If validation reports an unexpected number of pairs or wires, check the dot labels, BDL geometry, and input wire spacing. Layout parsing and BDL detection come from fiction. Its [BDL input iterator documentation](https://fiction.readthedocs.io/en/latest/technology/sidb/simulation/logic/bdl_input_iterator.html) describes how input patterns are generated.
