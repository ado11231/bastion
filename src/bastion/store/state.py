"""Reads and writes state.json: the last finished run, held back updates and past runs."""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any

from bastion.store.paths import atomic_write

MAX_HISTORY = 100


@dataclass(slots=True)
class RunRecord:
    """A summary of one finished run. Each list holds package keys."""

    started: datetime
    finished: datetime
    updated: list[str] = field(default_factory=list)
    held_back: list[str] = field(default_factory=list)
    skipped: list[str] = field(default_factory=list)
    failed: list[str] = field(default_factory=list)

    def to_json(self) -> dict[str, Any]:
        return {
            **asdict(self),
            "started": self.started.isoformat(),
            "finished": self.finished.isoformat(),
        }

    @classmethod
    def from_json(cls, data: dict[str, Any]) -> RunRecord:
        return cls(
            started=datetime.fromisoformat(data["started"]),
            finished=datetime.fromisoformat(data["finished"]),
            updated=data.get("updated", []),
            held_back=data.get("held_back", []),
            skipped=data.get("skipped", []),
            failed=data.get("failed", []),
        )


@dataclass(slots=True)
class State:
    last_finished: datetime | None = None
    # Package key to the held back version and why, e.g.
    # {"npm:x": {"version": "2.0.0", "reason": "GHSA-xxxx critical"}}
    held_back: dict[str, dict[str, str]] = field(default_factory=dict)
    history: list[RunRecord] = field(default_factory=list)  # newest first

    def record(self, run: RunRecord) -> None:
        """Add a finished run. Runs that stop early are never recorded, so they don't count."""
        self.last_finished = run.finished
        self.history.insert(0, run)
        del self.history[MAX_HISTORY:]


def load_state(path: Path) -> State:
    """Read state.json, or return an empty state if it does not exist yet."""
    if not path.exists():
        return State()

    data = json.loads(path.read_text(encoding="utf-8"))
    last_finished = data.get("last_finished")
    return State(
        last_finished=datetime.fromisoformat(last_finished) if last_finished else None,
        held_back=data.get("held_back", {}),
        history=[RunRecord.from_json(run) for run in data.get("history", [])],
    )


def save_state(path: Path, state: State) -> None:
    data = {
        "last_finished": state.last_finished.isoformat() if state.last_finished else None,
        "held_back": state.held_back,
        "history": [run.to_json() for run in state.history],
    }
    atomic_write(path, json.dumps(data, indent=2))
