from pathlib import Path

import pytest

from bastion.models import Outcome, Package, SourceName, Update
from bastion.protect import CommandResult
from bastion.sources import mas, pipx
from bastion.sources.macos import MacosSource, parse_software_update
from bastion.sources.mas import MasSource
from bastion.sources.npm import parse_installed as parse_npm_installed
from bastion.sources.npm import parse_outdated as parse_npm_outdated
from bastion.sources.pipx import PipxSource, is_newer
from bastion.sources.pipx import parse_installed as parse_pipx_installed

FIXTURES = Path(__file__).parent / "fixtures"


def fixture(name: str) -> str:
    return (FIXTURES / name).read_text()


# mas


def test_mas_names_with_spaces_and_ids_are_kept(monkeypatch):
    outputs = {"list": fixture("mas_list.txt"), "outdated": fixture("mas_outdated.txt")}
    monkeypatch.setattr(
        mas, "run_command", lambda args, timeout: CommandResult(0, outputs[args[1]], "")
    )
    source = MasSource()

    installed = source.installed()
    assert Package(SourceName.MAS, "Microsoft Remote Desktop", "10.9.10") in installed

    updates = source.outdated()
    assert [(u.key, u.current, u.latest) for u in updates] == [
        ("mas:Xcode", "16.1", "16.2"),
        ("mas:Keynote", "14.2", "14.3"),
    ]
    assert source.app_ids["Xcode"] == "497799835"


def test_mas_upgrade_without_an_id_fails():
    update = Update(Package(SourceName.MAS, "Pages", "14.0"), "14.1")
    assert MasSource().upgrade(update).outcome is Outcome.FAILED


# npm


def test_npm_installed_includes_scoped_packages():
    names = [package.name for package in parse_npm_installed(fixture("npm_ls.json"))]
    assert names == ["npm", "typescript", "@anthropic-ai/claude-code"]


def test_npm_outdated_skips_packages_that_are_not_installed():
    updates = parse_npm_outdated(fixture("npm_outdated.json"))
    assert [(u.key, u.current, u.latest) for u in updates] == [("npm:typescript", "5.6.3", "5.9.2")]


def test_npm_empty_output_means_nothing_outdated():
    assert parse_npm_outdated("") == []


def test_npm_error_is_raised_not_read_as_a_package():
    output = '{"error": {"code": "ENOENT", "summary": "ENOENT: no such file or directory"}}'
    with pytest.raises(RuntimeError, match="ENOENT"):
        parse_npm_outdated(output)


# pipx


def test_pipx_installed():
    assert parse_pipx_installed(fixture("pipx_list.json")) == [
        Package(SourceName.PIPX, "black", "24.10.0"),
        Package(SourceName.PIPX, "httpie", "3.2.4"),
    ]


def test_pipx_version_compare():
    assert is_newer("26.1.0", "24.10.0")
    assert not is_newer("3.2.4", "3.2.4")
    assert not is_newer("not-a-version", "1.0")


def test_pipx_outdated_asks_pypi_and_skips_failed_lookups(monkeypatch):
    monkeypatch.setattr(
        pipx, "run_command", lambda args, timeout: CommandResult(0, fixture("pipx_list.json"), "")
    )

    def latest(name):
        if name == "httpie":
            raise OSError("PyPI is down")
        return "26.1.0"

    monkeypatch.setattr(pipx, "latest_on_pypi", latest)
    updates = PipxSource().outdated()
    assert [(u.key, u.latest) for u in updates] == [("pipx:black", "26.1.0")]


# macos


def test_macos_updates_are_listed_and_never_installed():
    updates = parse_software_update(fixture("softwareupdate.txt"))
    assert [(u.package.name, u.latest) for u in updates] == [
        ("Safari", "27.2"),
        ("macOS 27.2.1", "27.2.1"),
    ]
    assert MacosSource().upgrade(updates[0]).outcome is Outcome.SKIPPED
