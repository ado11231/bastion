"""Node packages installed for the whole computer with `npm install -g`."""

from __future__ import annotations

import json

from bastion.models import Package, Result, SourceName, Update
from bastion.protect import run_command
from bastion.sources.base import Source, upgrade_with_command

UPGRADE_TIMEOUT_SECONDS = 10 * 60
LIST_TIMEOUT_SECONDS = 2 * 60


def read_json(output: str) -> dict:
    """Read npm's JSON output. npm reports its own errors as {"error": {...}}, so raise those."""
    data = json.loads(output or "{}")
    if isinstance(data.get("error"), dict):
        raise RuntimeError(data["error"].get("summary", "npm failed"))
    return data


def parse_installed(output: str) -> list[Package]:
    """Read `npm ls -g --json --depth=0`."""
    dependencies = read_json(output).get("dependencies", {})
    return [
        Package(SourceName.NPM, name, details["version"])
        for name, details in dependencies.items()
        if "version" in details
    ]


def parse_outdated(output: str) -> list[Update]:
    """Read `npm outdated -g --json`, which maps each name to its versions.

    An entry with no "current" is not actually installed, so it is left out.
    """
    updates = []
    for name, details in read_json(output).items():
        current, latest = details.get("current"), details.get("latest")
        if current and latest and current != latest:
            updates.append(Update(Package(SourceName.NPM, name, current), latest))
    return updates


class NpmSource(Source):
    name = SourceName.NPM
    program = "npm"

    def installed(self) -> list[Package]:
        arguments = ["npm", "ls", "-g", "--json", "--depth=0"]
        return parse_installed(run_command(arguments, LIST_TIMEOUT_SECONDS).stdout)

    def outdated(self) -> list[Update]:
        # npm exits with 1 when anything is outdated, so the output is read either way.
        arguments = ["npm", "outdated", "-g", "--json"]
        return parse_outdated(run_command(arguments, LIST_TIMEOUT_SECONDS).stdout)

    def upgrade(self, update: Update) -> Result:
        # Naming the exact version installs what the security check looked at.
        target = f"{update.package.name}@{update.latest}"
        return upgrade_with_command(
            update, ["npm", "install", "-g", target], UPGRADE_TIMEOUT_SECONDS
        )
