"""Selection state and worker scheduling for the layout preview."""

from __future__ import annotations

from collections import OrderedDict
from typing import TYPE_CHECKING

from PyQt6.QtCore import QObject, QThreadPool, pyqtSignal, pyqtSlot

from ..models import InputSignalEncoding
from ..tasks import GenerateLayoutPreviewTask

if TYPE_CHECKING:
    from ..models import LayoutModel
    from ..services import LayoutVisualizationService

# QSlider and the native BDL iterator's subscript both use a signed C++ int.
MAX_INPUT_INDEX = 2**31 - 1
_CACHE_SIZE = 8


class LayoutPreviewViewModel(QObject):
    """Keep at most one render in flight and publish only the current selection."""

    selection_changed = pyqtSignal(int, object, object, str, arguments=[])  # index, count, SVG, display message
    layout_prepared = pyqtSignal(str, arguments=[])  # empty on success, error if input enumeration failed

    def __init__(self, service: LayoutVisualizationService, pool: QThreadPool, parent: QObject | None = None) -> None:
        """Start with an empty distance-encoded layout."""
        super().__init__(parent)  # ty: ignore[invalid-argument-type] (PyQt6 incorrectly types parent as Self)
        self._service = service
        self._pool = pool
        self._encoding = InputSignalEncoding.DISTANCE
        self._layout: LayoutModel | None = None
        self._count = 0
        self._charge_layouts: list[bytes | None] | None = None
        self._index = 0
        self._active: GenerateLayoutPreviewTask | None = None
        self._cache: OrderedDict[tuple[InputSignalEncoding, int], tuple[bytes | None, str]] = OrderedDict()

    def set_layout(self, layout: LayoutModel | None) -> None:
        """Retire the old selection and request the new layout's first pattern."""
        self._layout = layout
        self._cache.clear()
        self._count = 0
        self.show_normal_layouts()

    def set_encoding(self, encoding: InputSignalEncoding) -> None:
        """Keep the selected input when switching encoding."""
        if self._encoding != encoding:
            self._encoding = encoding
            self.select(self._index)

    def show_charge_layouts(self, layouts: list[bytes | None]) -> None:
        """Show the calculated charge distributions in input-pattern order."""
        self._charge_layouts = layouts
        self.select(0)

    def show_normal_layouts(self) -> None:
        """Restore the active input encoding."""
        self._charge_layouts = None
        self.select(0)

    def select(self, index: int) -> None:
        """Publish the requested pattern, scheduling a render on a cache miss."""
        count = self._count if self._charge_layouts is None else len(self._charge_layouts)
        self._index = max(0, min(index, count - 1, MAX_INPUT_INDEX))
        key = (self._encoding, self._index)
        if self._charge_layouts is not None:
            svg = self._charge_layouts[self._index] if count else None
            self.selection_changed.emit(self._index, count, svg, "" if svg else "No charge preview for this input.")
        elif self._layout is None:
            self.selection_changed.emit(0, 0, None, "")
        elif key in self._cache:
            self._cache.move_to_end(key)
            svg, message = self._cache[key]
            self.selection_changed.emit(self._index, count, svg, message)
        else:
            self.selection_changed.emit(self._index, count, None, "Preparing preview...")
            if self._active is None:
                task = GenerateLayoutPreviewTask(self._service, self._layout, self._encoding, self._index)
                task.signals.finished.connect(self._finished)
                self._active = task
                self._pool.start(task)

    @pyqtSlot(object, object, str)
    def _finished(self, count: int, svg: bytes | None, error: str) -> None:
        task = self._active
        if task is None or self.sender() is not task.signals:
            return
        self._active = None
        if self._layout is None:
            return
        first_preview = task.layout is self._layout and self._count == 0
        if task.layout is self._layout:
            if first_preview and not count:
                self.layout_prepared.emit(error or "No previews available.")
                return
            self._count = count or self._count
            key = (task.encoding, task.index)
            message = "" if svg else error or "Preview unavailable for this input."
            self._cache[key] = (svg, message)
            if len(self._cache) > _CACHE_SIZE:
                self._cache.popitem(last=False)
        self.select(self._index)
        if first_preview:
            self.layout_prepared.emit("")
