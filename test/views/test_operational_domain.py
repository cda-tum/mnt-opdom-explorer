"""Check the rendered point overlay independently of the simulation worker."""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING

import numpy as np
from matplotlib.figure import Figure

from mnt.ode.models import ApplicationSettingsModel, LayoutModel, OperationalDomainPlotOptions
from mnt.ode.viewmodels.operational_domain import OperationalDomainViewModel
from mnt.ode.views.operational_domain import OperationalDomainView
from mnt.pyfiction.sidb import sidb_layout

if TYPE_CHECKING:
    from pytestqt.qtbot import QtBot


def test_move_and_clear_highlight(qtbot: QtBot) -> None:
    """Updating a point restores the old pixels, even for labels extending outside the axes."""
    options = OperationalDomainPlotOptions()
    layout = LayoutModel(source_file_path=Path("gate.sqd"), sidb_layout=sidb_layout())
    vm = OperationalDomainViewModel(layout, ApplicationSettingsModel(), options)
    view = OperationalDomainView(vm)
    qtbot.addWidget(view)
    figure = Figure()
    ax = figure.subplots()
    ax.plot([0, 10], [0, 10], "o")
    vm.plot_ready.emit(figure)
    canvas = view._canvas
    assert canvas is not None
    canvas.draw()
    clean = np.asarray(canvas.buffer_rgba()).copy()
    draws = []
    canvas.mpl_connect("draw_event", draws.append)

    vm.highlight_point_changed.emit(0.0, 10.0, options)
    assert not np.array_equal(clean, canvas.buffer_rgba())
    vm.highlight_point_changed.emit(5.0, 5.0, options)
    moved = np.asarray(canvas.buffer_rgba()).copy()
    vm.clear_highlight()
    np.testing.assert_array_equal(canvas.buffer_rgba(), clean)
    assert not draws

    vm.highlight_point_changed.emit(5.0, 5.0, options)
    canvas.draw()
    np.testing.assert_array_equal(canvas.buffer_rgba(), moved)
    figure.set_size_inches(5, 4)
    canvas.draw()
    resized = np.asarray(canvas.buffer_rgba()).copy()
    vm.clear_highlight()
    cleared = np.asarray(canvas.buffer_rgba()).copy()
    assert not np.array_equal(resized, cleared)
    canvas.draw()
    np.testing.assert_array_equal(canvas.buffer_rgba(), cleared)

    replacement = Figure()
    replacement.add_subplot(projection="3d")
    vm.plot_ready.emit(replacement)
    assert view._background is None
    canvas.draw()
    assert view._background is None
