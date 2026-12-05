"""History screen: past runs, and what each one updated, held back, skipped or failed.

The runs are listed on the left, newest first. The run under the cursor is described
on the right, with every package it touched grouped by outcome.
"""

from __future__ import annotations

from rich.text import Text
from textual.app import ComposeResult
from textual.containers import Horizontal, Vertical, VerticalScroll
from textual.widgets import DataTable, Static

from bastion.menu.theme import MUTED, OUTCOME_COLORS, count_text, muted
from bastion.menu.widgets import RowTable
from bastion.store.state import RunRecord, load_state


def format_duration(run: RunRecord) -> str:
    """How long a run took, such as "4 min" or "<1 min"."""
    minutes = int((run.finished - run.started).total_seconds() // 60)
    return f"{minutes} min" if minutes else "<1 min"


def run_outcomes(run: RunRecord) -> dict[str, list[str]]:
    """A run's package keys by outcome, in the order they are shown."""
    return {
        "updated": run.updated,
        "held back": run.held_back,
        "skipped": run.skipped,
        "failed": run.failed,
    }


def describe_details(run: RunRecord) -> Text:
    """When a run happened and how long it took, then every package it touched.

    Packages are grouped under a colored heading for each outcome. Within a group they
    are sorted by source, then name, with every source lined up in one gray column.
    """
    started = run.started.astimezone()
    finished = run.finished.astimezone()
    text = Text()
    text.append(finished.strftime("%A, %B %-d"), style="bold")
    # A run that starts and ends in the same minute shows that one time.
    start_time, finish_time = started.strftime("%-I:%M %p"), finished.strftime("%-I:%M %p")
    when = finish_time if start_time == finish_time else f"{start_time} to {finish_time}"
    text.append(f"\n{when}, took {format_duration(run)}", style=MUTED)
    touched = {outcome: keys for outcome, keys in run_outcomes(run).items() if keys}
    if not touched:
        text.append("\n\nNothing needed updating.", style=MUTED)
        return text

    # Every name is padded to the longest one, so the sources form a column.
    packages = {
        outcome: sorted(key.partition(":")[::2] for key in keys)
        for outcome, keys in touched.items()
    }
    name_width = max(len(name) for rows in packages.values() for _, name in rows)
    for outcome, rows in packages.items():
        text.append(f"\n\n{outcome.capitalize()}", style=f"bold {OUTCOME_COLORS[outcome]}")
        text.append(f"  {len(rows)}", style=MUTED)
        for source, name in rows:
            text.append(f"\n  {name.ljust(name_width)}   ")
            text.append(source, style=MUTED)
    return text


class HistoryPane(Horizontal):
    def __init__(self) -> None:
        super().__init__(id="history-columns")
        self.runs: list[RunRecord] = []

    def compose(self) -> ComposeResult:
        with Vertical(id="history-runs", classes="section") as runs_box:
            runs_box.border_title = "Runs"
            table = RowTable(id="history-table")
            table.add_columns("Date", "Time", "Took", "Updated", "Held", "Skipped", "Failed")
            yield table
            yield Static(
                "No runs yet. Each run is listed here.", id="history-empty", classes="hint"
            )
        with VerticalScroll(id="history-details", classes="section") as details_box:
            details_box.border_title = "Details"
            yield Static(id="run-details")

    def on_show(self) -> None:
        # A run may have finished since this tab was last shown.
        self.runs = load_state(self.app.paths.state).history
        table = self.query_one("#history-table", DataTable)
        table.clear()
        for index, run in enumerate(self.runs):
            finished = run.finished.astimezone()
            table.add_row(
                finished.strftime("%a %b %-d"),
                finished.strftime("%-I:%M %p"),
                muted(format_duration(run)),
                count_text(len(run.updated), "updated"),
                count_text(len(run.held_back), "held back"),
                count_text(len(run.skipped), "skipped"),
                count_text(len(run.failed), "failed"),
                key=str(index),
            )
        table.display = bool(self.runs)
        self.query_one("#history-empty").display = not self.runs
        self.query_one("#history-details").display = bool(self.runs)
        self.query_one("#history-runs").border_subtitle = f"last {len(self.runs)} kept"
        if self.runs:
            self.show_details(0)

    def show_details(self, index: int) -> None:
        self.query_one("#run-details", Static).update(describe_details(self.runs[index]))

    def on_data_table_row_highlighted(self, event: DataTable.RowHighlighted) -> None:
        if event.row_key is not None and event.row_key.value is not None:
            self.show_details(int(event.row_key.value))
