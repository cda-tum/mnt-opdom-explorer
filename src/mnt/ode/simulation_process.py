"""Run GIL-holding pyfiction simulations outside the Qt event loop."""

from __future__ import annotations

import json
import logging
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import TYPE_CHECKING, Literal

from PyQt6.QtCore import QObject, QProcess, QProcessEnvironment, pyqtSignal

from mnt.pyfiction import sidb_111_lattice, write_sqd_layout

if TYPE_CHECKING:
    from .models import ApplicationSettingsModel, LayoutModel, SimulationSweepPointType

logger = logging.getLogger(__name__)


class NativeSimulationProcess(QObject):
    """Run one calculation at a time and own its input snapshot and outputs."""

    domain_ready = pyqtSignal(object, arguments=[])  # CSV bytes
    point_ready = pyqtSignal(list, arguments=[])  # one SVG (or None) per input pattern
    progress = pyqtSignal(int, str, arguments=[])
    failed = pyqtSignal(str, arguments=[])

    def __init__(self, parent: QObject | None = None) -> None:
        """Create an idle process controller for a result page."""
        super().__init__(parent)  # ty: ignore[invalid-argument-type] (PyQt6 incorrectly types parent as Self)
        self._process: QProcess | None = None
        self._directory: TemporaryDirectory[str] | None = None
        self._operation: Literal["domain", "point"] = "domain"

    def start_domain(self, layout: LayoutModel, settings: ApplicationSettingsModel) -> None:
        """Calculate the operational domain for the loaded layout."""
        self._start(layout, settings, None)

    def start_point(
        self, layout: LayoutModel, settings: ApplicationSettingsModel, point: SimulationSweepPointType
    ) -> None:
        """Calculate the charge layouts at one point in the domain."""
        self._start(layout, settings, point)

    def _start(
        self, layout: LayoutModel, settings: ApplicationSettingsModel, point: SimulationSweepPointType | None
    ) -> None:
        if self._process is not None:
            msg = "A simulation is already running."
            raise RuntimeError(msg)
        try:
            self._directory = TemporaryDirectory(prefix="mnt-ode-")
            job = Path(self._directory.name)
            # The user may edit or remove the original SQD while viewing its results.
            write_sqd_layout(layout.sidb_layout, str(job / "layout.sqd"))
            (job / "settings.json").write_text(settings.model_dump_json(), encoding="utf-8")
            self._operation = "domain" if point is None else "point"
            if point is not None:
                (job / "point.json").write_text(json.dumps(point), encoding="utf-8")
            orientation = "111" if isinstance(layout.sidb_layout, sidb_111_lattice) else "100"

            process = QProcess(self)
            self._process = process
            process.setWorkingDirectory(str(job))
            process.readyReadStandardOutput.connect(self._read_progress)
            process.errorOccurred.connect(self._process_error)
            process.finished.connect(self._finished)
            executable = sys.executable
            if sys.platform == "win32" and sys.prefix != sys.base_prefix:
                # Like multiprocessing, bypass the venv redirector so kill() reaches the simulation itself.
                environment = QProcessEnvironment.systemEnvironment()
                environment.insert("__PYVENV_LAUNCHER__", executable)
                process.setProcessEnvironment(environment)
                # CPython exposes this Windows venv path at runtime.
                executable = sys._base_executable  # ty: ignore[missing-attribute]  # noqa: SLF001
            process.start(executable, ["-m", "mnt.ode.simulation_worker", self._operation, orientation])
        except Exception as exc:
            logger.exception("Could not start native simulation")
            self.cancel()
            self.failed.emit(str(exc))

    def _read_progress(self) -> None:
        process = self._process
        if process is None or self.sender() is not process:
            return
        while process.canReadLine():
            line = process.readLine().data().decode("utf-8", errors="replace").rstrip()
            tag, _, payload = line.partition(" ")
            percent, _, message = payload.partition(" ")
            if tag == "PROGRESS" and percent.isascii() and percent.isdecimal():
                self.progress.emit(int(percent), message)

    def _process_error(self, error: QProcess.ProcessError) -> None:
        process = self._process
        if process is not None and self.sender() is process and error == QProcess.ProcessError.FailedToStart:
            message = process.errorString()
            self._release()
            self.failed.emit(message)

    def _finished(self, exit_code: int, status: QProcess.ExitStatus) -> None:
        process = self._process
        if process is None or self.sender() is not process or self._directory is None:
            return
        job = Path(self._directory.name)
        if exit_code or status != QProcess.ExitStatus.NormalExit:
            diagnostic = process.readAllStandardError().data().decode("utf-8", errors="replace").strip()
            logger.error("Native simulation exited with code %s: %s", exit_code, diagnostic)
            self._release()
            self.failed.emit(diagnostic.splitlines()[-1] if diagnostic else f"Simulation exited with code {exit_code}.")
            return

        try:
            if self._operation == "domain":
                csv = (job / "domain.csv").read_bytes()
                self._release()
                self.domain_ready.emit(csv)
            else:
                count = int((job / "patterns.json").read_text(encoding="utf-8"))
                paths = (job / f"{i}.svg" for i in range(count))
                patterns = [path.read_bytes() if path.is_file() else None for path in paths]
                self._release()
                self.point_ready.emit(patterns)
        except (OSError, ValueError) as exc:
            self._release()
            self.failed.emit(f"Could not read simulation results: {exc}")

    def cancel(self) -> None:
        """Stop and reap the child before its page or QApplication is destroyed."""
        process, self._process = self._process, None
        if process is not None:
            if process.state() != QProcess.ProcessState.NotRunning:
                process.kill()
                process.waitForFinished(-1)
            process.deleteLater()
        self._release()

    def _release(self) -> None:
        if self._process is not None:
            self._process.deleteLater()
            self._process = None
        if self._directory is not None:
            self._directory.cleanup()
            self._directory = None
