"""Homebrew tools (formulae), plus the Homebrew steps shared with Homebrew apps."""

from __future__ import annotations

import json

from bastion.models import Package, Result, SourceName, Update
from bastion.protect import CommandResult, run_command
from bastion.sources.base import Source, upgrade_with_command

UPGRADE_TIMEOUT_SECONDS = 30 * 60
LIST_TIMEOUT_SECONDS = 5 * 60


def update_homebrew() -> CommandResult:
    """Fetch Homebrew's newest package list. The runner calls this once per run."""
    return run_command(["brew", "update"], timeout=LIST_TIMEOUT_SECONDS)


def cleanup_homebrew() -> CommandResult:
    """Delete old downloads and old versions to free disk space."""
    return run_command(["brew", "cleanup"], timeout=LIST_TIMEOUT_SECONDS)


def parse_list_versions(output: str, source: SourceName) -> list[Package]:
    """Read `brew list --versions`, one "name version [version...]" per line.

    A formula can have more than one version installed. The last one is the newest.
    """
    packages = []
    for line in output.splitlines():
        words = line.split()
        if len(words) >= 2:
            packages.append(Package(source, words[0], words[-1]))
    return packages


def parse_outdated(output: str, kind: str, source: SourceName) -> list[Update]:
    """Read `brew outdated --json=v2`. `kind` is "formulae" or "casks".

    Pinned formulae are left out, because the user told Homebrew to keep them.
    """
    updates = []
    for entry in json.loads(output).get(kind, []):
        if entry.get("pinned"):
            continue
        installed = entry["installed_versions"]
        # Formulae give a list. Some older Homebrew versions give casks a plain string.
        current = installed[-1] if isinstance(installed, list) else installed
        updates.append(Update(Package(source, entry["name"], current), entry["current_version"]))
    return updates


class BrewSource(Source):
    """Terminal tools installed with Homebrew, such as node and git."""

    name = SourceName.BREW
    program = "brew"

    def installed(self) -> list[Package]:
        result = run_command(["brew", "list", "--formula", "--versions"], LIST_TIMEOUT_SECONDS)
        return parse_list_versions(result.stdout, self.name)

    def outdated(self) -> list[Update]:
        arguments = ["brew", "outdated", "--formula", "--json=v2"]
        result = run_command(arguments, LIST_TIMEOUT_SECONDS)
        return parse_outdated(result.stdout, "formulae", self.name)

    def upgrade(self, update: Update) -> Result:
        arguments = ["brew", "upgrade", "--formula", update.package.name]
        return upgrade_with_command(update, arguments, UPGRADE_TIMEOUT_SECONDS)
