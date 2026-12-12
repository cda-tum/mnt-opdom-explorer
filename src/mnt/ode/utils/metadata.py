"""Utility module for accessing package metadata from pyproject.toml."""

from __future__ import annotations

from email.utils import getaddresses
from importlib.metadata import metadata
from typing import TYPE_CHECKING, TypedDict, cast

if TYPE_CHECKING:
    from email.message import Message


APP_DISPLAY_NAME = "MNT Operational Domain Explorer"
ORGANIZATION_NAME = "Chair for Design Automation, Technical University of Munich (TUM), Germany"
ORGANIZATION_DOMAIN = "cda.cit.tum.de"


class PackageMetadata(TypedDict):
    """Application details used by startup and the About dialog."""

    name: str
    version: str
    description: str
    authors: list[dict[str, str]]
    repository: str
    homepage: str
    issues: str
    license: str
    license_url: str


def get_package_metadata() -> PackageMetadata:
    """Retrieves package metadata from the installed package.

    Returns:
        A dictionary containing package metadata including:
        - name: Application name
        - version: Application version
        - description: Short description
        - authors: List of author dictionaries with 'name' and 'email'
        - repository: GitHub repository URL
        - homepage: Project homepage URL
        - issues: Issue tracker URL
        - license: License name
        - license_url: URL to the license file
    """
    # Importlib's metadata adapter inherits Message, which provides get().
    meta = cast("Message", metadata("mnt-ode"))

    authors = [
        {"name": name, "email": email}
        for name, email in getaddresses(meta.get_all("Author-Email") or [])
        if name and email
    ]

    urls = dict(entry.split(", ", 1) for entry in meta.get_all("Project-URL", []) if ", " in entry)
    repository = urls.get("Repository", "")
    license_name = meta.get("License-Expression", "MIT")
    license_url = f"{repository}/blob/main/LICENSE.md" if repository else ""

    return {
        "name": meta.get("Name", "mnt-ode"),
        "version": meta["Version"],
        "description": meta.get("Summary", "Explore Operational Domains of SiDB logic gates"),
        "authors": authors,
        "repository": repository,
        "homepage": urls.get("Homepage", ""),
        "issues": urls.get("Issues", ""),
        "license": license_name,
        "license_url": license_url,
    }
