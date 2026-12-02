"""Reads and writes packages.json: the package list the menu shows.

The menu never asks Homebrew or npm itself. The runner writes this file and the menu
reads it, so the menu opens instantly.
"""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass
from pathlib import Path

from bastion.models import Package, Update
from bastion.store.paths import atomic_write


@dataclass(frozen=True, slots=True)
class PackageRow:
    """One line in the menu's package list."""

    key: str
    source: str
    name: str
    current: str
    latest: str | None = None  # None when it is up to date


def build_rows(installed: list[Package], updates: list[Update]) -> list[PackageRow]:
    """Join what is installed with what has an update, sorted by source then name."""
    latest = {update.key: update.latest for update in updates}
    rows = [
        PackageRow(
            package.key, str(package.source), package.name, package.version, latest.get(package.key)
        )
        for package in installed
    ]
    # Some updates, such as macOS ones, have no matching installed package.
    listed = {row.key for row in rows}
    rows += [
        PackageRow(
            update.key,
            str(update.package.source),
            update.package.name,
            update.current,
            update.latest,
        )
        for update in updates
        if update.key not in listed
    ]
    return sorted(rows, key=lambda row: (row.source, row.name.lower()))


def load_packages(path: Path) -> list[PackageRow]:
    """Read packages.json, or an empty list if no run has written it yet."""
    if not path.exists():
        return []
    return [PackageRow(**row) for row in json.loads(path.read_text(encoding="utf-8"))]


def save_packages(path: Path, rows: list[PackageRow]) -> None:
    atomic_write(path, json.dumps([asdict(row) for row in rows], indent=2))
