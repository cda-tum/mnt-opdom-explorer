"""Generate vector previews of the SiDB lattice, input bits and output states."""

from __future__ import annotations

import logging
import re
from math import hypot
from typing import TYPE_CHECKING
from xml.etree.ElementTree import Element, SubElement, tostring

from mnt.pyfiction.sidb import charge_distribution, lattice_site, sidb_dot_tag
from mnt.pyfiction.sidb.model import sidb_charge_state
from mnt.pyfiction.sidb.simulation.logic import bdl_input_iterator, detect_bdl_pairs, operational_status

from ..models import LayoutVisualizationOptions, SettingsToSymbols
from .gate_specification import input_wire_threshold

if TYPE_CHECKING:
    from collections.abc import Sequence

    from mnt.pyfiction.sidb import lattice, sidb_layout
    from mnt.pyfiction.sidb.simulation.logic import bdl_pair

    from ..models import InputSignalEncoding, LayoutModel

logger = logging.getLogger(__name__)


class LayoutVisualizationError(Exception):
    """The layout or pattern selection could not be prepared for rendering."""


def _detect_pairs(lyt: sidb_layout, cell_type: sidb_dot_tag) -> list[bdl_pair]:
    """A missing annotation must still leave the physical layout visible."""
    try:
        return [
            p
            for p in detect_bdl_pairs(lyt, cell_type)
            if not lyt.is_empty_site(p.upper) and not lyt.is_empty_site(p.lower)
        ]
    except Exception:
        logger.exception("Could not detect %s BDL pairs for the layout preview.", cell_type)
        return []


_RGB_HEX = re.compile(r"#[0-9a-fA-F]{3}(?:[0-9a-fA-F]{3})?")


def _element(parent: Element, tag: str, **attributes: float | str) -> Element:
    """Serialize SVG measurements and convert Matplotlib color specifications to SVG paints."""
    svg = {
        name.replace("_", "-"): format(value, ".10g") if isinstance(value, float) else str(value)
        for name, value in attributes.items()
    }
    for paint in ("fill", "stroke"):
        color = svg.get(paint)
        if color is None or color in {"red", "green", "none", "url(#lattice)"} or _RGB_HEX.fullmatch(color):
            continue
        if color.lower() == "none":
            svg[paint] = "none"
            continue
        # The default palette uses SVG paints directly. Load Matplotlib only for custom colors.
        from matplotlib.colors import to_hex  # noqa: PLC0415

        rgba = to_hex(color, keep_alpha=True)
        svg[paint] = rgba[:7]
        if rgba[7:] != "ff":
            svg.setdefault(f"{paint}-opacity", format(int(rgba[7:], 16) / 255, ".10g"))
    return SubElement(parent, tag, svg)


# Vector glyphs keep labels independent of the platform's installed fonts.
_GLYPHS = {
    "0": "M0 -10 C-8 -10 -8 10 0 10 C8 10 8 -10 0 -10Z",
    "1": "M-5 -5 L1 -10 V10 M-5 10 H6",
    "✓": "M-9 0 L-3 6 L10 -8",
    "X": "M-7 -7 L7 7 M7 -7 L-7 7",
    "⚡": "M2 -11 L-7 2 H0 L-2 11 L9 -3 H2Z",
}


def _glyph(root: Element, symbol: str, x: float, y: float, color: str, label: str) -> None:
    _element(
        root,
        "path",
        d=_GLYPHS[symbol],
        transform=f"translate({x:.10g} {y:.10g})",
        fill=color if symbol == "⚡" else "none",
        stroke=color,
        stroke_width=3.5,
        stroke_linecap="round",
        stroke_linejoin="round",
        aria_label=label,
    )


def _draw_grid(
    root: Element,
    surface: lattice,
    scale: float,
    origin: tuple[float, float],
    size: tuple[float, float],
    opts: LayoutVisualizationOptions,
) -> None:
    """Map a repeating unit tile to the native lattice vectors, including oblique SQD lattices."""
    ax, ay = (v * scale / 10 for v in surface.a1)
    bx, by = (v * scale / 10 for v in surface.a2)
    det = ax * by - ay * bx
    if not det:
        return
    (x0, y0), (x1, y1) = surface.basis
    dx, dy = (x1 - x0) * scale / 10, (y1 - y0) * scale / 10
    u, v = (by * dx - bx * dy) / det, (ax * dy - ay * dx) / det
    # Put both sites away from the tile edge, even if a basis vector falls outside the unit cell.
    u, v = u - round(u), v - round(v)
    cx, cy = (1 - u) / 2, (1 - v) / 2
    tx, ty = origin[0] - ax * cx - bx * cy, origin[1] - ay * cx - by * cy
    pattern = _element(
        _element(root, "defs"),
        "pattern",
        id="lattice",
        patternUnits="userSpaceOnUse",
        width=1,
        height=1,
        patternTransform=f"matrix({ax:.10g} {ay:.10g} {bx:.10g} {by:.10g} {tx:.10g} {ty:.10g})",
    )
    radius = opts.markersize_grid / 2
    # Apply the inverse basis to the markers so dots stay circular on skewed lattices.
    for x, y in ((cx, cy), (cx + u, cy + v)):
        transform = f"matrix({by / det:.10g} {-ay / det:.10g} {-bx / det:.10g} {ax / det:.10g} {x:.10g} {y:.10g})"
        # The covering rectangle supplies the fixed grid opacity, overriding any color alpha.
        _element(pattern, "circle", r=radius, transform=transform, fill=opts.neutral_dot_color, fill_opacity=1)
    _element(
        root,
        "rect",
        x=-radius,
        y=-radius,
        width=size[0] + 2 * radius,
        height=size[1] + 2 * radius,
        fill="url(#lattice)",
        opacity=0.5,
    )


def _render(
    original: sidb_layout,
    pattern: sidb_layout | charge_distribution | None,
    opts: LayoutVisualizationOptions,
    inputs: Sequence[bdl_pair],
    outputs: Sequence[bdl_pair],
    index: int,
    status: operational_status | None = None,
    kink: operational_status | None = None,
) -> bytes | None:
    if pattern is None:
        return None
    try:
        return _build_svg(original, pattern, opts, inputs, outputs, index, status, kink)
    except Exception:
        logger.exception("Could not render the SiDB layout.")
        return None


def _build_svg(
    original: sidb_layout,
    pattern: sidb_layout | charge_distribution,
    opts: LayoutVisualizationOptions,
    inputs: Sequence[bdl_pair],
    outputs: Sequence[bdl_pair],
    index: int,
    status: operational_status | None,
    kink: operational_status | None,
) -> bytes:
    surface = original.get_lattice()
    first, last = original.bounding_box()
    # Each basis site spans a parallelogram. Its four corners bound every site inside it.
    corners = []
    for z in (0, 1):
        low, high = first.y + (z < first.z), last.y - (z > last.z)
        if low <= high:
            corners.extend(surface.nm_position(lattice_site(x, y, z)) for y in (low, high) for x in (first.x, last.x))
    xs, ys = zip(*corners, strict=True)
    xmin, ymin = min(xs), min(ys)
    width, height = max(xs) - xmin, max(ys) - ymin
    pitch_x, pitch_y = hypot(*surface.a1) / 10, hypot(*surface.a2) / 20
    scale = min(
        54 * opts.figsize_width / max(pitch_x, width, 1e-9), 54 * opts.figsize_height / max(pitch_y, height, 1e-9)
    )

    def position(site: lattice_site) -> tuple[float, float]:
        x, y = surface.nm_position(site)
        return (x - xmin) * scale, (y - ymin) * scale

    width, height = width * scale, height * scale
    margin_x = max(13.0, opts.markersize_sidb, opts.padding_x * pitch_x * scale)
    margin_y = max(13.0, opts.markersize_sidb, opts.padding_y * pitch_y * scale)
    left, top, right, bottom = -margin_x, -margin_y, width + margin_x, height + margin_y
    root = Element("svg", xmlns="http://www.w3.org/2000/svg")
    background = _element(root, "rect", fill=opts.background_color)
    if opts.show_grid_dots:
        _draw_grid(root, surface, scale, position(lattice_site(first.x, first.y, 0)), (width, height), opts)

    for site in pattern.sites() if isinstance(pattern, charge_distribution) else pattern.sidbs():
        x, y = position(site)
        charge = (
            pattern.get_charge_state(site) if isinstance(pattern, charge_distribution) else sidb_charge_state.NEUTRAL
        )
        if charge == sidb_charge_state.NEGATIVE:
            fill = edge = opts.negative_charge_color
        elif charge == sidb_charge_state.POSITIVE:
            fill = edge = opts.positive_charge_color
        else:
            fill, edge = opts.highlight_fill_color, opts.highlight_border_color
        _element(
            root,
            "circle",
            cx=x,
            cy=y,
            r=opts.markersize_sidb / 2,
            fill=fill,
            stroke=edge,
            stroke_width=opts.edge_width_sidb,
        )

    bits = f"{index:0{len(inputs)}b}" if inputs else ""
    if len(bits) == len(inputs):
        for bit, pair in zip(bits, inputs, strict=True):
            lx, ly = position(pair.lower)
            ux, uy = position(pair.upper)
            x, y = (lx + ux) / 2, min(ly, uy) - opts.markersize_sidb / 2 - 18
            _glyph(root, bit, x, y, "#a2aab5", f"Input {bit}")
            top = min(top, y - 18)

    if status is not None:
        if kink == operational_status.NON_OPERATIONAL:
            symbol, color, label = "⚡", opts.kink_color, "Kink"
        elif status == operational_status.OPERATIONAL:
            symbol, color, label = "✓", opts.operational_color, "Operational"
        else:
            symbol, color, label = "X", opts.non_operational_color, "Non-operational"
        for pair in outputs:
            lx, ly = position(pair.lower)
            ux, uy = position(pair.upper)
            pad = opts.markersize_sidb / 2 + 6
            x, y = min(lx, ux) - pad, min(ly, uy) - pad
            w, h = abs(lx - ux) + 2 * pad, abs(ly - uy) + 2 * pad
            _element(root, "rect", x=x, y=y, width=w, height=h, rx=4, fill="none", stroke=color, stroke_width=2)
            _glyph(root, symbol, x + w + 17, y + h / 2, color, label)
            left, top = min(left, x - 4), min(top, y - 4)
            right, bottom = max(right, x + w + 33), max(bottom, y + h + 4)

    frame = (left, top, right - left, bottom - top)
    for key, value in zip(("x", "y", "width", "height"), frame, strict=True):
        background.set(key, format(value, ".10g"))
    root.set("viewBox", " ".join(format(value, ".10g") for value in frame))
    root.set("width", format(frame[2], ".10g"))
    root.set("height", format(frame[3], ".10g"))
    return tostring(root, encoding="utf-8")


class LayoutVisualizationService:
    """Generates SVG visualizations of SiDB layouts."""

    @staticmethod
    def create_layout_svgs(
        layout: LayoutModel,
        bdl_encoding: InputSignalEncoding,
        options: LayoutVisualizationOptions | None = None,
        thread_pool: object | None = None,
    ) -> list[bytes | None]:
        """Render every input pattern in iterator order, leaving failed images empty.

        The caller owns scheduling. The optional thread pool is retained for compatibility.
        """
        del thread_pool  # Compatibility with callers of the original batch API.
        _, patterns = LayoutVisualizationService._render_inputs(layout, bdl_encoding, options, index=None)
        return patterns

    @staticmethod
    def create_layout_preview(
        layout: LayoutModel, encoding: InputSignalEncoding, index: int
    ) -> tuple[int, bytes | None]:
        """Render one input combination without constructing the other input layouts.

        Returns:
            The number of input combinations and the selected preview (None if rendering failed).
        """
        count, patterns = LayoutVisualizationService._render_inputs(layout, encoding, None, index)
        return count, patterns[0]

    @staticmethod
    def _render_inputs(
        layout: LayoutModel,
        encoding: InputSignalEncoding,
        options: LayoutVisualizationOptions | None,
        index: int | None,
    ) -> tuple[int, list[bytes | None]]:
        original = layout.sidb_layout
        opts = options or LayoutVisualizationOptions()
        try:
            iterator = None
            if original.num_dots_with_tag(sidb_dot_tag.INPUT):
                iterator = bdl_input_iterator(
                    original,
                    threshold_bdl_interdistance=input_wire_threshold(original),
                    input_bdl_config=SettingsToSymbols.BDL_ENCODING_MAP[encoding],
                )
            pairs = iterator.num_input_pairs() if iterator is not None else 0
            count = 1 << pairs
            if index is not None and not 0 <= index < count:
                msg = f"Input index {index} is outside the {count} available patterns."
                raise LayoutVisualizationError(msg)  # noqa: TRY301
            inputs = _detect_pairs(original, sidb_dot_tag.INPUT) if pairs and opts.show_input_labels else []
            patterns = [
                _render(
                    original,
                    iterator[selected].get_layout() if iterator is not None else original,
                    opts,
                    inputs,
                    (),
                    selected,
                )
                for selected in (range(count) if index is None else (index,))
            ]
        except Exception as exc:
            msg = f"Failed to generate layout preview: {exc}"
            raise LayoutVisualizationError(msg) from exc
        else:
            return count, patterns

    @staticmethod
    def create_charge_distribution_svgs(
        original_layout: sidb_layout,
        charge_layouts: Sequence[charge_distribution | None],
        operational_statuses: Sequence[operational_status | None] | None = None,
        kink_statuses: Sequence[operational_status | None] | None = None,
        options: LayoutVisualizationOptions | None = None,
        thread_pool: object | None = None,
    ) -> list[bytes | None]:
        """Render charge, input and status annotations at their original pattern indices.

        Raises:
            LayoutVisualizationError: If status and charge counts differ or the layout is missing.
        """
        del thread_pool  # Compatibility with callers of the original batch API.
        if not charge_layouts:
            return []

        n = len(charge_layouts)
        if operational_statuses is not None and len(operational_statuses) != n:
            msg = "Length of operational_statuses must match charge_layouts."
            raise LayoutVisualizationError(msg)
        if kink_statuses is not None and len(kink_statuses) != n:
            msg = "Length of kink_statuses must match charge_layouts."
            raise LayoutVisualizationError(msg)

        opts = options or LayoutVisualizationOptions()
        input_pairs = _detect_pairs(original_layout, sidb_dot_tag.INPUT) if opts.show_input_labels else []
        output_pairs = (
            _detect_pairs(original_layout, sidb_dot_tag.OUTPUT)
            if opts.show_output_indicators and operational_statuses is not None
            else []
        )
        return [
            _render(
                original_layout,
                charges,
                opts,
                input_pairs,
                output_pairs,
                i,
                operational_statuses[i] if operational_statuses is not None else None,
                kink_statuses[i] if kink_statuses is not None else None,
            )
            for i, charges in enumerate(charge_layouts)
        ]
