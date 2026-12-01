from datetime import date, datetime, time, timedelta

import pytest

from bastion.lock import AlreadyRunning, run_lock
from bastion.models import Package, SourceName, Update, Verdict
from bastion.schedule import is_due, next_due
from bastion.store.config import (
    Config,
    NewPackages,
    Override,
    PackageSettings,
    Schedule,
    Strictness,
    load_config,
    save_config,
)
from bastion.store.paths import atomic_write
from bastion.store.state import MAX_HISTORY, RunRecord, State, load_state, save_state


def at(day: int, hour: int, minute: int = 0, month: int = 11) -> datetime:
    """Return a time on this Mac's local clock, the same clock the schedule uses."""
    return datetime(2026, month, day, hour, minute).astimezone()


# models


def test_package_key_keeps_sources_apart():
    a = Package(SourceName.BREW, "node", "22.1.0")
    b = Package(SourceName.NPM, "node", "22.1.0")
    assert a.key == "brew:node"
    assert a.key != b.key
    assert Update(a, "22.2.0").current == "22.1.0"


def test_only_held_back_and_harmful_block_install():
    assert {v for v in Verdict if not v.installs} == {Verdict.HELD_BACK, Verdict.HARMFUL}


# schedule


def test_never_run_is_due():
    assert next_due(None, Schedule()) is None
    assert is_due(None, Schedule(), now=at(1, 0))


def test_due_next_day_at_set_time():
    schedule = Schedule(every_days=1, at=time(9, 0))
    last = at(10, 9, 5)
    assert next_due(last, schedule) == at(11, 9)
    assert not is_due(last, schedule, now=at(11, 8, 59))
    assert is_due(last, schedule, now=at(11, 9))


def test_missed_run_catches_up_then_moves_along():
    schedule = Schedule(every_days=3, at=time(9, 0))
    last = at(1, 9)
    # The Mac was off on the 4th, so the first check after that runs.
    assert is_due(last, schedule, now=at(6, 14))
    # That late run sets the next one 3 days from its own day.
    assert next_due(at(6, 14), schedule) == at(9, 9)


def test_due_time_stays_on_the_clock_across_dst():
    # US and EU clocks both change between Oct 20 and Nov 5.
    schedule = Schedule(every_days=16, at=time(9, 0))
    due = next_due(at(20, 9, month=10), schedule)
    assert (due.month, due.day, due.hour, due.minute) == (11, 5, 9, 0)
    assert due.utcoffset() == at(5, 9).utcoffset()


# lock


def test_second_run_is_refused_then_allowed(tmp_path):
    path = tmp_path / "bastion.lock"
    with run_lock(path):
        with pytest.raises(AlreadyRunning):
            with run_lock(path):
                pass
    with run_lock(path):  # free again once the first run ended
        pass


# store


def test_atomic_write_leaves_no_temp_files(tmp_path):
    target = tmp_path / "sub" / "f.txt"
    atomic_write(target, "one")
    atomic_write(target, "two")
    assert target.read_text() == "two"
    assert [p.name for p in target.parent.iterdir()] == ["f.txt"]


def test_config_defaults_when_missing(tmp_path):
    config = load_config(tmp_path / "config.toml")
    assert config.enabled and config.strictness is Strictness.HIGH
    assert config.package("brew:new").checked


def test_ask_mode_leaves_new_packages_unchecked():
    assert not Config(new_packages=NewPackages.ASK).package("npm:new").checked


def test_config_round_trip(tmp_path):
    path = tmp_path / "config.toml"
    config = Config(
        enabled=False,
        schedule=Schedule(every_days=3, at=time(7, 30)),
        strictness=Strictness.CRITICAL,
        new_packages=NewPackages.ASK,
        cleanup=False,
        packages={
            "brew:node@22": PackageSettings(version_lock=True),
            "npm:left-pad": PackageSettings(override=Override("1.3.0", date(2026, 12, 31))),
            "pipx:black": PackageSettings(checked=False, always_skip=True),
        },
    )
    save_config(path, config)
    assert load_config(path) == config


def test_state_round_trip_and_history_cap(tmp_path):
    path = tmp_path / "state.json"
    state = State(held_back={"npm:x": {"version": "2.0.0", "reason": "GHSA-1 critical"}})
    for i in range(MAX_HISTORY + 5):
        state.record(
            RunRecord(
                started=at(1, 0) + timedelta(hours=i),
                finished=at(1, 0) + timedelta(hours=i, minutes=5),
                updated=[f"brew:t{i}"],
            )
        )
    save_state(path, state)
    loaded = load_state(path)
    assert len(loaded.history) == MAX_HISTORY
    assert loaded.history[0].updated == [f"brew:t{MAX_HISTORY + 4}"]
    assert loaded.last_finished == loaded.history[0].finished
    assert loaded == state
