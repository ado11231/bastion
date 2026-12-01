"""Where Bastion keeps its files, and how it writes them safely."""

from __future__ import annotations

import os
import tempfile
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True, slots=True)
class Paths:
    """Locations of every file Bastion reads or writes."""

    home: Path
    log: Path

    @classmethod
    def default(cls) -> Paths:
        """The standard macOS locations, or BASTION_HOME if it is set (used by tests)."""
        if override := os.environ.get("BASTION_HOME"):
            home = Path(override)
            return cls(home=home, log=home / "bastion.log")
        return cls(
            home=Path.home() / "Library" / "Application Support" / "bastion",
            log=Path.home() / "Library" / "Logs" / "bastion.log",
        )

    @property
    def config(self) -> Path:
        return self.home / "config.toml"

    @property
    def state(self) -> Path:
        return self.home / "state.json"

    @property
    def packages(self) -> Path:
        return self.home / "packages.json"

    @property
    def lock(self) -> Path:
        return self.home / "bastion.lock"


def atomic_write(path: Path, data: str) -> None:
    """Write to a new copy, then swap it in, so a crash never leaves a half-written file."""
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=path.parent, prefix=f".{path.name}.", suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as file:
            file.write(data)
            file.flush()
            os.fsync(file.fileno())
        os.replace(tmp, path)
    except BaseException:
        Path(tmp).unlink(missing_ok=True)
        raise
