"""Saves and removes the launchd file that starts `bastion run` every hour and at login."""

from __future__ import annotations

import os
import plistlib
import sys
from pathlib import Path
from typing import Any

from bastion.protect import CommandResult, run_command
from bastion.store.paths import Paths, atomic_write

LABEL = "local.bastion.runner"
RUN_EVERY_SECONDS = 60 * 60

# Where programs usually live on a Mac. launchd starts with almost none of these.
STANDARD_FOLDERS = [
    "/opt/homebrew/bin",
    "/opt/homebrew/sbin",
    "/usr/local/bin",
    "/usr/bin",
    "/bin",
    "/usr/sbin",
    "/sbin",
]


def agent_path() -> Path:
    return Path.home() / "Library" / "LaunchAgents" / f"{LABEL}.plist"


def search_path(current_path: str) -> str:
    """The folders to find programs in: the user's own PATH first, then the standard ones.

    Taking the user's PATH keeps version manager folders, such as mise's shims, so the
    runner finds the same npm and pipx the user does.
    """
    folders = [folder for folder in current_path.split(os.pathsep) if folder]
    return os.pathsep.join(dict.fromkeys(folders + STANDARD_FOLDERS))


def build_agent(python: str, log: Path, current_path: str) -> dict[str, Any]:
    """The launchd settings. Bastion runs on the Python it is installed with, so updating
    Homebrew's Python cannot break it."""
    return {
        "Label": LABEL,
        "ProgramArguments": [python, "-m", "bastion.main", "run"],
        "StartInterval": RUN_EVERY_SECONDS,
        "RunAtLoad": True,  # also run at login
        "ProcessType": "Background",
        "EnvironmentVariables": {"PATH": search_path(current_path)},
        # Anything printed outside the log, such as a crash, still ends up in the log.
        "StandardOutPath": str(log),
        "StandardErrorPath": str(log),
    }


def launchd_domain() -> str:
    """The logged in user's launchd domain, such as gui/501."""
    return f"gui/{os.getuid()}"


def install(paths: Paths) -> CommandResult:
    """Save the launchd file and load it, replacing any earlier one."""
    agent = build_agent(sys.executable, paths.log, os.environ.get("PATH", ""))
    atomic_write(agent_path(), plistlib.dumps(agent).decode())
    # Unload an earlier copy first, or launchd refuses to load the new one.
    # This fails when nothing was loaded, which is fine.
    run_command(["launchctl", "bootout", f"{launchd_domain()}/{LABEL}"], timeout=30)
    return run_command(["launchctl", "bootstrap", launchd_domain(), str(agent_path())], timeout=30)


def uninstall() -> CommandResult:
    """Unload and delete the launchd file. Bastion's settings and history are kept."""
    result = run_command(["launchctl", "bootout", f"{launchd_domain()}/{LABEL}"], timeout=30)
    agent_path().unlink(missing_ok=True)
    return result
