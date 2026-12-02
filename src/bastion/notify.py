"""Mac notifications that sum up a run."""

from __future__ import annotations

import json
import logging

from bastion.models import Outcome, Result, SourceName, Update
from bastion.protect import run_command

log = logging.getLogger(__name__)

APP_SOURCES = {SourceName.CASK, SourceName.MAS}


def plural(count: int, word: str) -> str:
    return f"{count} {word}" if count == 1 else f"{count} {word}s"


def summarize(results: list[Result], macos_updates: list[Update]) -> str | None:
    """One line that sums up a run, such as "6 apps updated, 3 tools updated, node held back".

    Returns None when nothing happened worth telling the user about.
    """
    updated = [r for r in results if r.outcome is Outcome.UPDATED]
    apps = sum(1 for r in updated if r.update.package.source in APP_SOURCES)
    tools = len(updated) - apps
    held_back = [r.update.package.name for r in results if r.outcome is Outcome.HELD_BACK]
    failed = sum(1 for r in results if r.outcome is Outcome.FAILED)

    parts = []
    if apps:
        parts.append(f"{plural(apps, 'app')} updated")
    if tools:
        parts.append(f"{plural(tools, 'tool')} updated")
    if held_back:
        parts.append(f"{', '.join(held_back)} held back")
    if failed:
        parts.append(f"{failed} failed")
    if macos_updates:
        parts.append("macOS update ready")
    return ", ".join(parts) or None


def send_notification(message: str, title: str = "Bastion") -> None:
    """Show a Mac notification. A failure is only logged, since it is not worth stopping for."""
    # json.dumps gives a double quoted string with quotes escaped, which AppleScript accepts.
    script = f"display notification {json.dumps(message)} with title {json.dumps(title)}"
    result = run_command(["/usr/bin/osascript", "-e", script], timeout=10)
    if not result.ok:
        log.warning("could not show notification: %s", result.stderr.strip())
