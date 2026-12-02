"""Runs outside commands safely: with a time limit, no input and no password prompts.

Every command Bastion runs (brew, mas, npm, pipx and so on) goes through `run_command`,
so these protections apply everywhere.
"""

from __future__ import annotations

import os
import signal
import subprocess
from dataclasses import dataclass

# Long enough for a large app download, short enough that a frozen update cannot
# hold up the whole run.
DEFAULT_TIMEOUT_SECONDS = 30 * 60


class CommandTimedOut(Exception):
    """A command ran past its time limit and was stopped."""


@dataclass(frozen=True, slots=True)
class CommandResult:
    """What a finished command returned and printed."""

    return_code: int
    stdout: str
    stderr: str

    @property
    def ok(self) -> bool:
        return self.return_code == 0

    @property
    def needs_password(self) -> bool:
        """Whether the command failed because it asked for a password.

        With no terminal and SUDO_ASKPASS pointing at /usr/bin/false, sudo gives up
        straight away with a message such as "sudo: a password is required".
        """
        return not self.ok and "sudo:" in self.stderr and "password" in self.stderr


def safe_environment() -> dict[str, str]:
    """The current environment, plus the settings that stop commands from waiting on us."""
    environment = dict(os.environ)
    # Any sudo prompt fails at once rather than waiting for a password nobody will type.
    environment["SUDO_ASKPASS"] = "/usr/bin/false"
    # The runner calls `brew update` once at the start. This stops every later brew
    # command from updating again and printing extra text.
    environment["HOMEBREW_NO_AUTO_UPDATE"] = "1"
    environment["HOMEBREW_NO_ENV_HINTS"] = "1"
    # Tells Homebrew and its install scripts that nobody is there to answer questions.
    environment["NONINTERACTIVE"] = "1"
    return environment


def run_command(arguments: list[str], timeout: float = DEFAULT_TIMEOUT_SECONDS) -> CommandResult:
    """Run a command and return what it printed.

    The command gets no input and runs in its own session with no terminal, so it
    cannot prompt for anything. Past the time limit, the command and everything it
    started are stopped and CommandTimedOut is raised.

    Raises FileNotFoundError if the program is not installed.
    """
    process = subprocess.Popen(
        arguments,
        stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        env=safe_environment(),
        start_new_session=True,
    )
    try:
        stdout, stderr = process.communicate(timeout=timeout)
    except subprocess.TimeoutExpired:
        # The new session made the command the leader of its own process group, so
        # this stops anything it started too, such as an installer.
        os.killpg(process.pid, signal.SIGKILL)
        process.communicate()
        raise CommandTimedOut(f"{' '.join(arguments)} ran past {timeout:.0f} seconds") from None
    return CommandResult(process.returncode, stdout, stderr)


def is_app_open(app_name: str) -> bool:
    """Return True if the named app, such as "Visual Studio Code.app", is running.

    Every Mac app runs its main program from inside its own bundle, so a match on the
    bundle path finds it wherever it is installed.
    """
    bundle = app_name if app_name.endswith(".app") else f"{app_name}.app"
    result = run_command(["/usr/bin/pgrep", "-f", f"/{bundle}/Contents/MacOS/"], timeout=10)
    return result.ok
