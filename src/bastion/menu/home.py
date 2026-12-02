"""Home screen: on or off, the last run, the next run and the Update now button."""

from __future__ import annotations

import subprocess
import sys
from datetime import datetime

from textual.app import ComposeResult
from textual.containers import Horizontal, Vertical
from textual.widgets import Button, Label, Static, Switch

from bastion.lock import is_running
from bastion.schedule import next_due
from bastion.store.state import RunRecord, load_state

# How often the screen reads state.json again, so a run that finishes shows up.
REFRESH_SECONDS = 3


def format_time(when: datetime) -> str:
    """A short, readable local time, such as "Wed Dec 2, 9:00 AM"."""
    return when.astimezone().strftime("%a %b %-d, %-I:%M %p")


def describe_run(run: RunRecord) -> str:
    """One line on what a run did, such as "3 updated, 1 held back"."""
    parts = [
        f"{len(keys)} {label}"
        for keys, label in (
            (run.updated, "updated"),
            (run.held_back, "held back"),
            (run.skipped, "skipped"),
            (run.failed, "failed"),
        )
        if keys
    ]
    return ", ".join(parts) or "nothing to update"


def start_update_now() -> None:
    """Start `bastion run --now` on its own, so the menu keeps working while it updates."""
    subprocess.Popen(
        [sys.executable, "-m", "bastion.main", "run", "--now"],
        stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        start_new_session=True,
    )


class HomePane(Vertical):
    DEFAULT_CSS = """
    HomePane Horizontal {
        height: auto;
        margin-bottom: 1;
    }
    HomePane Switch {
        margin-right: 2;
    }
    HomePane .label {
        padding-top: 1;
    }
    HomePane Static {
        margin-bottom: 1;
    }
    """

    def compose(self) -> ComposeResult:
        with Horizontal():
            yield Switch(value=self.app.config.enabled, id="enabled")
            yield Label("Bastion is on", id="enabled-label", classes="label")
        yield Static(id="last-run")
        yield Static(id="next-run")
        yield Button("Update now", id="update-now", variant="primary")

    def on_mount(self) -> None:
        self.refresh_status()
        self.set_interval(REFRESH_SECONDS, self.refresh_status)

    def refresh_status(self) -> None:
        """Show the latest on or off, last run and next run."""
        config = self.app.config
        state = load_state(self.app.paths.state)
        running = is_running(self.app.paths.lock)

        self.query_one("#enabled-label", Label).update(
            "Bastion is on" if config.enabled else "Bastion is off"
        )

        if state.history:
            last = state.history[0]
            last_text = f"Last run: {format_time(last.finished)}, {describe_run(last)}"
        else:
            last_text = "Last run: never"
        self.query_one("#last-run", Static).update(last_text)

        if running:
            next_text = "Updating now..."
        elif not config.enabled:
            next_text = "Next run: none while Bastion is off"
        elif (due := next_due(state.last_finished, config.schedule)) is None:
            next_text = "Next run: at the next hourly check"
        else:
            next_text = f"Next run: {format_time(due)}"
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
