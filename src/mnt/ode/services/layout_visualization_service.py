"""Generate vector previews of the SiDB lattice, input bits and output states."""

from __future__ import annotations

import logging
import re
from dataclasses import dataclass
from typing import TYPE_CHECKING
from xml.etree.ElementTree import Element, SubElement, tostring

from mnt.pyfiction import (
    bdl_input_iterator_100,
    bdl_input_iterator_111,
    detect_bdl_pairs,
    offset_coordinate,
    operational_status,
    sidb_100_lattice,
    sidb_111_lattice,
    sidb_charge_state,
    sidb_nm_position,
    sidb_technology,
)

from ..models import ChargeLayoutVisualizationConfiguration, LayoutVisualizationOptions
from .gate_specification import input_iterator_params

if TYPE_CHECKING:
    from collections.abc import Sequence

    from mnt.pyfiction import bdl_pair

    from ..models import InputSignalEncoding, LayoutModel, SiDBChargeLayoutType, SiDBLayoutType

logger = logging.getLogger(__name__)


class LayoutVisualizationError(Exception):
    """The layout or pattern selection could not be prepared for rendering."""


def _detect_pairs(lyt: SiDBLayoutType, cell_type: sidb_technology.cell_type) -> list[bdl_pair]:
    """A missing annotation must still leave the physical layout visible."""
    try:
        return detect_bdl_pairs(lyt, cell_type)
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


@dataclass(frozen=True)
class _Lattice:
    """Two-site basis of the H-Si surface, measured in nanometers."""

    pitch_x: float
    pitch_y: float
    basis_x: float
    basis_y: float

    @classmethod
    def from_layout(cls, layout: SiDBLayoutType) -> _Lattice:
        if isinstance(layout, sidb_111_lattice):
            # pyfiction 0.8.0 dispatches sidb_nm_position to the Si(100) base-class overload.
            # Si(111) values come from fiction v0.8.0's sidb_lattice_orientations.hpp (Å converted to nm).
            return cls(0.665, 0.384, 0.33255, 0.192)
        pitch_x, _ = sidb_nm_position(layout, offset_coordinate(1, 0))
        _, pitch_y = sidb_nm_position(layout, offset_coordinate(0, 2))
        return cls(pitch_x, pitch_y, *sidb_nm_position(layout, offset_coordinate(0, 1)))

    def position(self, site: offset_coordinate) -> tuple[float, float]:
        row, basis = divmod(site.y, 2)
        return site.x * self.pitch_x + basis * self.basis_x, row * self.pitch_y + basis * self.basis_y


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
    lattice: _Lattice,
    scale: float,
    origin: tuple[float, float],
    size: tuple[float, float],
    opts: LayoutVisualizationOptions,
) -> None:
    """Tile the two-site unit cell over the viewport, including the staggered Si(111) rows."""
    width, height = lattice.pitch_x * scale, lattice.pitch_y * scale
    radius = opts.markersize_grid / 2
    # Position both circles inside the tile so a tile boundary cannot cut a dot in half.
    tx = (width - lattice.basis_x * scale) / 2
    ty = (height - lattice.basis_y * scale) / 2
    pattern = _element(
        _element(root, "defs"),
        "pattern",
        id="lattice",
        patternUnits="userSpaceOnUse",
        x=origin[0] - tx,
        y=origin[1] - ty,
        width=width,
        height=height,
    )
    for x, y in ((tx, ty), (tx + lattice.basis_x * scale, ty + lattice.basis_y * scale)):
        # The covering rectangle supplies the fixed grid opacity, overriding any color alpha.
        _element(pattern, "circle", cx=x, cy=y, r=radius, fill=opts.neutral_dot_color, fill_opacity=1)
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
    layout: SiDBLayoutType | None,
    opts: LayoutVisualizationOptions,
    config: ChargeLayoutVisualizationConfiguration,
    bounds: tuple[offset_coordinate, offset_coordinate],
    inputs: Sequence[bdl_pair],
    outputs: Sequence[bdl_pair],
) -> bytes | None:
    if layout is None:
        return None
    try:
        return _build_svg(layout, opts, config, bounds, inputs, outputs)
    except Exception:
        logger.exception("Could not render the SiDB layout.")
        return None


def _build_svg(
    layout: SiDBLayoutType,
    opts: LayoutVisualizationOptions,
    config: ChargeLayoutVisualizationConfiguration,
    bounds: tuple[offset_coordinate, offset_coordinate],
    inputs: Sequence[bdl_pair],
    outputs: Sequence[bdl_pair],
) -> bytes:
    lattice = _Lattice.from_layout(layout)
    first, last = bounds
    xmin, ymin = lattice.position(first)
    xmax, ymax = lattice.position(last)
    if first.y != last.y:
        xmin = first.x * lattice.pitch_x
        xmax = last.x * lattice.pitch_x + lattice.basis_x
    # Isotropic scaling preserves both the bond lengths and the reconstruction's angles.
    scale = min(
        54 * opts.figsize_width / max(lattice.pitch_x, xmax - xmin),
        54 * opts.figsize_height / max(lattice.pitch_y / 2, ymax - ymin),
    )
    width, height = (xmax - xmin) * scale, (ymax - ymin) * scale

    def position(site: offset_coordinate) -> tuple[float, float]:
        x, y = lattice.position(site)
        return (x - xmin) * scale, (y - ymin) * scale

    margin_x = max(13.0, opts.markersize_sidb, opts.padding_x * lattice.pitch_x * scale)
    margin_y = max(13.0, opts.markersize_sidb, opts.padding_y * lattice.pitch_y * scale / 2)
    left, top, right, bottom = -margin_x, -margin_y, width + margin_x, height + margin_y
    root = Element("svg", xmlns="http://www.w3.org/2000/svg")
    background = _element(root, "rect", fill=opts.background_color)
    if opts.show_grid_dots:
        first_even = offset_coordinate(first.x, first.y - first.y % 2)
        _draw_grid(root, lattice, scale, position(first_even), (width, height), opts)

    charged = config.charge_layout
    for cell in (charged if charged is not None else layout).cells():
        x, y = position(cell)
        charge = charged.get_charge_state(cell) if charged is not None else sidb_charge_state.NEUTRAL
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

    bits = config.binary_input_string or ""
    if len(bits) == len(inputs):
        for bit, pair in zip(bits, inputs, strict=True):
            if layout.is_within_bounds(pair.lower) and layout.is_within_bounds(pair.upper):
                lx, ly = position(pair.lower)
                ux, uy = position(pair.upper)
                x, y = (lx + ux) / 2, min(ly, uy) - opts.markersize_sidb / 2 - 18
                _glyph(root, bit, x, y, "#a2aab5", f"Input {bit}")
                top = min(top, y - 18)

    if config.operational_status is not None:
        if config.kink_induced_operational_status == operational_status.NON_OPERATIONAL:
            symbol, color, label = "⚡", opts.kink_color, "Kink"
        elif config.operational_status == operational_status.OPERATIONAL:
            symbol, color, label = "✓", opts.operational_color, "Operational"
        else:
            symbol, color, label = "X", opts.non_operational_color, "Non-operational"
        for pair in outputs:
            if layout.is_within_bounds(pair.lower) and layout.is_within_bounds(pair.upper):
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
        if original is None:
            msg = "SiDB layout cannot be None."
            raise LayoutVisualizationError(msg)
        opts = options or LayoutVisualizationOptions()
        try:
            iterator = None
            if original.num_pis():
                params = input_iterator_params(original, encoding)
                if isinstance(original, sidb_100_lattice):
                    iterator = bdl_input_iterator_100(original, params)
                elif isinstance(original, sidb_111_lattice):
                    iterator = bdl_input_iterator_111(original, params)
                else:
                    msg = "Unsupported layout type for BDL iterator."
                    raise LayoutVisualizationError(msg)  # noqa: TRY301
            pairs = iterator.num_input_pairs() if iterator is not None else 0
            count = 1 << pairs
            if index is not None and not 0 <= index < count:
                msg = f"Input index {index} is outside the {count} available patterns."
                raise LayoutVisualizationError(msg)  # noqa: TRY301
            bounds = original.bounding_box_2d()
            input_pairs = (
                _detect_pairs(original, sidb_technology.cell_type.INPUT) if pairs and opts.show_input_labels else []
            )
            patterns = []
            for selected in range(count) if index is None else (index,):
                config = ChargeLayoutVisualizationConfiguration(
                    binary_input_string=f"{selected:0{pairs}b}" if pairs else None
                )
                svg = _render(
                    iterator[selected].get_layout() if iterator is not None else original,
                    opts,
                    config,
                    bounds,
                    input_pairs,
                    (),
                )
                patterns.append(svg)
        except Exception as exc:
            msg = f"Failed to generate layout preview: {exc}"
            raise LayoutVisualizationError(msg) from exc
        else:
            return count, patterns

    @staticmethod
    def create_charge_distribution_svgs(
        original_layout: SiDBLayoutType,
        charge_layouts: Sequence[SiDBChargeLayoutType | None],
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
        if original_layout is None:
            msg = "Original layout cannot be None."
            raise LayoutVisualizationError(msg)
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
        input_pairs = _detect_pairs(original_layout, sidb_technology.cell_type.INPUT) if opts.show_input_labels else []
        output_pairs = (
            _detect_pairs(original_layout, sidb_technology.cell_type.OUTPUT)
            if opts.show_output_indicators and operational_statuses is not None
            else []
        )
        bounds = original_layout.bounding_box_2d()

        svgs: list[bytes | None] = [None] * n
        for i, charge_lyt_item in enumerate(charge_layouts):
            if charge_lyt_item is None:
                logger.warning("Skipping SVG for input index %d because charge layout is None.", i)
                continue

            op_stat = operational_statuses[i] if operational_statuses is not None else None
            kink_stat = kink_statuses[i] if kink_statuses is not None else None
            bin_val_str = f"{i:0{len(input_pairs)}b}" if input_pairs else None

            plot_config = ChargeLayoutVisualizationConfiguration(
                charge_layout=charge_lyt_item,
                operational_status=op_stat,
                kink_induced_operational_status=kink_stat,
                binary_input_string=bin_val_str,
            )
            svgs[i] = _render(original_layout, opts, plot_config, bounds, input_pairs, output_pairs)

        return svgs
