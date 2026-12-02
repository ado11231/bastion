"""What every source has in common, so the runner can treat them all alike."""

from __future__ import annotations

import shutil
from abc import ABC, abstractmethod

from bastion.models import Outcome, Package, Result, SourceName, Update
from bastion.protect import CommandTimedOut, run_command


class Source(ABC):
    """One place packages come from, such as Homebrew or npm.

    Each source answers the same three questions: what is installed, what has an
    update, and how to install one update.
    """

    name: SourceName
    program: str  # the command this source needs, such as "brew"

    def unavailable_reason(self) -> str | None:
        """Return why this source cannot be used right now, or None if it can."""
        if shutil.which(self.program) is None:
            return f"{self.program} is not installed"
        return None

    @abstractmethod
    def installed(self) -> list[Package]:
        """Every package this source has installed."""

    @abstractmethod
    def outdated(self) -> list[Update]:
        """Every installed package that has a newer version."""

    @abstractmethod
    def upgrade(self, update: Update) -> Result:
        """Install one update and say how it went."""


def upgrade_with_command(update: Update, arguments: list[str], timeout: float) -> Result:
    """Run an upgrade command and turn what happened into a Result.

    A frozen command or one that asks for a password is skipped rather than failed,
    because it is not the package that is broken and the next run tries again.
    """
    try:
        result = run_command(arguments, timeout=timeout)
    except CommandTimedOut:
        return Result(update, Outcome.SKIPPED, f"stopped after {timeout / 60:.0f} minutes")

    if result.ok:
        return Result(update, Outcome.UPDATED)
    if result.needs_password:
        return Result(update, Outcome.SKIPPED, "asked for a password")
    return Result(update, Outcome.FAILED, last_line(result.stderr) or "failed")


def last_line(text: str) -> str:
    """The last non-empty line of a command's output, which is usually the error."""
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    return lines[-1] if lines else ""
