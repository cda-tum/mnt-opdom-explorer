"""Exercise the native 3D renderer and its software-independent plot data."""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
from pathlib import Path

import numpy as np
from PyQt6.QtCore import QCoreApplication, QEvent, Qt
from PyQt6.QtGui import QImage, QOpenGLContext
from PyQt6.QtWidgets import QApplication

from mnt.ode.models import OperationalDomainPlotOptions, SweepDimension
from mnt.ode.services.operational_domain_plotting_service import DomainPlot
from mnt.ode.views.domain_cloud import DomainCloud, coordinate_colors
from mnt.ode.views.domain_plot import DomainSlices
from mnt.ode.views.operational_domain import _supports_opengl, _three_dimensional_plot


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
        widget = _three_dimensional_plot(data)
        if available:
            cloud = widget if isinstance(widget, DomainCloud) else widget.findChild(DomainCloud)
            assert cloud is not None
            cloud.resize(640, 480)
            frame = cloud.grabFramebuffer().convertToFormat(QImage.Format.Format_RGBA8888)
            assert not frame.isNull()
            pixels = np.frombuffer(frame.constBits().asstring(frame.sizeInBytes()), dtype=np.uint8).reshape(-1, 4)
            assert (np.ptp(pixels[:, :3], axis=1) > 60).sum() > 500
            cloud.orbit(30, 10)
            assert frame != cloud.grabFramebuffer().convertToFormat(QImage.Format.Format_RGBA8888)
        else:
            assert isinstance(widget, DomainSlices)
            assert not widget.grab().isNull()
        widget.deleteLater()
        QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)


if __name__ == "__main__":
    _render_twice()
