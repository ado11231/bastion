import json
from datetime import date
from pathlib import Path

import pytest

from bastion.models import Package, SourceName, Update, Verdict
from bastion.security import brew, osv
from bastion.security.check import Check, Flaw, apply_override, check_updates, decide
from bastion.security.ratings import Rating, rating_from_osv
from bastion.store.config import Config, Override, PackageSettings, Strictness

FIXTURES = Path(__file__).parent / "fixtures"
TODAY = date(2026, 12, 2)


def fixture(name: str) -> str:
    return (FIXTURES / name).read_text()


def npm_update(name: str, current: str, latest: str) -> Update:
    return Update(Package(SourceName.NPM, name, current), latest)


# ratings


def test_github_rating_comes_first():
    assert rating_from_osv(json.loads(fixture("osv_flaw_ghsa.json"))) is Rating.HIGH


def test_rating_worked_out_from_cvss_when_missing():
    assert rating_from_osv(json.loads(fixture("osv_flaw_cvss_only.json"))) is Rating.CRITICAL


def test_moderate_means_medium_and_nothing_means_no_rating():
    assert rating_from_osv({"database_specific": {"severity": "MODERATE"}}) is Rating.MEDIUM
    assert rating_from_osv({"id": "X-1"}) is None
    assert rating_from_osv({"severity": [{"type": "CVSS_V3", "score": "garbage"}]}) is None


# homebrew repo and tag


@pytest.mark.parametrize(
    ("url", "expected"),
    [
        (
            "https://github.com/sharkdp/bat/archive/refs/tags/v0.27.0.tar.gz",
            ("https://github.com/sharkdp/bat", "v0.27.0"),
        ),
        (
            "https://github.com/jqlang/jq/releases/download/jq-1.8.1/jq-1.8.1.tar.gz",
            ("https://github.com/jqlang/jq", "jq-1.8.1"),
        ),
        ("https://curl.se/download/curl-8.23.0.tar.bz2", None),
    ],
)
def test_repo_and_tag_from_url(url, expected):
    assert brew.repo_and_tag({"url": url}) == expected


def test_git_url_with_tag():
    stable = {"url": "https://github.com/git/git.git", "tag": "v2.52.0"}
    assert brew.repo_and_tag(stable) == ("https://github.com/git/git", "v2.52.0")


def test_brew_vulns_findings():
    assert brew.parse_flaws(fixture("brew_vulns.json")) == {
        "openssl@3": {"CVE-2026-107494", "CVE-2026-35190"}
    }


# verdicts


@pytest.mark.parametrize(
    ("flaws", "fixes_flaw", "strictness", "expected"),
    [
        ([], False, Strictness.HIGH, Verdict.CLEAR),
        ([], True, Strictness.HIGH, Verdict.FIXES_FLAW),
        ([Flaw("A", Rating.HIGH)], False, Strictness.HIGH, Verdict.HELD_BACK),
        ([Flaw("A", Rating.HIGH)], False, Strictness.CRITICAL, Verdict.CLEAR),
        ([Flaw("A", Rating.CRITICAL)], True, Strictness.CRITICAL, Verdict.HELD_BACK),
        ([Flaw("A", Rating.MEDIUM)], False, Strictness.HIGH, Verdict.CLEAR),
        ([Flaw("A", None)], False, Strictness.HIGH, Verdict.NO_RATING),
        ([Flaw("MAL-2026-1", None)], True, Strictness.CRITICAL, Verdict.HARMFUL),
    ],
)
def test_decide(flaws, fixes_flaw, strictness, expected):
    assert decide(flaws, fixes_flaw, strictness) is expected


def test_override_installs_only_that_version_until_its_end_date():
    update = npm_update("x", "1.0.0", "2.0.0")
    held = Check(update, Verdict.HELD_BACK, (Flaw("GHSA-1", Rating.HIGH),))

    def settings(version, until=None):
        return PackageSettings(override=Override(version, until))

    assert apply_override(held, settings("2.0.0"), TODAY).installs
    assert apply_override(held, settings("2.0.0", date(2026, 12, 2)), TODAY).installs
    assert not apply_override(held, settings("2.0.0", date(2026, 12, 1)), TODAY).installs
    assert not apply_override(held, settings("2.0.1"), TODAY).installs


def test_override_never_applies_to_harmful():
    update = npm_update("x", "1.0.0", "2.0.0")
    harmful = Check(update, Verdict.HARMFUL, (Flaw("MAL-1", None),))
    assert not apply_override(harmful, PackageSettings(override=Override("2.0.0")), TODAY).installs


# the whole check, with saved OSV answers


@pytest.fixture
def fake_osv(monkeypatch):
    """Answer OSV queries from a dict of (name, version) to flaw IDs."""
    known: dict[tuple[str, str], list[str]] = {}
    ratings = {"GHSA-high": Rating.HIGH, "GHSA-low": Rating.LOW}

    def query_batch(queries):
        return [known.get((q["package"]["name"], q["version"]), []) for q in queries]

    def fetch_flaw(flaw_id):
        rating = ratings.get(flaw_id)
        return {"database_specific": {"severity": rating.name}} if rating else {}

    monkeypatch.setattr(osv, "query_batch", query_batch)
    monkeypatch.setattr(osv, "fetch_flaw", fetch_flaw)
    monkeypatch.setattr(brew, "formula_sources", lambda names: {})
    monkeypatch.setattr(brew, "installed_flaws", lambda names: {})
    return known


def test_full_check(fake_osv, monkeypatch):
    fake_osv[("fixed", "1.0.0")] = ["GHSA-low"]
    fake_osv[("flawed", "2.0.0")] = ["GHSA-high"]
    fake_osv[("still", "1.0.0")] = ["GHSA-low"]
    fake_osv[("still", "1.1.0")] = ["GHSA-low"]
    fake_osv[("evil", "6.6.6")] = ["MAL-2026-9"]
    updates = [
        npm_update("plain", "1.0.0", "1.1.0"),
        npm_update("fixed", "1.0.0", "1.1.0"),
        npm_update("flawed", "1.0.0", "2.0.0"),
        npm_update("still", "1.0.0", "1.1.0"),
        npm_update("evil", "6.6.5", "6.6.6"),
        Update(Package(SourceName.BREW, "curl", "8.0"), "8.1"),
        Update(Package(SourceName.CASK, "kitty", "1"), "2"),
    ]
    verdicts = [c.verdict for c in check_updates(updates, Config(), TODAY)]
    assert verdicts == [
        Verdict.CLEAR,
        Verdict.FIXES_FLAW,
        Verdict.HELD_BACK,
        Verdict.CLEAR,  # the low flaw is still there, so nothing was fixed
        Verdict.HARMFUL,
        Verdict.UNCHECKED,  # curl's source is not on GitHub
        Verdict.CLEAR,  # apps are not checked
    ]


def test_osv_down_means_unchecked_but_installed(monkeypatch, fake_osv):
    def down(queries):
        raise OSError("no route to host")

    monkeypatch.setattr(osv, "query_batch", down)
    updates = [npm_update("a", "1", "2"), Update(Package(SourceName.MAS, "Pages", "1"), "2")]
    results = check_updates(updates, Config(), TODAY)
    assert [(c.verdict, c.installs) for c in results] == [
        (Verdict.UNCHECKED, True),
        (Verdict.CLEAR, True),
    ]
    assert results[0].reason == "OSV could not be reached"
