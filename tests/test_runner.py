from datetime import datetime

import pytest

from bastion import runner
from bastion.lock import run_lock
from bastion.models import Outcome, Package, Result, SourceName, Update, Verdict
from bastion.notify import summarize
from bastion.protect import CommandResult
from bastion.security.check import Check, Flaw
from bastion.security.ratings import Rating
from bastion.sources.base import Source
from bastion.store.config import Config, PackageSettings, save_config
from bastion.store.packages import load_packages
from bastion.store.paths import Paths
from bastion.store.state import load_state


class FakeSource(Source):
    """A source that reports fixed updates and records what it was asked to install."""

    program = "true"

    def __init__(self, name: SourceName, updates: list[Update], fails: bool = False):
        self.name = name
        self.updates = updates
        self.fails = fails
        self.upgraded: list[str] = []

    def installed(self) -> list[Package]:
        return [update.package for update in self.updates]

    def outdated(self) -> list[Update]:
        if self.fails:
            raise RuntimeError("tool crashed")
        return self.updates

    def upgrade(self, update: Update) -> Result:
        self.upgraded.append(update.key)
        return Result(update, Outcome.UPDATED)


def update(source: SourceName, name: str, current: str, latest: str) -> Update:
    return Update(Package(source, name, current), latest)


@pytest.fixture
def paths(tmp_path, monkeypatch):
    """Point Bastion at a temporary folder and stop it reaching the outside world."""
    monkeypatch.setattr(runner, "is_online", lambda: True)
    monkeypatch.setattr(runner, "update_homebrew", lambda: CommandResult(0, "", ""))
    monkeypatch.setattr(runner, "cleanup_homebrew", lambda: CommandResult(0, "", ""))
    monkeypatch.setattr(runner, "send_notification", lambda message: None)
    return Paths(home=tmp_path, log=tmp_path / "bastion.log")


@pytest.fixture
def verdicts(monkeypatch):
    """Set the security check's answer per package key. Anything not listed is clear."""
    answers: dict[str, Verdict] = {}

    def check_updates(updates, config):
        checks = []
        for item in updates:
            verdict = answers.get(item.key, Verdict.CLEAR)
            flaws = (Flaw("GHSA-1", Rating.HIGH),) if verdict is Verdict.HELD_BACK else ()
            checks.append(Check(item, verdict, flaws))
        return checks

    monkeypatch.setattr(runner, "check_updates", check_updates)
    return answers


def test_main_version():
    assert runner.main_version("22.11.0") == "22"
    assert runner.main_version("2026.11.16") == "2026"
    assert runner.main_version("1.2-beta_7") == "1"


def test_unchecked_skipped_and_locked_packages_are_not_installed():
    config = Config(
        packages={
            "npm:off": PackageSettings(checked=False),
            "npm:never": PackageSettings(always_skip=True),
            "brew:node": PackageSettings(version_lock=True),
            "brew:git": PackageSettings(version_lock=True),
        }
    )
    updates = [
        update(SourceName.NPM, "off", "1", "2"),
        update(SourceName.NPM, "never", "1", "2"),
        update(SourceName.BREW, "node", "22.11.0", "24.1.0"),
        update(SourceName.BREW, "git", "2.51.0", "2.52.0"),
    ]
    wanted, skipped = runner.choose_updates(updates, config)
    assert [u.key for u in wanted] == ["brew:git"]
    assert [(r.update.key, r.reason) for r in skipped] == [("brew:node", "version lock")]


def test_full_run(paths, verdicts):
    brew = FakeSource(
        SourceName.BREW,
        [
            update(SourceName.BREW, "bat", "0.26.1", "0.27.0"),
            update(SourceName.BREW, "openssl@3", "3.5.9", "3.5.10"),
        ],
    )
    npm = FakeSource(SourceName.NPM, [update(SourceName.NPM, "left-pad", "1.0.0", "2.0.0")])
    macos = FakeSource(SourceName.MACOS, [update(SourceName.MACOS, "macOS 27.2", "", "27.2")])
    broken = FakeSource(SourceName.PIPX, [], fails=True)
    verdicts["brew:openssl@3"] = Verdict.FIXES_FLAW
    verdicts["npm:left-pad"] = Verdict.HELD_BACK

    record = runner.run(paths, sources=[brew, npm, macos, broken])

    # The flaw fix goes first, the held back update and macOS are never installed,
    # and the broken source does not stop the run.
    assert brew.upgraded == ["brew:openssl@3", "brew:bat"]
    assert npm.upgraded == [] and macos.upgraded == []
    assert record.updated == ["brew:openssl@3", "brew:bat"]
    assert record.held_back == ["npm:left-pad"]

    state = load_state(paths.state)
    assert state.last_finished == record.finished
    assert state.held_back == {"npm:left-pad": {"version": "2.0.0", "reason": "GHSA-1 high"}}

    rows = {row.key: row for row in load_packages(paths.packages)}
    assert (rows["brew:bat"].current, rows["brew:bat"].latest) == ("0.27.0", None)
    assert rows["npm:left-pad"].latest == "2.0.0"


def test_run_is_skipped_when_off_not_due_or_already_running(paths, verdicts):
    brew = FakeSource(SourceName.BREW, [update(SourceName.BREW, "bat", "1", "2")])

    save_config(paths.config, Config(enabled=False))
    assert runner.run(paths, sources=[brew]) is None

    save_config(paths.config, Config())
    assert runner.run(paths, sources=[brew]) is not None
    assert runner.run(paths, sources=[brew]) is None  # just ran, so not due
    assert runner.run(paths, force=True, sources=[brew]) is not None  # Update now

    with run_lock(paths.lock):
        assert runner.run(paths, force=True, sources=[brew]) is None


def test_offline_run_is_not_recorded(paths, verdicts, monkeypatch):
    monkeypatch.setattr(runner, "is_online", lambda: False)
    assert runner.run(paths, sources=[]) is None
    assert load_state(paths.state).last_finished is None


def test_summary():
    def result(source, name, outcome):
        return Result(update(source, name, "1", "2"), outcome)

    results = [
        result(SourceName.CASK, "kitty", Outcome.UPDATED),
        result(SourceName.MAS, "Pages", Outcome.UPDATED),
        result(SourceName.BREW, "bat", Outcome.UPDATED),
        result(SourceName.BREW, "node", Outcome.HELD_BACK),
        result(SourceName.NPM, "x", Outcome.SKIPPED),
    ]
    macos = [update(SourceName.MACOS, "macOS 27.2", "", "27.2")]
    assert (
        summarize(results, macos)
        == "2 apps updated, 1 tool updated, node held back, macOS update ready"
    )
    assert summarize([], []) is None


def test_record_sorts_outcomes():
    results = [
        Result(update(SourceName.BREW, "a", "1", "2"), Outcome.FAILED, "boom"),
        Result(update(SourceName.BREW, "b", "1", "2"), Outcome.SKIPPED, "open"),
    ]
    record = runner.record_run(datetime.now().astimezone(), results)
    assert (record.failed, record.skipped) == (["brew:a"], ["brew:b"])
