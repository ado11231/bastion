"""Homebrew apps (casks), such as VS Code and browsers."""

from __future__ import annotations

import json
from pathlib import PurePath

from bastion.models import Outcome, Package, Result, SourceName, Update
from bastion.protect import is_app_open, run_command
from bastion.sources.base import Source, upgrade_with_command
from bastion.sources.brew import (
    LIST_TIMEOUT_SECONDS,
    UPGRADE_TIMEOUT_SECONDS,
    parse_list_versions,
    parse_outdated,
)


def parse_app_names(output: str) -> list[str]:
    """Read the app bundles a cask installs from `brew info --cask --json=v2`.

    An app artifact looks like {"app": ["kitty.app"], "target": "/Applications/kitty.app"}.
    The target is the name it ends up with, so it wins when present.
    """
    names = []
    for cask in json.loads(output).get("casks", []):
        for artifact in cask.get("artifacts", []):
            if "app" not in artifact:
                continue
            if target := artifact.get("target"):
                names.append(PurePath(target).name)
            else:
                names.extend(item for item in artifact["app"] if isinstance(item, str))
    return names


class CaskSource(Source):
    """Apps installed with Homebrew."""

    name = SourceName.CASK
    program = "brew"

    def installed(self) -> list[Package]:
        result = run_command(["brew", "list", "--cask", "--versions"], LIST_TIMEOUT_SECONDS)
        return parse_list_versions(result.stdout, self.name)

    def outdated(self) -> list[Update]:
        # --greedy includes apps that also update themselves, such as VS Code.
        arguments = ["brew", "outdated", "--cask", "--greedy", "--json=v2"]
        result = run_command(arguments, LIST_TIMEOUT_SECONDS)
        return parse_outdated(result.stdout, "casks", self.name)

    def app_names(self, cask: str) -> list[str]:
        """The app bundles this cask installs. Fonts and command line casks have none."""
        arguments = ["brew", "info", "--cask", "--json=v2", cask]
        return parse_app_names(run_command(arguments, LIST_TIMEOUT_SECONDS).stdout)

    def upgrade(self, update: Update) -> Result:
        # Updating an open app would close it, so it waits for a run when it is closed.
        for app in self.app_names(update.package.name):
            if is_app_open(app):
                return Result(update, Outcome.SKIPPED, f"{app} is open")
        arguments = ["brew", "upgrade", "--cask", update.package.name]
        return upgrade_with_command(update, arguments, UPGRADE_TIMEOUT_SECONDS)
