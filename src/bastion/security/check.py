"""Gives every update a verdict: install it, install it first, or hold it back.

Only developer tools are checked (Homebrew tools, npm and pipx). Apps from Homebrew
and the App Store are always clear.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, replace
from datetime import date
from typing import Any

from bastion.models import SourceName, Update, Verdict
from bastion.security import brew, osv
from bastion.security.ratings import Rating, rating_from_osv
from bastion.store.config import Config, PackageSettings, Strictness

log = logging.getLogger(__name__)

# The OSV ecosystem each checked source is listed under. Homebrew tools are looked up
# as GIT repos instead, see security/brew.py.
ECOSYSTEMS = {SourceName.NPM: "npm", SourceName.PIPX: "PyPI"}
CHECKED_SOURCES = {SourceName.BREW, *ECOSYSTEMS}

# A flaw whose ID starts with this marks the package itself as harmful.
HARMFUL_PREFIX = "MAL-"


@dataclass(frozen=True, slots=True)
class Flaw:
    id: str
    rating: Rating | None

    @property
    def harmful(self) -> bool:
        return self.id.startswith(HARMFUL_PREFIX)

    def __str__(self) -> str:
        if self.harmful:
            return f"{self.id} harmful"
        return f"{self.id} {self.rating or 'no rating'}"


@dataclass(frozen=True, slots=True)
class Check:
    """The security check's answer for one update."""

    update: Update
    verdict: Verdict
    flaws: tuple[Flaw, ...] = ()  # known flaws in the new version
    note: str = ""  # why it could not be checked, when it could not
    overridden: bool = False  # held back, but the user chose to install it anyway

    @property
    def installs(self) -> bool:
        return self.verdict.installs or self.overridden

    @property
    def reason(self) -> str:
        return self.note or ", ".join(str(flaw) for flaw in self.flaws)


def blocking_rating(strictness: Strictness) -> Rating:
    """The lowest rating that holds an update back."""
    return Rating.CRITICAL if strictness is Strictness.CRITICAL else Rating.HIGH


def decide(flaws: list[Flaw], fixes_flaw: bool, strictness: Strictness) -> Verdict:
    """Turn what is known about one update into a verdict, most serious first."""
    if any(flaw.harmful for flaw in flaws):
        return Verdict.HARMFUL
    threshold = blocking_rating(strictness)
    if any(flaw.rating is not None and flaw.rating >= threshold for flaw in flaws):
        return Verdict.HELD_BACK
    if fixes_flaw:
        return Verdict.FIXES_FLAW
    if any(flaw.rating is None for flaw in flaws):
        return Verdict.NO_RATING
    return Verdict.CLEAR


def apply_override(check: Check, settings: PackageSettings, today: date) -> Check:
    """Let a held back update install if the user overrode this exact version.

    An override never applies to a harmful package, and stops counting after its end date.
    """
    override = settings.override
    if (
        check.verdict is Verdict.HELD_BACK
        and override is not None
        and override.version == check.update.latest
        and (override.until is None or today <= override.until)
    ):
        return replace(check, overridden=True)
    return check


def fetch_flaws(flaw_ids: set[str]) -> dict[str, Flaw]:
    """Look up each flaw's rating. A flaw whose record cannot be fetched has no rating."""
    flaws = {}
    for flaw_id in sorted(flaw_ids):
        try:
            rating = rating_from_osv(osv.fetch_flaw(flaw_id))
        except (OSError, ValueError) as error:
            log.warning("could not fetch flaw %s: %s", flaw_id, error)
            rating = None
        flaws[flaw_id] = Flaw(flaw_id, rating)
    return flaws


def check_updates(updates: list[Update], config: Config, today: date | None = None) -> list[Check]:
    """Give every update a verdict, in the same order as `updates`."""
    today = today or date.today()
    checks: dict[str, Check] = {}

    # Apps are not checked, so they are always clear.
    for update in updates:
        if update.package.source not in CHECKED_SOURCES:
            checks[update.key] = Check(update, Verdict.CLEAR)

    # Homebrew tools: the new version is looked up by repo and tag, the installed one
    # with brew vulns.
    brew_names = [u.package.name for u in updates if u.package.source is SourceName.BREW]
    brew_sources = brew.formula_sources(brew_names)
    current_flaw_ids = {
        f"brew:{name}": ids for name, ids in brew.installed_flaws(brew_names).items()
    }

    # Build one OSV batch: the new version of every checked update, plus the current
    # version of npm and pipx packages.
    new_queries: list[tuple[Update, dict[str, Any]]] = []
    current_queries: list[tuple[Update, dict[str, Any]]] = []
    for update in updates:
        source = update.package.source
        if source is SourceName.BREW:
            if update.package.name not in brew_sources:
                checks[update.key] = Check(update, Verdict.UNCHECKED, note="no source repo found")
                continue
            repo, tag = brew_sources[update.package.name]
            new_queries.append((update, osv.package_query("GIT", repo, tag)))
        elif source in ECOSYSTEMS:
            ecosystem, name = ECOSYSTEMS[source], update.package.name
            new_queries.append((update, osv.package_query(ecosystem, name, update.latest)))
            current_queries.append((update, osv.package_query(ecosystem, name, update.current)))

    try:
        answers = osv.query_batch([query for _, query in new_queries + current_queries])
    except (OSError, ValueError, KeyError) as error:
        log.warning("OSV lookup failed: %s", error)
        for update, _ in new_queries:
            checks[update.key] = Check(update, Verdict.UNCHECKED, note="OSV could not be reached")
        return [checks[update.key] for update in updates]

    new_flaw_ids = {
        update.key: ids
        for (update, _), ids in zip(new_queries, answers[: len(new_queries)], strict=True)
    }
    for (update, _), ids in zip(current_queries, answers[len(new_queries) :], strict=True):
        current_flaw_ids[update.key] = set(ids)

    # Ratings are only needed for flaws in the new versions, which are usually few.
    flaws = fetch_flaws({flaw_id for ids in new_flaw_ids.values() for flaw_id in ids})

    for update, _ in new_queries:
        new_ids = set(new_flaw_ids[update.key])
        # An update fixes a flaw if a flaw in the installed version is gone from the new one.
        fixes_flaw = bool(current_flaw_ids.get(update.key, set()) - new_ids)
        update_flaws = [flaws[flaw_id] for flaw_id in sorted(new_ids)]
        check = Check(
            update, decide(update_flaws, fixes_flaw, config.strictness), tuple(update_flaws)
        )
        checks[update.key] = apply_override(check, config.package(update.key), today)

    return [checks[update.key] for update in updates]
