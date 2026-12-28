"""Exercise the native 3D renderer and its software-independent plot data."""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
from pathlib import Path
from typing import TYPE_CHECKING
from unittest.mock import patch

import numpy as np
import pyqtgraph.opengl as gl
import pytest
from PyQt6.QtCore import QCoreApplication, QEvent, Qt
from PyQt6.QtGui import QImage, QOpenGLContext
from PyQt6.QtWidgets import QApplication

from mnt.ode.models import OperationalDomainPlotOptions, SweepDimension
from mnt.ode.services.operational_domain_plotting_service import DomainPlot, PlottingError
from mnt.ode.views.domain_cloud import DomainCloud, coordinate_colors
from mnt.ode.views.domain_plot import Palette
from mnt.ode.views.operational_domain import _supports_opengl, _three_dimensional_plot

if TYPE_CHECKING:
    from pytestqt.qtbot import QtBot


@pytest.mark.parametrize(("passed_size", "failed_size", "count"), [(0, 2, 1), (4, 0, 2), (0, 0, 0)])
def test_cloud_marker_sizes(qtbot: QtBot, passed_size: int, failed_size: int, count: int) -> None:
    """Only upload visible samples to the temperature cloud."""
    options = OperationalDomainPlotOptions(
        z_param=SweepDimension.MU_MINUS, operational_marker_size=passed_size, non_operational_marker_size=failed_size
    )
    values = np.array([1.0, 2.0, 3.0])
    data = DomainPlot(options, values, values, np.array([True, True, False]), values, values)
    cloud = DomainCloud(data, Palette(data))
    qtbot.addWidget(cloud)
    assert sum(len(item.pos) for item in cloud.items if isinstance(item, gl.GLScatterPlotItem)) == count


def test_calculate_colors() -> None:
    """The coordinate gradient produces a valid RGB triple per 3D point."""
    colors = coordinate_colors(np.array([1.0, 2.0, 3.0]), np.array([5.0, 5.0, 6.0]), OperationalDomainPlotOptions())
    assert colors.shape == (3, 3)
    assert np.all((colors >= 0) & (colors <= 1))


def test_invalid_gradient_uses_default_endpoints() -> None:
    """One invalid custom color restores both endpoints of the default 3D gradient."""
    colors = coordinate_colors(
        np.array([1.0, 2.0]),
        np.array([2.0, 3.0]),
        OperationalDomainPlotOptions(three_d_color_start="white", three_d_color_end="missing-color"),
    )
    np.testing.assert_allclose(colors, np.array([[128, 26, 153], [255, 0, 0]]) / 255)


def test_context_loss() -> None:
    """Recheck a previously valid shared context before creating the result widget."""
    with (
        patch("mnt.ode.views.operational_domain.QOpenGLContext") as context,
        patch("mnt.ode.views.operational_domain.QOffscreenSurface"),
        patch("OpenGL.platform.GetCurrentContext", return_value=1),
    ):
        shared = context.globalShareContext.return_value
        shared.format.return_value.version.return_value = (3, 0)
        shared.isValid.side_effect = [True, False]
        assert _supports_opengl(shared)
        assert not _supports_opengl(shared)


def test_native_rendering() -> None:
    """Exercise the installed wheel in a separate Qt session with shared graphics contexts."""
    env = os.environ.copy()
    command = [sys.executable, "-I", str(Path(__file__).resolve())]
    # The ordinary pytest session uses Qt's offscreen plugin. Use the runner's
    # native platform here, including Mesa on a virtual X display on Linux.
    if sys.platform == "linux" and (xvfb := shutil.which("xvfb-run")):
        command = [xvfb, "-a", *command]
        env["QT_QPA_PLATFORM"] = "xcb"
        env["LIBGL_ALWAYS_SOFTWARE"] = "1"
    elif sys.platform in {"win32", "darwin"}:
        env.pop("QT_QPA_PLATFORM", None)
    subprocess.run(command, check=True, env=env, timeout=60)  # noqa: S603 - Fixed test module in an isolated interpreter.
    if sys.platform == "win32":
        # Reproduce the Qt software driver used by headless Windows runners.
        env["QT_OPENGL"] = "software"
        subprocess.run(command, check=True, env=env, timeout=60)  # noqa: S603 - Same isolated interpreter.


def _render_twice() -> None:
    QApplication.setAttribute(Qt.ApplicationAttribute.AA_ShareOpenGLContexts)
    app = QApplication([])
    context = QOpenGLContext.globalShareContext()
    available = context is not None and _supports_opengl(context)
    if os.environ.get("CI") and app.platformName() == "xcb":
        assert available, "The virtual X display must provide a Mesa OpenGL context"
    print(app.platformName(), context.format().version() if context is not None else None, available, flush=True)
    options = OperationalDomainPlotOptions(z_param=SweepDimension.MU_MINUS)
    x, y, z = np.meshgrid(np.linspace(1.0, 9.0, 12), np.linspace(1.0, 8.0, 12), np.linspace(-0.4, -0.2, 12))
    x, y, z = x.ravel(), y.ravel(), z.ravel()
    for temperatures in (None, y * 2):
        data = DomainPlot(options, x, y, x > 4, z, temperatures)
        if not available:
            with pytest.raises(PlottingError, match="OpenGL"):
                _three_dimensional_plot(data)
            continue
        widget = _three_dimensional_plot(data)
        cloud = widget if isinstance(widget, DomainCloud) else widget.findChild(DomainCloud)
        assert cloud is not None
        cloud.resize(640, 480)
        frame = cloud.grabFramebuffer().convertToFormat(QImage.Format.Format_RGBA8888)
        assert not frame.isNull()
        pixels = np.frombuffer(frame.constBits().asstring(frame.sizeInBytes()), dtype=np.uint8).reshape(-1, 4)
        assert (np.ptp(pixels[:, :3], axis=1) > 60).sum() > 500
        cloud.orbit(30, 10)
        assert frame != cloud.grabFramebuffer().convertToFormat(QImage.Format.Format_RGBA8888)
        widget.deleteLater()
        QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)


if __name__ == "__main__":
    _render_twice()
