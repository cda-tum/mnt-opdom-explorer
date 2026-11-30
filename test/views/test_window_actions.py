"""Desktop actions and file picker behavior at the Qt boundary."""

from __future__ import annotations

from typing import TYPE_CHECKING
from unittest.mock import patch

from PyQt6.QtCore import QEvent, QMimeData, QPoint, QPointF, Qt, QUrl
from PyQt6.QtGui import QDesktopServices, QDragEnterEvent, QDragLeaveEvent, QDropEvent, QKeyEvent
from PyQt6.QtWidgets import QApplication, QFileDialog, QMessageBox

from mnt.ode.container import ServiceContainer
from mnt.ode.utils.metadata import get_package_metadata
from mnt.ode.viewmodels.welcome import WelcomeViewModel
from mnt.ode.views.main_window import MainWindow
from mnt.ode.views.welcome import Welcome

if TYPE_CHECKING:
    from pathlib import Path

    from pytestqt.qtbot import QtBot


def test_help_menu_opens_project_destinations(qtbot: QtBot) -> None:
    """Open the guide, issue tracker and email composer via the desktop."""
    window = MainWindow(ServiceContainer().create_main_window_viewmodel())
    qtbot.addWidget(window)
    with patch.object(QDesktopServices, "openUrl") as open_url:
        window.help_action.trigger()
        window.report_issue_action.trigger()
        window.email_support_action.trigger()
    guide, tracker, email = (call.args[0] for call in open_url.call_args_list)
    assert guide.toString() == "https://github.com/cda-tum/mnt-opdom-explorer#readme"
    assert tracker.toString() == "https://github.com/cda-tum/mnt-opdom-explorer/issues"
    assert email.scheme() == "mailto"
    assert email.path() == "marcel.walter@tum.de"


def test_about_shows_installed_metadata(qtbot: QtBot) -> None:
    """The About action shows the installed version, authors, license and repository."""
    window = MainWindow(ServiceContainer().create_main_window_viewmodel())
    qtbot.addWidget(window)
    metadata = get_package_metadata()
    with patch.object(QMessageBox, "about") as about:
        window.about_action.trigger()
    parent, title, body = about.call_args.args
    assert parent is window
    assert title.startswith("About ")
    assert (QApplication.applicationVersion() or metadata["version"]) in body
    for author in metadata["authors"]:
        assert author["email"] in body
    assert f'href="{metadata["repository"]}"' in body
    assert metadata["license"] in body


def test_escape_closes_window(qtbot: QtBot) -> None:
    """An ordinary key leaves the window open and Escape closes it."""
    window = MainWindow(ServiceContainer().create_main_window_viewmodel())
    qtbot.addWidget(window)
    window.show()
    QApplication.sendEvent(window, QKeyEvent(QEvent.Type.KeyPress, Qt.Key.Key_A, Qt.KeyboardModifier.NoModifier))
    assert window.isVisible()
    QApplication.sendEvent(window, QKeyEvent(QEvent.Type.KeyPress, Qt.Key.Key_Escape, Qt.KeyboardModifier.NoModifier))
    assert not window.isVisible()


def test_picker_blocks_reentry_while_showing_progress(qtbot: QtBot) -> None:
    """A load in progress disables the picker until the view model resets."""
    vm = WelcomeViewModel()
    view = Welcome(vm)
    qtbot.addWidget(view)
    view.show()
    vm.set_loading_state(loading=True, message="Reading layout", progress=35)
    assert view.loading_label.text() == "Reading layout"
    assert view.progress_bar.value() == 35
    assert not view.browse_button.isEnabled()
    assert not view.acceptDrops()
    with patch.object(QFileDialog, "getOpenFileName", return_value=("", "")) as picker:
        view.open_file_dialog()
        picker.assert_not_called()
        vm.reset_loading_state()
        assert view.browse_button.isEnabled()
        assert view.acceptDrops()
        assert not view.progress_bar.isVisible()
        with qtbot.assertNotEmitted(vm.file_selected):
            view.browse_button.click()
        picker.assert_called_once()


def test_cancelled_drag_and_disappearing_file(qtbot: QtBot, tmp_path: Path) -> None:
    """Leaving the drop target or losing the source file clears drag feedback."""
    vm = WelcomeViewModel()
    view = Welcome(vm)
    qtbot.addWidget(view)
    view.show()
    layout = tmp_path / "layout.sqd"
    layout.touch()
    data = QMimeData()
    data.setUrls([QUrl.fromLocalFile(str(layout))])
    action = Qt.DropAction.CopyAction
    button = Qt.MouseButton.LeftButton
    modifiers = Qt.KeyboardModifier.NoModifier

    def enter() -> QDragEnterEvent:
        event = QDragEnterEvent(QPoint(10, 10), action, data, button, modifiers)
        QApplication.sendEvent(view, event)
        return event

    assert enter().isAccepted()
    QApplication.sendEvent(view, QDragLeaveEvent())
    assert view.drop_area_frame.objectName() == "dropAreaFrame"
    assert enter().isAccepted()
    layout.unlink()
    drop = QDropEvent(QPointF(10, 10), action, data, button, modifiers)
    with qtbot.assertNotEmitted(vm.file_selected):
        QApplication.sendEvent(view, drop)
    assert not drop.isAccepted()
    assert view.drop_area_frame.objectName() == "dropAreaFrame"
    assert not enter().isAccepted()
