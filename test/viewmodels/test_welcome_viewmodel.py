"""Tests for the WelcomeViewModel."""

from __future__ import annotations

import logging
from pathlib import Path
from typing import TYPE_CHECKING, cast

import pytest

from mnt.ode.viewmodels.welcome import WelcomeViewModel

if TYPE_CHECKING:
    from pytestqt.qtbot import QtBot  # type: ignore[import-not-found]


@pytest.fixture
def view_model() -> WelcomeViewModel:
    """Provides a WelcomeViewModel instance for each test.

    Returns:
        A new WelcomeViewModel instance.
    """
    return WelcomeViewModel()


def test_constructor_sets_initial_state(view_model: WelcomeViewModel) -> None:
    """Test the constructor initializes the ViewModel as idle."""
    assert view_model.parent() is None
    assert view_model.is_loading is False


def test_set_loading_state_updates_property_and_emits_signal(view_model: WelcomeViewModel, qtbot: QtBot) -> None:
    """Test setting the loading state updates state and emits the signal payload."""
    with qtbot.waitSignal(view_model.loading_state_changed) as blocker:
        view_model.set_loading_state(loading=True, message="Loading layout...", progress=25)

    assert view_model.is_loading is True
    assert blocker.args == [True, "Loading layout...", 25]


def test_set_loading_state_uses_default_message_when_none(view_model: WelcomeViewModel, qtbot: QtBot) -> None:
    """Test the default loading message is used when no message is provided."""
    with qtbot.waitSignal(view_model.loading_state_changed) as blocker:
        view_model.set_loading_state(loading=True, message=None, progress=None)

    assert blocker.args == [True, "Loading...", None]


def test_reset_loading_state_clears_loading_and_emits_default_signal(
    view_model: WelcomeViewModel, qtbot: QtBot
) -> None:
    """Test resetting the loading state returns the ViewModel to idle."""
    view_model.set_loading_state(loading=True, message="Already loading", progress=90)

    with qtbot.waitSignal(view_model.loading_state_changed) as blocker:
        view_model.reset_loading_state()

    assert view_model.is_loading is False
    assert blocker.args == [False, "Loading...", None]


def test_select_file_emits_loading_then_file_selected_for_valid_sqd_path(
    view_model: WelcomeViewModel, qtbot: QtBot, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Test selecting a valid SQD file enters loading state and emits both signals."""
    file_path = "layouts/example.sqd"
    events: list[tuple[str, object]] = []

    def record_loading(loading: object, message: str, progress: object) -> None:
        events.append(("loading", (cast("bool", loading), message, progress)))

    def record_file_selected(selected_file_path: str) -> None:
        events.append(("file_selected", selected_file_path))

    view_model.loading_state_changed.connect(record_loading)
    view_model.file_selected.connect(record_file_selected)

    def fake_exists(path: Path) -> bool:
        return path == Path(file_path)

    monkeypatch.setattr(Path, "exists", fake_exists)

    with (
        qtbot.waitSignal(view_model.loading_state_changed) as loading_blocker,
        qtbot.waitSignal(view_model.file_selected) as file_blocker,
    ):
        view_model.select_file(file_path)

    assert view_model.is_loading is True
    assert loading_blocker.args == [True, "Processing example.sqd...", None]
    assert file_blocker.args == [file_path]
    assert events == [
        ("loading", (True, "Processing example.sqd...", None)),
        ("file_selected", file_path),
    ]


@pytest.mark.parametrize(
    ("file_path", "expected_log"),
    [
        pytest.param("missing-layout.sqd", "File does not exist: missing-layout.sqd", id="missing-file"),
        pytest.param(
            "layouts/not-a-layout.txt",
            "Invalid file extension: layouts/not-a-layout.txt. Expected .sqd",
            id="invalid-extension",
        ),
    ],
)
def test_select_file_rejects_invalid_paths_without_emitting_signals(
    view_model: WelcomeViewModel,
    file_path: str,
    expected_log: str,
    caplog: pytest.LogCaptureFixture,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Test invalid file selections are ignored without emitting any signals."""
    loading_events: list[tuple[bool, str, object]] = []
    selected_files: list[str] = []

    def record_loading(loading: object, message: str, progress: object) -> None:
        loading_events.append((cast("bool", loading), message, progress))

    def record_file_selected(selected_file_path: str) -> None:
        selected_files.append(selected_file_path)

    view_model.loading_state_changed.connect(record_loading)
    view_model.file_selected.connect(record_file_selected)

    def fake_exists(path: Path) -> bool:
        return path.name != "missing-layout.sqd"

    monkeypatch.setattr(Path, "exists", fake_exists)
    caplog.set_level(logging.INFO)
    view_model.select_file(file_path)

    assert view_model.is_loading is False
    assert loading_events == []
    assert selected_files == []
    assert expected_log in caplog.text


def test_select_file_ignores_selection_while_loading(
    view_model: WelcomeViewModel, caplog: pytest.LogCaptureFixture
) -> None:
    """Test file selection is ignored while a file is already being processed."""
    loading_events: list[tuple[bool, str, object]] = []
    selected_files: list[str] = []

    def record_loading(loading: object, message: str, progress: object) -> None:
        loading_events.append((cast("bool", loading), message, progress))

    def record_file_selected(selected_file_path: str) -> None:
        selected_files.append(selected_file_path)

    view_model.loading_state_changed.connect(record_loading)
    view_model.file_selected.connect(record_file_selected)
    view_model.set_loading_state(loading=True, message="Busy", progress=10)

    caplog.set_level(logging.INFO)
    view_model.select_file("layouts/example.sqd")

    assert view_model.is_loading is True
    assert loading_events == [(True, "Busy", 10)]
    assert selected_files == []
    assert "File selection prevented: A file is already being processed." in caplog.text
