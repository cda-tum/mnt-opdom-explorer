"""Behavior of input pattern, charge and lattice previews."""

from __future__ import annotations

from math import dist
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
from mnt.ode.services.gate_specification import input_wire_threshold
from mnt.pyfiction.sidb import charge_distribution, lattice, lattice_site, sidb_dot_tag, sidb_layout, site_at_row
from mnt.pyfiction.sidb.model import sidb_charge_state
from mnt.pyfiction.sidb.simulation.logic import bdl_input_iterator, bdl_pair, operational_status

if TYPE_CHECKING:
    from collections.abc import Callable

    from pytestqt.qtbot import QtBot

SERVICE = "mnt.ode.services.layout_visualization_service"


def test_input_pattern_batch_and_lazy_selection(gate_layout: LayoutModel) -> None:
    """A missing layout preserves its slot, and a 40-input gate only visits the requested index."""
    with patch(f"{SERVICE}.bdl_input_iterator") as factory:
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


def test_native_iterator_failure(gate_layout: LayoutModel) -> None:
    """Wrap wire detection errors for the preview worker."""
    with (
        patch(f"{SERVICE}.input_wire_threshold", side_effect=ValueError("could not detect wires")),
        pytest.raises(LayoutVisualizationError, match="could not detect wires"),
    ):
        LayoutVisualizationService.create_layout_preview(gate_layout, InputSignalEncoding.DISTANCE, 0)


def test_charge_batch_shapes(gate_layout: LayoutModel) -> None:
    """Status arrays must describe the same input patterns as the charge layouts."""
    layout = gate_layout.sidb_layout
    render = LayoutVisualizationService.create_charge_distribution_svgs
    assert render(layout, []) == []
    with pytest.raises(LayoutVisualizationError, match="operational_statuses"):
        render(layout, [None], operational_statuses=[])
    with pytest.raises(LayoutVisualizationError, match="kink_statuses"):
        render(layout, [None], kink_statuses=[])


def test_charge_status_symbols(gate_layout: LayoutModel) -> None:
    """Keep missing patterns, show both input bits and distinguish a kink from a regular failure."""
    layout = gate_layout.sidb_layout
    patterns = bdl_input_iterator(layout, threshold_bdl_interdistance=input_wire_threshold(layout))
    charges = [charge_distribution(patterns[i].get_layout(), sidb_charge_state.NEGATIVE) for i in (1, 2, 3)]
    good, bad = operational_status.OPERATIONAL, operational_status.NON_OPERATIONAL
    with patch.dict("sys.modules", {"matplotlib.colors": None}):
        missing, success, failure, kink = LayoutVisualizationService.create_charge_distribution_svgs(
            layout, [None, *charges], [None, good, bad, bad], [None, None, None, bad]
        )
    assert missing is None
    assert success
    rendered_sites = fromstring(success).findall("{*}circle")  # noqa: S314 - generated in this test
    assert len(rendered_sites) == charges[0].size() < layout.num_dots()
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
    charged = charge_distribution(layout, sidb_charge_state.NEGATIVE)
    with patch(f"{SERVICE}.detect_bdl_pairs") as detect:
        if outside:
            detect.return_value = [bdl_pair(sidb_dot_tag.OUTPUT, lattice_site(200, 200), lattice_site(201, 200))]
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
    "make_surface",
    [lattice.si_100_2x1, lattice.si_111_1x1, lambda: lattice("oblique", (4, 1), (1.2, 6), [(0.2, 0.3), (1.2, 2)])],
    ids=["Si(100)", "Si(111)", "oblique"],
)
def test_surface_atoms_and_grid_at_physical_sites(qtbot: QtBot, make_surface: Callable[[], lattice]) -> None:
    """Check both reconstructions and a custom SQD surface against their native nanometer positions."""
    del qtbot  # A GUI application owns the pixmaps.
    surface = make_surface()
    layout = sidb_layout(surface)
    occupied = [(-3, -2), (1, -2), (-3, -1), (-1, 2)]
    for site in occupied:
        layout.assign_sidb(site_at_row(*site))
    model = LayoutModel(source_file_path=Path("surface.sqd"), sidb_layout=layout)
    opts = LayoutVisualizationOptions(background_color="black", neutral_dot_color="#f001", highlight_fill_color="white")
    (svg,) = LayoutVisualizationService.create_layout_svgs(model, InputSignalEncoding.DISTANCE, opts)
    assert svg

    root = fromstring(svg)  # noqa: S314 - generated in this test
    vx, vy, vw, vh = map(float, root.attrib["viewBox"].split())
    circles = [(float(c.attrib["cx"]), float(c.attrib["cy"])) for c in root.findall("{*}circle")]
    assert len(circles) == len(occupied)
    # The first two occupied sites are on the same row, four cells apart.
    anchor = surface.nm_position(site_at_row(*occupied[0]))
    scale = dist(circles[0], circles[1]) / dist(anchor, surface.nm_position(site_at_row(*occupied[1])))
    renderer = QSvgRenderer(QByteArray(svg))
    assert renderer.isValid()
    for ratio in (1, 3):
        image = QImage(renderer.defaultSize() * ratio, QImage.Format.Format_ARGB32_Premultiplied)
        with QPainter(image) as painter:
            renderer.render(painter)
        for x, row in [*occupied, (-2, -2), (-2, -1), (-1, 0), (0, 1)]:
            nx, ny = surface.nm_position(site_at_row(x, row))
            px = round(((nx - anchor[0]) * scale + circles[0][0] - vx) * image.width() / vw)
            py = round(((ny - anchor[1]) * scale + circles[0][1] - vy) * image.height() / vh)
            color = image.pixelColor(px, py)
            if (x, row) in occupied:
                assert color.name() == "#ffffff"
            else:
                # The red, half-opacity grid dots remain registered with the occupied sites.
                assert max(image.pixelColor(px + dx, py + dy).red() for dx in (-1, 0, 1) for dy in (-1, 0, 1)) > 25
                assert color.green() == 0


def test_sparse_layout_svg_is_independent_of_empty_area() -> None:
    """A widely separated pair should not serialize the billions of sites between it."""
    layout = sidb_layout()
    for site in [(0, 0), (50_000, 50_000)]:
        layout.assign_sidb(site_at_row(*site))
    model = LayoutModel(source_file_path=Path("sparse.sqd"), sidb_layout=layout)
    with (
        patch(f"{SERVICE}.input_wire_threshold") as wires,
        patch(f"{SERVICE}.bdl_input_iterator") as iterator,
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
