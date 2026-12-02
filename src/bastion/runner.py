"""The steps of a run: find updates, check them, install them and record what happened."""

from __future__ import annotations

import logging
from dataclasses import dataclass, field, replace
from datetime import datetime

from packaging.version import InvalidVersion, Version

from bastion.lock import AlreadyRunning, run_lock
from bastion.models import Outcome, Package, Result, SourceName, Update, Verdict
from bastion.notify import send_notification, summarize
from bastion.schedule import is_due
from bastion.security.check import check_updates
from bastion.sources import all_sources
from bastion.sources.base import Source
from bastion.sources.brew import cleanup_homebrew, update_homebrew
from bastion.store.config import Config, load_config
from bastion.store.packages import PackageRow, build_rows, save_packages
from bastion.store.paths import Paths
from bastion.store.state import RunRecord, load_state, save_state
from bastion.web import is_online

log = logging.getLogger(__name__)


@dataclass(slots=True)
class Found:
    """Everything the sources reported, gathered in one pass."""

    installed: list[Package] = field(default_factory=list)
    updates: list[Update] = field(default_factory=list)


def main_version(version: str) -> str:
    """The first part of a version, such as "22" for "22.11.0"."""
    try:
        return str(Version(version).major)
    except InvalidVersion:
        return version.split(".")[0]


def ready_sources(sources: list[Source]) -> list[Source]:
    """The sources that can be used right now. The others are logged and left out."""
    ready = []
    for source in sources:
        if reason := source.unavailable_reason():
            log.info("skipping %s: %s", source.name, reason)
        else:
            ready.append(source)
    return ready


def find_everything(sources: list[Source], include_installed: bool) -> Found:
    """Ask every source what has an update, and optionally what is installed.

    One source failing does not stop the others.
    """
    found = Found()
    for source in sources:
        try:
            if include_installed:
                found.installed += source.installed()
            found.updates += source.outdated()
        except Exception:
            log.exception("could not list %s", source.name)
    return found


def choose_updates(updates: list[Update], config: Config) -> tuple[list[Update], list[Result]]:
    """Keep only the updates the user wants installed.

    Returns the updates to check and install, and a Result for each one skipped by a
    version lock. Unchecked and always skipped packages are left out quietly, since the
    user already knows they are not updated.
    """
    wanted, skipped = [], []
    for update in updates:
        settings = config.package(update.key)
        if not settings.checked or settings.always_skip:
            continue
        if settings.version_lock and main_version(update.latest) != main_version(update.current):
            skipped.append(Result(update, Outcome.SKIPPED, "version lock"))
            continue
        wanted.append(update)
    return wanted, skipped


def install_updates(updates: list[Update], config: Config, sources: list[Source]) -> list[Result]:
    """Check every update for flaws, then install the ones allowed, flaw fixes first."""
    by_name = {source.name: source for source in sources}
    results = []
    installable = []
    for check in check_updates(updates, config):
        if not check.installs:
            flaw_ids = tuple(flaw.id for flaw in check.flaws)
            results.append(Result(check.update, Outcome.HELD_BACK, check.reason, flaw_ids))
            log.warning("held back %s %s: %s", check.update.key, check.update.latest, check.reason)
            continue
        if check.verdict in (Verdict.NO_RATING, Verdict.UNCHECKED):
            log.warning("installing %s unchecked: %s", check.update.key, check.reason)
        installable.append(check)

    # Sorting is stable, so the rest keep their source order.
    installable.sort(key=lambda check: check.verdict is not Verdict.FIXES_FLAW)
    for check in installable:
        update = check.update
        log.info("updating %s %s to %s", update.key, update.current, update.latest)
        try:
            result = by_name[update.package.source].upgrade(update)
        except Exception as error:
            log.exception("updating %s crashed", update.key)
            result = Result(update, Outcome.FAILED, str(error))
        log.info("%s: %s %s", update.key, result.outcome, result.reason)
        results.append(result)
    return results


def record_run(started: datetime, results: list[Result]) -> RunRecord:
    """Sum up a finished run as package keys for each outcome."""
    record = RunRecord(started=started, finished=datetime.now().astimezone())
    lists = {
        Outcome.UPDATED: record.updated,
        Outcome.HELD_BACK: record.held_back,
        Outcome.SKIPPED: record.skipped,
        Outcome.FAILED: record.failed,
    }
    for result in results:
        lists[result.outcome].append(result.update.key)
    return record


def rows_after_run(found: Found, results: list[Result]) -> list[PackageRow]:
    """The package list as it stands after a run, with updated packages at their new version."""
    updated = {r.update.key: r.update.latest for r in results if r.outcome is Outcome.UPDATED}
    installed = [replace(p, version=updated.get(p.key, p.version)) for p in found.installed]
    still_outdated = [u for u in found.updates if u.key not in updated]
    return build_rows(installed, still_outdated)


def refresh_package_list(paths: Paths, sources: list[Source] | None = None) -> None:
    """Write a fresh packages.json for the menu, without installing anything."""
    found = find_everything(ready_sources(sources or all_sources()), include_installed=True)
    save_packages(paths.packages, build_rows(found.installed, found.updates))


def run(paths: Paths, force: bool = False, sources: list[Source] | None = None) -> RunRecord | None:
    """Do one run if Bastion is on and a run is due. `force` is Update now.

    Returns the record of the finished run, or None if it stopped before starting.
    A run that stops early is never recorded, so the next check tries again.
    """
    try:
        with run_lock(paths.lock):
            # Read the files inside the lock, so a run that just finished is seen.
            config = load_config(paths.config)
            state = load_state(paths.state)
            if not config.enabled:
                log.info("Bastion is off")
                return None
            if not force and not is_due(state.last_finished, config.schedule):
                return None
            if not is_online():
                log.info("no internet, will try again at the next check")
                return None

            started = datetime.now().astimezone()
            log.info("run started")
            sources = ready_sources(sources or all_sources())
            uses_homebrew = any(s.name in (SourceName.BREW, SourceName.CASK) for s in sources)
            if uses_homebrew and not update_homebrew().ok:
                log.warning("brew update failed, using the package list Homebrew already has")

            found = find_everything(sources, include_installed=True)
            # macOS updates are only reported, never installed.
            macos_updates = [u for u in found.updates if u.package.source is SourceName.MACOS]
            others = [u for u in found.updates if u.package.source is not SourceName.MACOS]
            wanted, results = choose_updates(others, config)
            results += install_updates(wanted, config, sources)

            if config.cleanup and uses_homebrew:
                cleanup_homebrew()

            record = record_run(started, results)
            state.record(record)
            state.held_back = {
                result.update.key: {"version": result.update.latest, "reason": result.reason}
                for result in results
                if result.outcome is Outcome.HELD_BACK
            }
            save_state(paths.state, state)
            save_packages(paths.packages, rows_after_run(found, results))

            message = summarize(results, macos_updates)
            log.info("run finished: %s", message or "nothing to do")
            if message:
                send_notification(message)
            return record
    except AlreadyRunning:
        log.info("another run is going")
        return None
