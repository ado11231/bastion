"""Python terminal tools installed with pipx, each in its own environment."""

from __future__ import annotations

import json
import logging

from packaging.version import InvalidVersion, Version

from bastion.models import Package, Result, SourceName, Update
from bastion.protect import run_command
from bastion.sources.base import Source, upgrade_with_command
from bastion.web import fetch_json

UPGRADE_TIMEOUT_SECONDS = 10 * 60
LIST_TIMEOUT_SECONDS = 2 * 60

log = logging.getLogger(__name__)


def parse_installed(output: str) -> list[Package]:
    """Read `pipx list --json`. Each environment names its main package and version."""
    packages = []
    for environment in json.loads(output or "{}").get("venvs", {}).values():
        main_package = environment["metadata"]["main_package"]
        packages.append(
            Package(SourceName.PIPX, main_package["package"], main_package["package_version"])
        )
    return packages


def is_newer(latest: str, current: str) -> bool:
    """Compare two Python versions. Versions that cannot be read are never newer."""
    try:
        return Version(latest) > Version(current)
    except InvalidVersion:
        return False


def latest_on_pypi(name: str) -> str:
    """The newest version PyPI has for a package."""
    return fetch_json(f"https://pypi.org/pypi/{name}/json")["info"]["version"]


class PipxSource(Source):
    name = SourceName.PIPX
    program = "pipx"

    def installed(self) -> list[Package]:
        return parse_installed(run_command(["pipx", "list", "--json"], LIST_TIMEOUT_SECONDS).stdout)

    def outdated(self) -> list[Update]:
        # pipx cannot say what is outdated, so each tool's newest version comes from PyPI.
        updates = []
        for package in self.installed():
            try:
                latest = latest_on_pypi(package.name)
            except (OSError, ValueError, KeyError) as error:
                log.warning("could not look up %s on PyPI: %s", package.name, error)
                continue
            if is_newer(latest, package.version):
                updates.append(Update(package, latest))
        return updates

    def upgrade(self, update: Update) -> Result:
        return upgrade_with_command(
            update, ["pipx", "upgrade", update.package.name], UPGRADE_TIMEOUT_SECONDS
        )
