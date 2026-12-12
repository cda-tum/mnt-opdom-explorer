"""Behavior of input pattern, charge and lattice previews."""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING
from unittest.mock import patch
from xml.etree.ElementTree import fromstring

import pytest
from PyQt6.QtCore import QByteArray
from PyQt6.QtGui import QImage, QPainter
from PyQt6.QtSvg import QSvgRenderer

from mnt.ode.models import InputSignalEncoding, LayoutModel, LayoutVisualizationOptions
from mnt.ode.services import LayoutVisualizationError, LayoutVisualizationService
from mnt.ode.utils.pixmap_conversion import render_pixmap
from mnt.pyfiction import (
    bdl_pair,
    charge_distribution_surface_100,
    offset_coordinate,
    operational_status,
    sidb_100_lattice,
    sidb_111_lattice,
    sidb_technology,
)

if TYPE_CHECKING:
    from pytestqt.qtbot import QtBot

SERVICE = "mnt.ode.services.layout_visualization_service"


def test_input_pattern_batch_and_lazy_selection(gate_layout: LayoutModel) -> None:
    """A missing layout preserves its slot, and a 40-input gate only visits the requested index."""
    with patch(f"{SERVICE}.bdl_input_iterator_100") as factory:
        iterator = factory.return_value
        iterator.num_input_pairs.return_value = 1
        iterator.__getitem__.return_value.get_layout.side_effect = [None, gate_layout.sidb_layout]
        missing, present = LayoutVisualizationService.create_layout_svgs(gate_layout, InputSignalEncoding.DISTANCE)
        assert missing is None
        assert present
        assert QSvgRenderer(QByteArray(present)).isValid()

        iterator.reset_mock()
        iterator.num_input_pairs.return_value = 40
        iterator.__getitem__.return_value.get_layout.side_effect = None
        iterator.__getitem__.return_value.get_layout.return_value = gate_layout.sidb_layout
        count, selected = LayoutVisualizationService.create_layout_preview(
            gate_layout, InputSignalEncoding.PRESENCE, 171
        )
        assert count == 2**40
        assert selected
        assert QSvgRenderer(QByteArray(selected)).isValid()
        iterator.__getitem__.assert_called_once_with(171)


def test_native_iterator_failure_and_missing_layout(gate_layout: LayoutModel) -> None:
    """Wrap construction errors for the preview worker and reject a missing native layout."""
    with (
        patch(f"{SERVICE}.input_iterator_params", side_effect=ValueError("could not detect wires")),
        pytest.raises(LayoutVisualizationError, match="could not detect wires"),
    ):
        LayoutVisualizationService.create_layout_preview(gate_layout, InputSignalEncoding.DISTANCE, 0)
    missing = LayoutModel(source_file_path=Path("empty.sqd"), sidb_layout=None)
    with pytest.raises(LayoutVisualizationError, match="SiDB layout cannot be None"):
        LayoutVisualizationService.create_layout_preview(missing, InputSignalEncoding.DISTANCE, 0)


def test_charge_batch_shapes(gate_layout: LayoutModel) -> None:
    """Status arrays must describe the same input patterns as the charge layouts."""
    layout = gate_layout.sidb_layout
    assert layout is not None
    render = LayoutVisualizationService.create_charge_distribution_svgs
    assert render(layout, []) == []
    with pytest.raises(LayoutVisualizationError, match="operational_statuses"):
        render(layout, [None], operational_statuses=[])
    with pytest.raises(LayoutVisualizationError, match="kink_statuses"):
        render(layout, [None], kink_statuses=[])


def test_charge_status_symbols(gate_layout: LayoutModel) -> None:
    """Keep missing patterns, show both input bits and distinguish a kink from a regular failure."""
    layout = gate_layout.sidb_layout
    assert layout is not None
    charged = charge_distribution_surface_100(layout)
    good, bad = operational_status.OPERATIONAL, operational_status.NON_OPERATIONAL
    with patch.dict("sys.modules", {"matplotlib.colors": None}):
        missing, success, failure, kink = LayoutVisualizationService.create_charge_distribution_svgs(
            layout, [None, charged, charged, charged], [None, good, bad, bad], [None, None, None, bad]
        )
    assert missing is None
    assert success
    assert b'aria-label="Operational"' in success
    assert b'aria-label="Input 0"' in success
    assert b'aria-label="Input 1"' in success
    assert failure
    assert b'aria-label="Non-operational"' in failure
    assert kink
    assert b'aria-label="Kink"' in kink
    assert b'aria-label="Non-operational"' not in kink


@pytest.mark.parametrize("outside", [False, True])
def test_unavailable_annotations_preserve_charges(gate_layout: LayoutModel, *, outside: bool) -> None:
    """Detection failures and pairs outside the gate omit only the annotations."""
    layout = gate_layout.sidb_layout
    assert layout is not None
    charged = charge_distribution_surface_100(layout)
    with patch(f"{SERVICE}.detect_bdl_pairs") as detect:
        if outside:
            detect.return_value = [
                bdl_pair(sidb_technology.cell_type.OUTPUT, offset_coordinate(200, 200), offset_coordinate(201, 200))
            ]
        else:
            detect.side_effect = ValueError("unavailable pairs")
        (svg,) = LayoutVisualizationService.create_charge_distribution_svgs(
            layout,
            [charged],
            [operational_status.OPERATIONAL],
            options=LayoutVisualizationOptions(show_grid_dots=False),
        )
    assert svg
    assert b"#00adae" in svg.lower()
    assert b"aria-label" not in svg


@pytest.mark.parametrize(
    ("lattice_type", "pitch_x", "pitch_y", "basis_x", "basis_y"),
    [(sidb_100_lattice, 0.384, 0.768, 0.0, 0.225), (sidb_111_lattice, 0.665, 0.384, 0.33255, 0.192)],
)
def test_surface_atoms_and_grid_at_physical_sites(
    qtbot: QtBot,
    lattice_type: type[sidb_100_lattice | sidb_111_lattice],
    pitch_x: float,
    pitch_y: float,
    basis_x: float,
    basis_y: float,
) -> None:
    """Check both reconstructions against their physical basis at single and triple resolution."""
    del qtbot  # A GUI application owns the pixmaps.
    lattice = lattice_type((4, 4))
    occupied = [(0, 0), (4, 0), (0, 1), (2, 4)]
    for site in occupied:
        lattice.assign_cell_type(site, sidb_technology.cell_type.NORMAL)
    model = LayoutModel(source_file_path=Path("surface.sqd"), sidb_layout=lattice)
    opts = LayoutVisualizationOptions(background_color="black", neutral_dot_color="#f001", highlight_fill_color="white")
    (svg,) = LayoutVisualizationService.create_layout_svgs(model, InputSignalEncoding.DISTANCE, opts)
    assert svg

    root = fromstring(svg)  # noqa: S314 - generated in this test
    vx, vy, vw, vh = map(float, root.attrib["viewBox"].split())
    circles = [(float(c.attrib["cx"]), float(c.attrib["cy"])) for c in root.findall("{*}circle")]
    assert len(circles) == len(occupied)
    scale = max(x for x, y in circles if y == 0) / (4 * pitch_x)
    renderer = QSvgRenderer(QByteArray(svg))
    assert renderer.isValid()
    for ratio in (1, 3):
        image = render_pixmap(renderer, renderer.defaultSize(), ratio).toImage()
        for x, row in [*occupied, (1, 0), (1, 1), (2, 2), (3, 3)]:
            cell_y, basis = divmod(row, 2)
            px = round(((x * pitch_x + basis * basis_x) * scale - vx) * image.width() / vw)
            py = round(((cell_y * pitch_y + basis * basis_y) * scale - vy) * image.height() / vh)
            color = image.pixelColor(px, py)
            if (x, row) in occupied:
                assert color.name() == "#ffffff"
            else:
                # The red, half-opacity grid dots remain registered with the occupied sites.
                assert max(image.pixelColor(px + dx, py + dy).red() for dx in (-1, 0, 1) for dy in (-1, 0, 1)) > 25
                assert color.green() == 0


def test_sparse_layout_svg_is_independent_of_empty_area() -> None:
    """A widely separated pair should not serialize the billions of sites between it."""
    lattice = sidb_100_lattice((50_000, 50_000))
    for site in [(0, 0), (50_000, 50_000)]:
        lattice.assign_cell_type(site, sidb_technology.cell_type.NORMAL)
    model = LayoutModel(source_file_path=Path("sparse.sqd"), sidb_layout=lattice)
    with (
        patch(f"{SERVICE}.input_iterator_params") as wires,
        patch(f"{SERVICE}.bdl_input_iterator_100") as iterator,
        patch(f"{SERVICE}.detect_bdl_pairs") as pairs,
    ):
        count, svg = LayoutVisualizationService.create_layout_preview(model, InputSignalEncoding.PRESENCE, 0)
        with pytest.raises(LayoutVisualizationError, match="Input index 1 is outside the 1 available patterns"):
            LayoutVisualizationService.create_layout_preview(model, InputSignalEncoding.PRESENCE, 1)
    wires.assert_not_called()
    iterator.assert_not_called()
    pairs.assert_not_called()
    assert count == 1
    assert svg
    assert len(svg) < 3_000


@pytest.mark.parametrize(
    ("color", "expected"),
    [
        ("tab:orange", (255, 127, 14, 255)),
        ("r", (255, 0, 0, 255)),
        ("0.5", (128, 128, 128, 255)),
        ("rebeccapurple", (102, 51, 153, 255)),
        ("#22446680", (34, 68, 102, 128)),
    ],
)
def test_configured_layout_colors_render_in_qt(
    gate_layout: LayoutModel, color: str, expected: tuple[int, int, int, int]
) -> None:
    """The preview preserves Matplotlib colors and alpha when Qt paints the SVG."""
    opts = LayoutVisualizationOptions(
        background_color="none",
        highlight_fill_color=color,
        highlight_border_color="r",
        show_grid_dots=False,
        show_input_labels=False,
        markersize_sidb=20,
        edge_width_sidb=4,
    )
    svg = LayoutVisualizationService.create_layout_svgs(gate_layout, InputSignalEncoding.DISTANCE, opts)[0]
    assert svg
    root = fromstring(svg)  # noqa: S314 - generated in this test
    vx, vy, vw, vh = map(float, root.attrib["viewBox"].split())
    site = root.find("{*}circle")
    assert site is not None
    renderer = QSvgRenderer(QByteArray(svg))
    image = QImage(renderer.defaultSize(), QImage.Format.Format_ARGB32_Premultiplied)
    image.fill(0)
    with QPainter(image) as painter:
        renderer.render(painter)
    x = float(site.attrib["cx"]) - vx
    y = round((float(site.attrib["cy"]) - vy) * image.height() / vh)
    center = image.pixelColor(round(x * image.width() / vw), y).getRgb()
    assert center == pytest.approx(expected, abs=1)  # Qt rounds premultiplied-alpha channels.
    assert image.pixelColor(round((x + 10) * image.width() / vw), y).name() == "#ff0000"
