"""Schedule screen: how often Bastion updates and at what time."""

from __future__ import annotations

import re
from datetime import time

from textual.app import ComposeResult
from textual.containers import Vertical
from textual.widgets import Input, Label, Select, Static

from bastion.menu.home import format_time
from bastion.schedule import next_due
from bastion.store.state import load_state

HOW_OFTEN = [
    ("Every day", 1),
    ("Every 2 days", 2),
    ("Every 3 days", 3),
    ("Every week", 7),
    ("Every 2 weeks", 14),
]

# "9:00", "21:30", "9:00 am", "9:00pm"
TIME_TEXT = re.compile(r"^\s*(\d{1,2}):(\d{2})\s*([ap]\.?m\.?)?\s*$", re.IGNORECASE)


def parse_clock_time(text: str) -> time:
    """Read a time typed as 24 hour "21:30" or 12 hour "9:30 pm".

    Raises ValueError if it is not a real time.
    """
    match = TIME_TEXT.match(text)
    if match is None:
        raise ValueError(f"not a time: {text!r}")
    hour, minute, half = int(match[1]), int(match[2]), match[3]
    if half:
        if not 1 <= hour <= 12:
            raise ValueError(f"not a 12 hour time: {text!r}")
        hour = hour % 12 + (12 if half.lower().startswith("p") else 0)
    return time(hour, minute)  # raises ValueError for 25:00 or 9:75


def format_clock_time(value: time) -> str:
    return value.strftime("%-I:%M %p").lower()


class SchedulePane(Vertical):
    DEFAULT_CSS = """
    SchedulePane Select, SchedulePane Input {
        width: 30;
        margin-bottom: 1;
    }
    SchedulePane #time-help {
        color: $text-muted;
        margin-bottom: 1;
    }
    """

    def compose(self) -> ComposeResult:
        schedule = self.app.config.schedule
        choices = HOW_OFTEN
        # Keep a value set by hand in config.toml, even if it is not one of the choices.
        if schedule.every_days not in dict(HOW_OFTEN).values():
            choices = [*HOW_OFTEN, (f"Every {schedule.every_days} days", schedule.every_days)]
        yield Label("How often")
        yield Select(choices, value=schedule.every_days, allow_blank=False, id="every")
        yield Label("Time")
        yield Input(format_clock_time(schedule.at), id="at")
        yield Static("Type a time such as 9:00 am or 21:30.", id="time-help")
        yield Static(id="schedule-next")

    def on_mount(self) -> None:
        self.show_next_run()

    def show_next_run(self) -> None:
        due = next_due(load_state(self.app.paths.state).last_finished, self.app.config.schedule)
        text = format_time(due) if due else "at the next hourly check"
        self.query_one("#schedule-next", Static).update(f"Next run: {text}")

    def on_select_changed(self, event: Select.Changed) -> None:
        if event.value == self.app.config.schedule.every_days:
            return
        self.app.config.schedule.every_days = int(event.value)
        self.app.save_config()
        self.show_next_run()

    def on_input_changed(self, event: Input.Changed) -> None:
        help_text = self.query_one("#time-help", Static)
        try:
            at = parse_clock_time(event.value)
        except ValueError:
            help_text.update("Type a time such as 9:00 am or 21:30.")
            return
        help_text.update(f"Updates at {format_clock_time(at)}.")
        if at != self.app.config.schedule.at:
            self.app.config.schedule.at = at
            self.app.save_config()
            self.show_next_run()
