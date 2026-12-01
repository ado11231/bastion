"""Reads and writes config.toml: everything the menu changes and the runner reads."""

from __future__ import annotations

import tomllib
from dataclasses import asdict, dataclass, field
from datetime import date, time
from enum import StrEnum
from pathlib import Path
from typing import Any

import tomli_w

from bastion.store.paths import atomic_write


class Strictness(StrEnum):
    """How serious a flaw must be before an update is held back."""

    CRITICAL = "critical"  # hold back Critical only
    HIGH = "high"  # hold back Critical and High


class NewPackages(StrEnum):
    """What happens to a package Bastion has not seen before."""

    INCLUDE = "include"  # checked and updated from then on
    ASK = "ask"  # shown as new and left unchecked


@dataclass(slots=True)
class Override:
    """Permission to install a held back version anyway."""

    version: str
    until: date | None = None


@dataclass(slots=True)
class PackageSettings:
    checked: bool = True
    version_lock: bool = False
    always_skip: bool = False
    override: Override | None = None


@dataclass(slots=True)
class Schedule:
    every_days: int = 1
    at: time = time(9, 0)


@dataclass(slots=True)
class Config:
    enabled: bool = True
    schedule: Schedule = field(default_factory=Schedule)
    strictness: Strictness = Strictness.HIGH
    new_packages: NewPackages = NewPackages.INCLUDE
    cleanup: bool = True
    packages: dict[str, PackageSettings] = field(default_factory=dict)

    def package(self, key: str) -> PackageSettings:
        """Return one package's settings. Unknown packages follow `new_packages`."""
        if key in self.packages:
            return self.packages[key]
        return PackageSettings(checked=self.new_packages is NewPackages.INCLUDE)


def load_config(path: Path) -> Config:
    """Read config.toml, or return the defaults if it does not exist yet."""
    if not path.exists():
        return Config()

    raw = tomllib.loads(path.read_text(encoding="utf-8"))
    schedule = raw.get("schedule", {})
    packages = {}
    for key, settings in raw.get("packages", {}).items():
        override = settings.get("override")
        packages[key] = PackageSettings(
            checked=settings.get("checked", True),
            version_lock=settings.get("version_lock", False),
            always_skip=settings.get("always_skip", False),
            override=Override(override["version"], override.get("until")) if override else None,
        )

    return Config(
        enabled=raw.get("enabled", True),
        schedule=Schedule(
            every_days=max(1, int(schedule.get("every_days", 1))),
            at=schedule.get("at", time(9, 0)),
        ),
        strictness=Strictness(raw.get("strictness", Strictness.HIGH)),
        new_packages=NewPackages(raw.get("new_packages", NewPackages.INCLUDE)),
        cleanup=raw.get("cleanup", True),
        packages=packages,
    )


def _drop_none(value: Any) -> Any:
    """Remove None values from nested dicts, since TOML has no null."""
    if isinstance(value, dict):
        return {key: _drop_none(item) for key, item in value.items() if item is not None}
    return value


def save_config(path: Path, config: Config) -> None:
    data = _drop_none(asdict(config))
    data["strictness"] = str(config.strictness)
    data["new_packages"] = str(config.new_packages)
    atomic_write(path, tomli_w.dumps(data))
