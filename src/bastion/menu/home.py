"""Home screen: on or off, the last run, the next run and the Update now button.

The screen has two columns. The left holds everything above. The right is left empty
for now, as a place for ASCII art.
"""

from __future__ import annotations

import subprocess
import sys
from datetime import datetime

from rich.text import Text
from textual.app import ComposeResult
from textual.containers import Horizontal, Vertical
from textual.widgets import Button, Static, Switch

from bastion.lock import is_running
from bastion.menu.theme import GREEN, MUTED, OUTCOME_COLORS, RED, YELLOW
from bastion.menu.widgets import Toggle
from bastion.schedule import next_due
from bastion.store.config import Schedule
from bastion.store.state import RunRecord, load_state

# How often the screen reads state.json again, so a run that finishes shows up.
REFRESH_SECONDS = 3


def format_time(when: datetime) -> str:
    """A short, readable local time, such as "Wed Dec 2, 9:00 AM"."""
    return when.astimezone().strftime("%a %b %-d, %-I:%M %p")


def describe_schedule(schedule: Schedule) -> str:
    """The schedule in words, such as "every day at 9:00 am"."""
    every = "every day" if schedule.every_days == 1 else f"every {schedule.every_days} days"
    return f"{every} at {schedule.at.strftime('%-I:%M %p').lower()}"


def describe_run(run: RunRecord) -> Text:
    """When a run finished, then one colored line per outcome it had."""
    text = Text(format_time(run.finished))
    outcomes = {
        "updated": run.updated,
        "held back": run.held_back,
        "skipped": run.skipped,
        "failed": run.failed,
    }
    if not any(outcomes.values()):
        text.append("\nNothing needed updating.", style=MUTED)
    for outcome, keys in outcomes.items():
        if keys:
            text.append(f"\n{len(keys)} {outcome}", style=OUTCOME_COLORS[outcome])
    return text


def start_update_now() -> None:
    """Start `bastion run --now` on its own, so the menu keeps working while it updates."""
    subprocess.Popen(
        [sys.executable, "-m", "bastion.main", "run", "--now"],
        stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        start_new_session=True,
    )


class HomePane(Horizontal):
    def __init__(self) -> None:
        super().__init__(id="home-columns")

    def compose(self) -> ComposeResult:
        with Vertical(id="home-info"):
            # The two controls sit together: the on and off switch, then Update now.
            with Vertical(classes="section") as status:
                status.border_title = "Status"
                with Horizontal(id="status-row"):
                    with Vertical(id="status-text"):
                        with Horizontal(classes="switch-row"):
                            yield Toggle(value=self.app.config.enabled, id="enabled")
                            yield Static(id="enabled-label")
                        yield Static(id="schedule-summary", classes="hint")
                    yield Button("Update now", id="update-now", variant="primary")
            with Vertical(classes="section") as last_run:
                last_run.border_title = "Previous"
                yield Static(id="last-run")
            with Vertical(classes="section") as next_run:
                next_run.border_title = "Upcoming"
                yield Static(id="next-run")
        # Left empty on purpose: space for ASCII art later.
        yield Vertical(id="home-art")

    def on_mount(self) -> None:
        self.refresh_status()
        self.set_interval(REFRESH_SECONDS, self.refresh_status)

    def refresh_status(self) -> None:
        """Show the latest on or off, last run and next run."""
        config = self.app.config
        state = load_state(self.app.paths.state)
        running = is_running(self.app.paths.lock)

        if config.enabled:
            label = Text("On", style=f"bold {GREEN}")
            summary = f"Updates {describe_schedule(config.schedule)}"
        else:
            label = Text("Off", style=f"bold {RED}")
            summary = "Nothing updates until turned on"
        self.query_one("#enabled-label", Static).update(label)
        self.query_one("#schedule-summary", Static).update(summary)

        last_run = describe_run(state.history[0]) if state.history else Text("Never", MUTED)
        self.query_one("#last-run", Static).update(last_run)

        if running:
            next_text = Text("Updating now...", style=f"bold {YELLOW}")
        elif not config.enabled:
            next_text = Text("None while Bastion is off", style=MUTED)
        elif (due := next_due(state.last_finished, config.schedule)) is None:
            next_text = Text("At the next hourly check")
        else:
            next_text = Text(format_time(due))
        self.query_one("#next-run", Static).update(next_text)
        self.query_one("#update-now", Button).disabled = running

    def on_switch_changed(self, event: Switch.Changed) -> None:
        self.app.config.enabled = event.value
        self.app.save_config()
        self.refresh_status()

    def on_button_pressed(self, event: Button.Pressed) -> None:
        if event.button.id == "update-now":
            start_update_now()
            self.notify("Updating in the background. You can keep using the menu.")
            event.button.disabled = True
