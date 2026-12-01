"""Sphinx configuration for the Operational Domain Explorer."""

from __future__ import annotations

project = "MNT Operational Domain Explorer"
author = "Chair for Design Automation, Technical University of Munich"

extensions = ["myst_parser"]
myst_enable_extensions = ["colon_fence"]
myst_heading_anchors = 3
exclude_patterns = ["_build"]
templates_path = ["_templates"]

html_theme = "furo"
html_title = project
html_favicon = "../src/mnt/ode/resources/icons/mnt-app-icon.svg"
html_static_path = ["_static"]
html_css_files = ["custom.css"]
html_theme_options = {
    "light_logo": "mnt_dark.svg",
    "dark_logo": "mnt_light.svg",
    "source_repository": "https://github.com/cda-tum/mnt-opdom-explorer/",
    "source_branch": "main",
    "source_directory": "docs/",
    "navigation_with_keys": True,
}
