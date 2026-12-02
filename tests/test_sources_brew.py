from pathlib import Path

import pytest

from bastion.models import Outcome, Package, SourceName, Update
from bastion.protect import CommandResult, CommandTimedOut
from bastion.sources import base, cask
from bastion.sources.base import upgrade_with_command
from bastion.sources.brew import parse_list_versions, parse_outdated
from bastion.sources.cask import CaskSource, parse_app_names

FIXTURES = Path(__file__).parent / "fixtures"
UPDATE = Update(Package(SourceName.BREW, "bat", "0.26.1"), "0.27.0")


def fixture(name: str) -> str:
    return (FIXTURES / name).read_text()


def test_list_versions_takes_the_newest_installed():
    output = "bat 0.26.1\npython@3.13 3.13.8 3.13.9\n\n"
    assert parse_list_versions(output, SourceName.BREW) == [
        Package(SourceName.BREW, "bat", "0.26.1"),
        Package(SourceName.BREW, "python@3.13", "3.13.9"),
    ]


def test_outdated_formulae_skip_pinned():
    updates = parse_outdated(fixture("brew_outdated.json"), "formulae", SourceName.BREW)
    assert [(u.key, u.current, u.latest) for u in updates] == [
        ("brew:bat", "0.26.1", "0.27.0"),
        ("brew:python@3.13", "3.13.9", "3.13.10"),
    ]


def test_outdated_casks():
    updates = parse_outdated(fixture("brew_outdated.json"), "casks", SourceName.CASK)
    assert [(u.key, u.latest) for u in updates] == [("cask:visual-studio-code", "1.106.1")]


def test_cask_app_names_prefer_the_target():
    assert parse_app_names(fixture("brew_info_cask.json")) == [
        "kitty.app",
        "Visual Studio Code.app",
    ]


def fake_command(monkeypatch, outcome):
    """Make the upgrade command return or raise `outcome` instead of running."""

    def run(arguments, timeout):
        if isinstance(outcome, Exception):
            raise outcome
        return outcome

    monkeypatch.setattr(base, "run_command", run)


def test_upgrade_that_works(monkeypatch):
    fake_command(monkeypatch, CommandResult(0, "", ""))
    assert upgrade_with_command(UPDATE, ["brew"], 60).outcome is Outcome.UPDATED


def test_upgrade_that_fails_keeps_the_error(monkeypatch):
    fake_command(monkeypatch, CommandResult(1, "", "==> Downloading\nError: checksum mismatch\n"))
    result = upgrade_with_command(UPDATE, ["brew"], 60)
    assert (result.outcome, result.reason) == (Outcome.FAILED, "Error: checksum mismatch")


@pytest.mark.parametrize(
    "outcome",
    [CommandTimedOut("too slow"), CommandResult(1, "", "sudo: a password is required\n")],
)
def test_frozen_or_password_upgrade_is_skipped(monkeypatch, outcome):
    fake_command(monkeypatch, outcome)
    assert upgrade_with_command(UPDATE, ["brew"], 60).outcome is Outcome.SKIPPED


def test_open_app_is_skipped(monkeypatch):
    source = CaskSource()
    monkeypatch.setattr(source, "app_names", lambda name: ["kitty.app"])
    monkeypatch.setattr(cask, "is_app_open", lambda app: True)
    result = source.upgrade(Update(Package(SourceName.CASK, "kitty", "0.50"), "0.51"))
    assert (result.outcome, result.reason) == (Outcome.SKIPPED, "kitty.app is open")
