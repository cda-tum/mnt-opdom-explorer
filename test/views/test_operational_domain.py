"""Exercise PyQtGraph rendering and point selection on the Qt thread."""

from __future__ import annotations

from typing import TYPE_CHECKING

import numpy as np
import pyqtgraph as pg
import pytest
from PyQt6.QtCore import QPointF, Qt

from mnt.ode.models import OperationalDomainPlotOptions
from mnt.ode.services.operational_domain_plotting_service import DomainPlot, OperationalDomainPlottingService
from mnt.ode.views.domain_plot import Domain2D, Palette

if TYPE_CHECKING:
    from pytestqt.qtbot import QtBot

    from mnt.ode.services.operational_domain_plotting_service import DomainColumns


@pytest.mark.parametrize("show_failed", [False, True])
def test_grid_colors_and_alignment(qtbot: QtBot, *, show_failed: bool) -> None:
    """The image retains sample centers, status colors and alpha in the selected order."""
    x, y = np.indices((7, 5)).reshape(2, -1)
    columns: DomainColumns = {
        "epsilon_r": np.asarray(2 + x * 0.01, dtype=np.float64),
        "lambda_tf": np.asarray(4 + y * 0.02, dtype=np.float64),
        "operational status": np.asarray((x == 2) & (y == 1), dtype=np.bool_),
    }
    options = OperationalDomainPlotOptions(include_non_operational=show_failed, non_operational_marker_alpha=0.3)
    plot = OperationalDomainPlottingService._plot_arrays(columns, options)
    view = Domain2D(plot)
    qtbot.addWidget(view)
    (image,) = view.getPlotItem().items
    assert isinstance(image, pg.ImageItem)
    assert image.image.shape == (5, 7, 4)
    center = image.mapToParent(QPointF(2.5, 1.5))
    assert (center.x(), center.y()) == pytest.approx((2.02, 4.02))
    np.testing.assert_array_equal(image.image[1, 2], [128, 26, 153, 255])
    assert image.image[0, 0, 3] == pytest.approx(76.5 if show_failed else 0, abs=1)
    assert len(view.getPlotItem().legend.items) == 1 + show_failed


def test_log_click_and_highlight(qtbot: QtBot) -> None:
    """Restore the background when a selection changes and return clicks in physical units."""
    options = OperationalDomainPlotOptions(x_range=(1, 100), y_range=(1, 100), x_log=True, y_log=True)
    data = DomainPlot(options, np.array([1.0, 10.0]), np.array([10.0, 100.0]), np.array([True, False]), None, None)
    view = Domain2D(data)
    qtbot.addWidget(view)
    view.resize(600, 400)
    view.show()
    qtbot.waitUntil(view.isVisible)
    clean = view.grab().toImage()
    passed, failed = view.getPlotItem().items
    np.testing.assert_equal(passed.getData(), [[0.0], [1.0]])
    np.testing.assert_equal(failed.getData(), [[1.0], [2.0]])
    pos = view.mapFromScene(view.getViewBox().mapViewToScene(QPointF(1, 1)))
    with qtbot.waitSignal(view.selected) as point:
        qtbot.mouseClick(view.viewport(), Qt.MouseButton.LeftButton, pos=pos)
    assert point.args == pytest.approx([10.0, 10.0], rel=0.02)
    view.highlight((10.0, 10.0, "(10, 10)"))
    assert view.grab().toImage() != clean
    view.highlight(None)
    assert view.grab().toImage() == clean
    view.resize(700, 500)
    view.highlight((1.0, 100.0, "(1, 100)"))
    assert not view.grab().isNull()


def test_temperature_palette(qtbot: QtBot) -> None:
    """Exclude failures from the Kelvin scale, even when the sole valid temperature is zero."""
    options = OperationalDomainPlotOptions()
    plot = DomainPlot(
        options, np.array([1.0, 2.0]), np.array([3.0, 4.0]), np.array([True, False]), None, np.array([0.0, 900.0])
    )
    palette = Palette(plot)
    assert palette.levels == (-0.5, 0.5)
    assert palette.indices[0] > 0
    assert palette.indices[1] == 0
    view = Domain2D(plot)
    qtbot.addWidget(view)
    assert not view.grab().isNull()


@pytest.mark.parametrize(("passed_size", "failed_size", "visible"), [(0, 2, 2.0), (4, 0, 1.0)])
def test_zero_size_hides_points(qtbot: QtBot, passed_size: int, failed_size: int, visible: float) -> None:
    """A zero-size category contributes no scatter points or legend symbol."""
    options = OperationalDomainPlotOptions(operational_marker_size=passed_size, non_operational_marker_size=failed_size)
    data = DomainPlot(options, np.array([1.0, 2.0]), np.array([3.0, 4.0]), np.array([True, False]), None, None)
    view = Domain2D(data)
    qtbot.addWidget(view)
    (layer,) = view.getPlotItem().items
    np.testing.assert_equal(layer.getData()[0], [visible])
    assert len(view.getPlotItem().legend.items) == 1


def test_custom_plot_colors(qtbot: QtBot) -> None:
    """The title, axes, legend and temperature scale accept configured color aliases."""
    options = OperationalDomainPlotOptions(
        title="Sweep", title_color="tab:red", background_color="tab:blue", label_color="0.5"
    )
    data = DomainPlot(options, np.array([1.0]), np.array([2.0]), np.array([True]), None, None)
    view = Domain2D(data)
    qtbot.addWidget(view)
    plot = view.getPlotItem()
    assert plot.getAxis("left").labelStyle["color"] == "#808080"
    assert plot.legend.brush().color().name() == "#1f77b4"
    assert plot.legend.labelTextColor().name() == "#808080"
    assert Palette(data).colorbar().getAxis("left").labelStyle["color"] == "#808080"
