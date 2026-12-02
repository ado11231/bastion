"""History screen: past runs, and what each one updated, held back, skipped or failed."""

from __future__ import annotations

from textual.app import ComposeResult
from textual.containers import Vertical, VerticalScroll
from textual.widgets import DataTable, Static

from bastion.menu.home import format_time
from bastion.store.state import RunRecord, load_state


def format_duration(run: RunRecord) -> str:
    """How long a run took, such as "4 min" or "under 1 min"."""
    minutes = int((run.finished - run.started).total_seconds() // 60)
    return f"{minutes} min" if minutes else "under 1 min"


def describe_details(run: RunRecord) -> str:
    """Every package a run touched, one outcome per line."""
    lines = [
        f"{label}: {', '.join(keys)}"
        for label, keys in (
            ("Updated", run.updated),
            ("Held back", run.held_back),
            ("Skipped", run.skipped),
            ("Failed", run.failed),
        )
        if keys
    ]
    return "\n".join(lines) or "Nothing needed updating."


class HistoryPane(Vertical):
    DEFAULT_CSS = """
    HistoryPane DataTable {
        height: 1fr;
    }
    HistoryPane VerticalScroll {
        height: 8;
        border-top: solid $primary;
        padding-top: 1;
    }
    """

    def __init__(self) -> None:
        super().__init__()
        self.runs: list[RunRecord] = []

    def compose(self) -> ComposeResult:
        table = DataTable(cursor_type="row", zebra_stripes=True, id="history-table")
        table.add_columns("Finished", "Took", "Updated", "Held back", "Skipped", "Failed")
        yield table
        with VerticalScroll():
            yield Static("No runs yet.", id="run-details")

    def on_show(self) -> None:
        # A run may have finished since this tab was last shown.
        self.runs = load_state(self.app.paths.state).history
        table = self.query_one("#history-table", DataTable)
        table.clear()
        for index, run in enumerate(self.runs):
            table.add_row(
                format_time(run.finished),
                format_duration(run),
                str(len(run.updated)),
                str(len(run.held_back)),
                str(len(run.skipped)),
                str(len(run.failed)),
                key=str(index),
            )
        if self.runs:
            self.show_details(0)

    def show_details(self, index: int) -> None:
        self.query_one("#run-details", Static).update(describe_details(self.runs[index]))

    def on_data_table_row_highlighted(self, event: DataTable.RowHighlighted) -> None:
        if event.row_key is not None and event.row_key.value is not None:
            self.show_details(int(event.row_key.value))
