"""macOS system updates. Only reported, never installed, because they need a restart."""

from __future__ import annotations

import platform
import re

from bastion.models import Outcome, Package, Result, SourceName, Update
from bastion.protect import run_command
from bastion.sources.base import Source

# softwareupdate can take a minute or more to reach Apple.
LIST_TIMEOUT_SECONDS = 5 * 60

# softwareupdate prints each update as "Title: Safari, Version: 27.2, Size: ...".
TITLE_LINE = re.compile(r"Title:\s*(?P<title>[^,]+),\s*Version:\s*(?P<version>[^,]+)")


def parse_software_update(output: str) -> list[Update]:
    """Read `softwareupdate --list`. The current version is not printed, so it is left blank."""
    return [
        Update(Package(SourceName.MACOS, match["title"].strip(), ""), match["version"].strip())
        for match in TITLE_LINE.finditer(output)
    ]


class MacosSource(Source):
    name = SourceName.MACOS
    program = "softwareupdate"

    def installed(self) -> list[Package]:
        return [Package(SourceName.MACOS, "macOS", platform.mac_ver()[0])]

    def outdated(self) -> list[Update]:
        output = run_command(["softwareupdate", "--list"], LIST_TIMEOUT_SECONDS).stdout
        return parse_software_update(output)

    def upgrade(self, update: Update) -> Result:
        return Result(update, Outcome.SKIPPED, "macOS updates are only reported")
