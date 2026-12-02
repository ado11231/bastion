"""Finds what to look up in OSV for Homebrew tools.

OSV does not list Homebrew formulae by name. It lists the source code repos they are
built from, so each formula's new version is looked up as a repo and tag. `brew vulns`
checks the installed version, which tells us whether an update fixes a flaw.
"""

from __future__ import annotations

import json
import re
from typing import Any

from bastion.protect import run_command

TIMEOUT_SECONDS = 5 * 60

# GitHub source downloads carry the tag in the URL, for example
#   https://github.com/sharkdp/bat/archive/refs/tags/v0.27.0.tar.gz
#   https://github.com/owner/repo/archive/v1.2.tar.gz
#   https://github.com/owner/repo/releases/download/v1.2/repo-1.2.tar.gz
GITHUB_REPO = re.compile(r"^https://github\.com/(?P<owner>[^/]+)/(?P<repo>[^/]+?)(?:\.git)?(?:/|$)")
ARCHIVE_TAG = re.compile(r"/archive/(?:refs/tags/)?(?P<tag>.+?)\.(?:tar\.gz|tar\.xz|tar\.bz2|zip)$")
RELEASE_TAG = re.compile(r"/releases/download/(?P<tag>[^/]+)/")


def repo_and_tag(stable: dict[str, Any]) -> tuple[str, str] | None:
    """Read the GitHub repo and tag from a formula's `urls.stable`, or None if not on GitHub."""
    url = stable.get("url", "")
    repo = GITHUB_REPO.match(url)
    if repo is None:
        return None
    tag = stable.get("tag") or next(
        (match["tag"] for pattern in (ARCHIVE_TAG, RELEASE_TAG) if (match := pattern.search(url))),
        None,
    )
    if tag is None:
        return None
    return f"https://github.com/{repo['owner']}/{repo['repo']}", tag


def parse_sources(output: str) -> dict[str, tuple[str, str]]:
    """Read `brew info --json=v2` into formula name to (repo URL, tag) for its newest version."""
    sources = {}
    for formula in json.loads(output).get("formulae", []):
        if found := repo_and_tag(formula.get("urls", {}).get("stable", {})):
            sources[formula["name"]] = found
    return sources


def formula_sources(names: list[str]) -> dict[str, tuple[str, str]]:
    """The repo and tag of each formula's newest version. Formulae not on GitHub are left out."""
    if not names:
        return {}
    result = run_command(["brew", "info", "--json=v2", "--formula", *names], TIMEOUT_SECONDS)
    return parse_sources(result.stdout) if result.ok else {}


def parse_flaws(output: str) -> dict[str, set[str]]:
    """Read `brew vulns --json` into formula name to the IDs of its known flaws."""
    flaws: dict[str, set[str]] = {}
    for finding in json.loads(output).get("findings", []):
        flaws.setdefault(finding["formula"], set()).update(
            vulnerability["id"] for vulnerability in finding.get("vulnerabilities", [])
        )
    return flaws


def installed_flaws(names: list[str]) -> dict[str, set[str]]:
    """The known flaws in the installed version of each formula, by formula name.

    If `brew vulns` cannot run, nothing is reported, so no update is marked as a fix.
    """
    if not names:
        return {}
    result = run_command(["brew", "vulns", "--json", *names], TIMEOUT_SECONDS)
    try:
        return parse_flaws(result.stdout)
    except ValueError:
        return {}
