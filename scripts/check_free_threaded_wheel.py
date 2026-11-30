"""Check the installed wheel and report native wheels missing for this interpreter."""

from __future__ import annotations

import compileall
import sys
import tomllib
from importlib.metadata import distribution
from importlib.resources import files
from pathlib import Path
from urllib.parse import urlsplit

from packaging.tags import sys_tags
from packaging.utils import parse_wheel_filename

if __name__ == "__main__":
    assert not sys._is_gil_enabled()  # noqa: SLF001 - Check the interpreter actually under test.
    package = distribution("mnt-ode")
    assert any(ep.name == "mnt-ode" and ep.group == "gui_scripts" for ep in package.entry_points)
    assert files("mnt.ode.resources").joinpath("icons/mnt-app-icon.svg").is_file()
    assert compileall.compile_dir(str(files("mnt.ode")), quiet=1, force=True)
    tags = set(sys_tags())
    lockfile = tomllib.loads(Path("uv.lock").read_text(encoding="utf-8"))
    for dependency in lockfile["package"]:
        if dependency["name"] in {"pyqt6", "mnt-pyfiction"} and not any(
            tags.intersection(parse_wheel_filename(Path(urlsplit(wheel["url"]).path).name)[3])
            for wheel in dependency["wheels"]
        ):
            print(f"{dependency['name']} {dependency['version']}")  # noqa: T201 - Report the missing wheels to Nox.
