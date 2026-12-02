"""App Store apps, through the `mas` command."""

from __future__ import annotations

import re

from bastion.models import Outcome, Package, Result, SourceName, Update
from bastion.protect import is_app_open, run_command
from bastion.sources.base import Source, upgrade_with_command

UPGRADE_TIMEOUT_SECONDS = 30 * 60
LIST_TIMEOUT_SECONDS = 2 * 60

# `mas list` prints "497799835  Xcode  (15.0)".
LIST_LINE = re.compile(r"^\s*(\d+)\s+(.+?)\s+\(([^)]+)\)\s*$")
# `mas outdated` prints "497799835  Xcode  (15.0 -> 15.1)".
OUTDATED_LINE = re.compile(r"^\s*(\d+)\s+(.+?)\s+\((\S+)\s*->\s*(\S+)\)\s*$")


def parse_list(output: str) -> dict[str, Package]:
    """Read `mas list` into App Store ID to package."""
    apps = {}
    for line in output.splitlines():
        if match := LIST_LINE.match(line):
            app_id, name, version = match.groups()
            apps[app_id] = Package(SourceName.MAS, name, version)
    return apps


def parse_outdated(output: str) -> dict[str, Update]:
    """Read `mas outdated` into App Store ID to update."""
    updates = {}
    for line in output.splitlines():
        if match := OUTDATED_LINE.match(line):
            app_id, name, current, latest = match.groups()
            updates[app_id] = Update(Package(SourceName.MAS, name, current), latest)
    return updates


class MasSource(Source):
    """Apps from the Mac App Store.

    Packages are named by app name so the menu reads well, but `mas` upgrades by ID,
    so the IDs seen while listing are kept for `upgrade`.
    """

    name = SourceName.MAS
    program = "mas"

    def __init__(self) -> None:
        self.app_ids: dict[str, str] = {}  # app name to App Store ID

    def installed(self) -> list[Package]:
        apps = parse_list(run_command(["mas", "list"], LIST_TIMEOUT_SECONDS).stdout)
        self.app_ids.update({package.name: app_id for app_id, package in apps.items()})
        return list(apps.values())

    def outdated(self) -> list[Update]:
        updates = parse_outdated(run_command(["mas", "outdated"], LIST_TIMEOUT_SECONDS).stdout)
        self.app_ids.update({update.package.name: app_id for app_id, update in updates.items()})
        return list(updates.values())

    def upgrade(self, update: Update) -> Result:
        app_id = self.app_ids.get(update.package.name)
        if app_id is None:
            return Result(update, Outcome.FAILED, "App Store ID not found")
        if is_app_open(update.package.name):
            return Result(update, Outcome.SKIPPED, f"{update.package.name} is open")
        return upgrade_with_command(update, ["mas", "upgrade", app_id], UPGRADE_TIMEOUT_SECONDS)
