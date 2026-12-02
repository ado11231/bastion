"""History screen: past runs, and what each one updated, held back, skipped or failed."""

from __future__ import annotations

from rich.text import Text
from textual.app import ComposeResult
from textual.containers import Vertical, VerticalScroll
from textual.widgets import DataTable, Static

from bastion.menu.home import format_time
from bastion.menu.theme import OUTCOME_COLORS, count_text, muted
from bastion.menu.widgets import RowTable
from bastion.store.state import RunRecord, load_state


def format_duration(run: RunRecord) -> str:
    """How long a run took, such as "4 min" or "under 1 min"."""
    minutes = int((run.finished - run.started).total_seconds() // 60)
    return f"{minutes} min" if minutes else "under 1 min"


def describe_details(run: RunRecord) -> Text:
    """Every package a run touched, one colored outcome per line."""
    text = Text()
    outcomes = {
        "updated": run.updated,
        "held back": run.held_back,
        "skipped": run.skipped,
        "failed": run.failed,
    }
    for outcome, keys in outcomes.items():
        if keys:
            if text:
                text.append("\n")
            text.append(f"{outcome.capitalize()}: ", style=OUTCOME_COLORS[outcome])
            text.append(", ".join(keys))
    return text or muted("Nothing needed updating.")


class HistoryPane(Vertical):
    def __init__(self) -> None:
        super().__init__()
        self.runs: list[RunRecord] = []

    def compose(self) -> ComposeResult:
        with Vertical(id="history-runs", classes="section") as runs_box:
            runs_box.border_title = "Past runs"
            table = RowTable(zebra_stripes=True, id="history-table")
            table.add_columns("Finished", "Took", "Updated", "Held back", "Skipped", "Failed")
            yield table
        with VerticalScroll(id="history-details", classes="section") as details_box:
            details_box.border_title = "What it did"
            yield Static(muted("No runs yet."), id="run-details")

    def on_show(self) -> None:
        # A run may have finished since this tab was last shown.
        self.runs = load_state(self.app.paths.state).history
        table = self.query_one("#history-table", DataTable)
        table.clear()
        for index, run in enumerate(self.runs):
            table.add_row(
                format_time(run.finished),
                muted(format_duration(run)),
                count_text(len(run.updated), "updated"),
                count_text(len(run.held_back), "held back"),
                count_text(len(run.skipped), "skipped"),
                count_text(len(run.failed), "failed"),
                key=str(index),
            )
        self.query_one("#history-runs").border_subtitle = f"last {len(self.runs)} kept"
        if self.runs:
            self.show_details(0)

    def show_details(self, index: int) -> None:
        self.query_one("#run-details", Static).update(describe_details(self.runs[index]))

    def on_data_table_row_highlighted(self, event: DataTable.RowHighlighted) -> None:
        if event.row_key is not None and event.row_key.value is not None:
            self.show_details(int(event.row_key.value))
