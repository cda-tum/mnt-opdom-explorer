"""Regression tests for asynchronous input-pattern selection and charge previews."""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING
from unittest.mock import Mock, patch

from PyQt6.QtCore import QCoreApplication, QEvent, QThreadPool

from mnt.ode.models import InputSignalEncoding, LayoutModel
from mnt.ode.viewmodels.layout_preview import MAX_INPUT_INDEX, LayoutPreviewViewModel
from mnt.ode.views.layout_visualization import LayoutVisualizationWidget
from mnt.pyfiction.sidb import sidb_layout

if TYPE_CHECKING:
    import pytest
    from pytestqt.qtbot import QtBot


def test_slider_coalesces_patterns_and_encoding_changes(qtbot: QtBot) -> None:
    """Show only the requested pattern after rapid scrubbing, including very large input counts."""
    pool = Mock(spec=QThreadPool)
    vm = LayoutPreviewViewModel(Mock(), pool)
    widget = LayoutVisualizationWidget(vm)
    qtbot.addWidget(widget)
    vm.set_layout(LayoutModel(source_file_path=Path("many.sqd"), sidb_layout=sidb_layout()))
    first = pool.start.call_args.args[0]
    count = 1 << 40
    svg = b'<svg xmlns="http://www.w3.org/2000/svg" width="8" height="8"><circle cx="4" cy="4" r="2"/></svg>'
    with qtbot.waitSignal(vm.layout_prepared):
        first.signals.finished.emit(count, svg, "")
    assert widget.input_slider.maximum() == MAX_INPUT_INDEX
    assert str(count) in widget.input_slider.toolTip()
    assert not widget.pixmap_label.pixmap().isNull()

    widget.input_slider.setValue(1)
    superseded = pool.start.call_args.args[0]
    widget.input_slider.setValue(100)
    widget.input_slider.setValue(MAX_INPUT_INDEX)
    vm.set_encoding(InputSignalEncoding.PRESENCE)
    assert pool.start.call_count == 2
    superseded.signals.finished.emit(count, svg, "")
    qtbot.waitUntil(lambda: pool.start.call_count == 3)
    latest = pool.start.call_args.args[0]
    assert latest.encoding == InputSignalEncoding.PRESENCE
    assert latest.index == MAX_INPUT_INDEX
    assert widget.pixmap_label.pixmap().isNull()
    latest.signals.finished.emit(count, None, "")
    qtbot.waitUntil(lambda: "unavailable" in widget.pixmap_label.text())

    vm.show_charge_layouts([None, svg])
    assert widget.input_slider.value() == 0
    assert widget.input_slider.maximum() == 1
    assert widget.pixmap_label.pixmap().isNull()
    widget.input_slider.setValue(1)
    assert not widget.pixmap_label.pixmap().isNull()
    vm.set_encoding(InputSignalEncoding.DISTANCE)
    vm.show_normal_layouts()
    assert widget.input_slider.value() == 0
    assert widget.input_slider.maximum() == MAX_INPUT_INDEX
    assert not widget.pixmap_label.pixmap().isNull()
    assert pool.start.call_count == 3


def test_replacement_waits_only_for_active_preview(qtbot: QtBot) -> None:
    """Retire a preview without submitting a chain of abandoned jobs."""
    pool = Mock(spec=QThreadPool)
    vm = LayoutPreviewViewModel(Mock(), pool)
    for name in ["first.sqd", "second.sqd", "last.sqd"]:
        vm.set_layout(LayoutModel(source_file_path=Path(name), sidb_layout=sidb_layout()))
    assert pool.start.call_count == 1
    old = pool.start.call_args.args[0]
    with qtbot.assertNotEmitted(vm.layout_prepared):
        old.signals.finished.emit(4, b"old", "")
        QCoreApplication.processEvents()
    assert pool.start.call_count == 2
    last = pool.start.call_args.args[0]
    assert last.layout.source_file_path == Path("last.sqd")
    vm.set_layout(None)
    with qtbot.assertNotEmitted(vm.layout_prepared), qtbot.assertNotEmitted(vm.selection_changed):
        last.signals.finished.emit(4, b"last", "")
        QCoreApplication.processEvents()
    assert pool.start.call_count == 2


def test_malformed_charge_svg_clears_previous_image(qtbot: QtBot) -> None:
    """Selecting malformed SVG clears the old charge image and allows navigation back to it."""
    vm = LayoutPreviewViewModel(Mock(), Mock(spec=QThreadPool))
    widget = LayoutVisualizationWidget(vm)
    qtbot.addWidget(widget)
    vm.show_charge_layouts([b'<svg xmlns="http://www.w3.org/2000/svg" width="8" height="8"/>', b"<svg"])
    assert not widget.pixmap_label.pixmap().isNull()

    widget.input_slider.setValue(1)
    assert widget.pixmap_label.pixmap().isNull()
    widget.input_slider.setValue(0)
    assert not widget.pixmap_label.pixmap().isNull()
    vm.set_layout(None)
    assert widget.pixmap_label.pixmap().isNull()
    assert not widget.input_slider.isEnabled()


def test_preview_preserves_full_svg_across_dpi_changes(qtbot: QtBot, monkeypatch: pytest.MonkeyPatch) -> None:
    """Changing monitor scale rasterizes both ends of a wide SVG at the new resolution."""
    vm = LayoutPreviewViewModel(Mock(), Mock(spec=QThreadPool))
    widget = LayoutVisualizationWidget(vm)
    qtbot.addWidget(widget)
    widget.resize(600, 300)
    widget.show()
    svg = (
        b'<svg xmlns="http://www.w3.org/2000/svg" width="100" height="50">'
        b'<rect width="100" height="50" fill="red"/><rect x="70" width="30" height="50" fill="blue"/></svg>'
    )
    vm.show_charge_layouts([svg])
    label = widget.pixmap_label
    size = min(label.width() // 2, label.height())
    for ratio in (1, 1.5, 3):
        monkeypatch.setattr(label, "devicePixelRatioF", lambda r=ratio: r)
        with patch.object(label, "setPixmap", wraps=label.setPixmap) as paint:
            QCoreApplication.sendEvent(label, QEvent(QEvent.Type.DevicePixelRatioChange))
        pixmap = paint.call_args.args[0]
        assert pixmap.devicePixelRatio() == ratio
        assert abs(pixmap.height() - size * ratio) <= ratio
        assert abs(pixmap.width() - 2 * size * ratio) <= 2 * ratio
        image = pixmap.toImage()
        assert image.pixelColor(1, image.height() // 2).name() == "#ff0000"
        assert image.pixelColor(image.width() - 2, image.height() // 2).name() == "#0000ff"
