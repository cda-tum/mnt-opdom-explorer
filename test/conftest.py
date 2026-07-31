"""Test fixtures for pytest."""

from __future__ import annotations

from pathlib import Path

# `mnt.pyfiction` ships a regular (non-namespace) `mnt/__init__.py`. When that
# package is discovered first on `sys.path`, Python treats `mnt` as a complete
# regular package and never merges in the PEP 420 namespace portion that
# contains our editable-installed `src/mnt/ode`, causing
# `ModuleNotFoundError: No module named 'mnt.ode'` when running plain
# `pytest` against an editable install. Explicitly extend the already-loaded
# `mnt` package's `__path__` so `mnt.ode` remains importable regardless of
# `sys.path` ordering.
import mnt

_SRC_MNT_DIR = str(Path(__file__).resolve().parent.parent / "src" / "mnt")
if _SRC_MNT_DIR not in mnt.__path__:
    mnt.__path__.append(_SRC_MNT_DIR)
