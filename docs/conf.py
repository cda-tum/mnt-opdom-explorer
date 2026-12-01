"""Sphinx configuration for the Operational Domain Explorer user guide."""

from __future__ import annotations

project = "MNT Operational Domain Explorer"
author = "Chair for Design Automation, Technical University of Munich"

extensions = ["myst_parser"]
exclude_patterns = ["_build"]
html_theme = "furo"
html_title = project
