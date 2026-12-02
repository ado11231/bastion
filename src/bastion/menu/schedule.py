"""Schedule screen: how often Bastion updates and at what time.

The time is typed as hours and minutes, with am or pm picked from a dropdown beside it.
A time typed with its own am or pm, or as a 24 hour time, still works and moves the
dropdown to match.
"""

from __future__ import annotations

import re
from datetime import time

from rich.text import Text
from textual.app import ComposeResult
from textual.containers import Horizontal, Vertical
from textual.widgets import Input, Select, Static

from bastion.menu.home import format_time
from bastion.menu.theme import GREEN, YELLOW
from bastion.schedule import next_due
from bastion.store.state import load_state

HOW_OFTEN = [
    ("Every day", 1),
    ("Every 2 days", 2),
    ("Every 3 days", 3),
    ("Every week", 7),
    ("Every 2 weeks", 14),
]

HALVES = [("AM", "am"), ("PM", "pm")]

# "9:00", "21:30", "9:00 am", "9:00pm"
TIME_TEXT = re.compile(r"^\s*(\d{1,2}):(\d{2})\s*([ap]\.?m\.?)?\s*$", re.IGNORECASE)


def parse_clock_time(text: str, half: str | None = None) -> time:
    """Read a time typed as 24 hour "21:30" or 12 hour "9:30 pm".

    `half` is "am" or "pm" from the dropdown. It applies when the text has no am or pm
    of its own and the hour is 1 to 12. An hour of 0 or 13 to 23 is read as 24 hour.
    Raises ValueError if it is not a real time.
    """
    match = TIME_TEXT.match(text)
    if match is None:
        raise ValueError(f"not a time: {text!r}")
    hour, minute = int(match[1]), int(match[2])
    half = match[3] or (half if 1 <= hour <= 12 else None)
    if half:
        if not 1 <= hour <= 12:
            raise ValueError(f"not a 12 hour time: {text!r}")
        hour = hour % 12 + (12 if half.lower().startswith("p") else 0)
    return time(hour, minute)  # raises ValueError for 25:00 or 9:75


def format_clock_time(value: time) -> str:
    return value.strftime("%-I:%M %p").lower()


def half_of_day(value: time) -> str:
    return "am" if value.hour < 12 else "pm"


class SchedulePane(Vertical):
    def compose(self) -> ComposeResult:
        schedule = self.app.config.schedule
        choices = HOW_OFTEN
        # Keep a value set by hand in config.toml, even if it is not one of the choices.
        if schedule.every_days not in dict(HOW_OFTEN).values():
            choices = [*HOW_OFTEN, (f"Every {schedule.every_days} days", schedule.every_days)]
        with Vertical(classes="section") as interval:
            interval.border_title = "Interval"
            yield Select(choices, value=schedule.every_days, allow_blank=False, id="every")
        with Vertical(classes="section") as clock:
            clock.border_title = "Time"
            with Horizontal(id="time-row"):
                yield Input(schedule.at.strftime("%-I:%M"), id="at")
                yield Select(HALVES, value=half_of_day(schedule.at), allow_blank=False, id="half")
            yield Static(id="time-help", classes="hint")
        with Vertical(classes="section") as upcoming:
            upcoming.border_title = "Upcoming"
            yield Static(id="schedule-next")

    def on_mount(self) -> None:
        self.show_time_help(self.app.config.schedule.at)
        self.show_next_run()

    def show_next_run(self) -> None:
        due = next_due(load_state(self.app.paths.state).last_finished, self.app.config.schedule)
        text = format_time(due) if due else "At the next hourly check"
        self.query_one("#schedule-next", Static).update(text)

    def show_time_help(self, at: time | None) -> None:
        """Confirm the time typed, or say how to type one."""
        help_text = self.query_one("#time-help", Static)
        if at is None:
            help_text.update(Text("Type a time such as 9:00 am or 21:30.", style=YELLOW))
        else:
            help_text.update(Text.assemble("Updates at ", (format_clock_time(at), GREEN)))

    def on_select_changed(self, event: Select.Changed) -> None:
        if event.select.id == "half":
            self.read_time()
            return
        if event.value == self.app.config.schedule.every_days:
            return
        self.app.config.schedule.every_days = int(event.value)
        self.app.save_config()
        self.show_next_run()

    def on_input_changed(self, event: Input.Changed) -> None:
        self.read_time()

    def read_time(self) -> None:
        """Read the typed time with the am or pm picked, and save it if it is new."""
        half_select = self.query_one("#half", Select)
        try:
            at = parse_clock_time(self.query_one("#at", Input).value, half_select.value)
        except ValueError:
            self.show_time_help(None)
            return
        # A time typed as "9:30 pm" or "21:30" moves the dropdown to match.
        if half_select.value != half_of_day(at):
            half_select.value = half_of_day(at)
        self.show_time_help(at)
        if at != self.app.config.schedule.at:
            self.app.config.schedule.at = at
            self.app.save_config()
            self.show_next_run()
