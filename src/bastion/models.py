"""Shapes shared by every part of Bastion: Package, Update and Result."""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum


class SourceName(StrEnum):
    """Where a package comes from."""

    BREW = "brew"  # Homebrew tools (formulae)
    CASK = "cask"  # Homebrew apps
    MAS = "mas"  # App Store
    NPM = "npm"
    PIPX = "pipx"
    MACOS = "macos"  # reported only, never installed


@dataclass(frozen=True, slots=True)
class Package:
    """One installed package at its current version."""

    source: SourceName
    name: str
    version: str

    @property
    def key(self) -> str:
        """Source and name together, such as `brew:node`, so equal names never mix."""
        return f"{self.source}:{self.name}"


@dataclass(frozen=True, slots=True)
class Update:
    """A package that has a newer version available."""

    package: Package
    latest: str

    @property
    def key(self) -> str:
        return self.package.key

    @property
    def current(self) -> str:
        return self.package.version


class Verdict(StrEnum):
    """What the security check says about one update."""

    CLEAR = "clear"
    FIXES_FLAW = "fixes_flaw"
    HELD_BACK = "held_back"
    HARMFUL = "harmful"
    NO_RATING = "no_rating"
    UNCHECKED = "unchecked"

    @property
    def installs(self) -> bool:
        """Whether the update may be installed without an override."""
        return self not in (Verdict.HELD_BACK, Verdict.HARMFUL)


class Outcome(StrEnum):
    """What happened to one update during a run."""

    UPDATED = "updated"
    HELD_BACK = "held_back"
    SKIPPED = "skipped"
    FAILED = "failed"


@dataclass(frozen=True, slots=True)
class Result:
    """The outcome of one update, with the reason and any flaw IDs behind it."""

    update: Update
    outcome: Outcome
    reason: str = ""
    flaws: tuple[str, ...] = ()
