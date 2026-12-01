"""Utility module for accessing package metadata from pyproject.toml."""

from __future__ import annotations

from email.utils import getaddresses
from importlib.metadata import metadata
from typing import TYPE_CHECKING, TypedDict, cast

if TYPE_CHECKING:
    from email.message import Message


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

    # Get project URLs
    repository = ""
    homepage = ""
    issues = ""

    project_urls = meta.get_all("Project-URL") or []
    for url_entry in project_urls:
        if ", " in url_entry:
            label, url = url_entry.split(", ", 1)
            if label == "Repository":
                repository = url
            elif label == "Homepage":
                homepage = url
            elif label == "Issues":
                issues = url

    # Get license information
    license_name = meta.get("License-Expression", "MIT")
    license_url = f"{repository}/blob/main/LICENSE.md" if repository else ""

    return {
        "name": meta.get("Name", "mnt-ode"),
        "version": meta["Version"],
        "description": meta.get("Summary", "Explore Operational Domains of SiDB logic gates"),
        "authors": authors,
        "repository": repository,
        "homepage": homepage,
        "issues": issues,
        "license": license_name,
        "license_url": license_url,
    }


def get_app_display_name() -> str:
    """Gets the application display name.

    Returns:
        The human-readable application name.
    """
    return "MNT Operational Domain Explorer"


def get_organization_name() -> str:
    """Gets the organization name.

    Returns:
        The organization name.
    """
    return "Chair for Design Automation, Technical University of Munich (TUM), Germany"


def get_organization_domain() -> str:
    """Gets the organization domain.

    Returns:
        The organization domain.
    """
    return "cda.cit.tum.de"
