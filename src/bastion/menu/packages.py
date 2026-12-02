"""Packages screen: everything Bastion can update, with search, filters and select all.

The saved list from packages.json shows right away. A fresh one is built in the
background by `bastion run --list-only`, and the screen reloads it when that is done.
"""

from __future__ import annotations

import asyncio
import sys

from rich.text import Text
from textual import work
from textual.app import ComposeResult
from textual.containers import Horizontal, Vertical
from textual.widgets import DataTable, Input, Label, Select

from bastion.menu.package import PackageScreen
from bastion.store.config import NewPackages, PackageSettings
from bastion.store.packages import PackageRow, load_packages
from bastion.store.state import load_state

FILTERS = [
    ("All packages", "all"),
    ("Has an update", "updates"),
    ("Held back", "held_back"),
    ("New", "new"),
]


def refresh_command() -> list[str]:
    """The command that writes a fresh packages.json."""
    return [sys.executable, "-m", "bastion.main", "run", "--list-only"]


class PackagesPane(Vertical):
    BINDINGS = [
        ("space", "toggle", "Check or uncheck"),
        ("a", "toggle_source", "Check all in source"),
        ("r", "refresh_list", "Refresh"),
    ]
    DEFAULT_CSS = """
    PackagesPane Horizontal {
        height: auto;
    }
    PackagesPane Input {
        width: 1fr;
    }
    PackagesPane Select {
        width: 26;
    }
    PackagesPane #status {
        color: $text-muted;
        margin: 0 1;
    }
    """

    def __init__(self) -> None:
        super().__init__()
        self.rows: list[PackageRow] = []
        self.held_back: dict[str, dict[str, str]] = {}

    def compose(self) -> ComposeResult:
        with Horizontal():
            yield Input(placeholder="Search by name", id="search")
            yield Select(FILTERS, value="all", allow_blank=False, id="filter")
        yield Label("", id="status")
        table = DataTable(cursor_type="row", zebra_stripes=True, id="package-table")
        table.add_columns("", "Source", "Name", "Current", "Latest", "Status")
        yield table

    def on_mount(self) -> None:
        self.load_rows()
        self.refresh_list()

    def on_show(self) -> None:
        # Settings and Security can change what is new or held back, so show it again.
        self.fill_table()

    # Reading and showing the list

    def load_rows(self) -> None:
        """Read the saved package list and held back updates, then show them."""
        self.rows = load_packages(self.app.paths.packages)
        self.held_back = load_state(self.app.paths.state).held_back
        self.fill_table()

    def is_new(self, key: str) -> bool:
        """A package Bastion has not seen before, which waits to be checked in Ask mode."""
        config = self.app.config
        return config.new_packages is NewPackages.ASK and key not in config.packages

    def status(self, row: PackageRow) -> str:
        if held := self.held_back.get(row.key):
            return "harmful" if "harmful" in held["reason"] else "held back"
        if self.is_new(row.key):
            return "new"
        return ""

    def visible_rows(self) -> list[PackageRow]:
        """The rows that match the search box and the filter."""
        search = self.query_one("#search", Input).value.strip().lower()
        chosen = self.query_one("#filter", Select).value
        rows = []
        for row in self.rows:
            if search and search not in row.name.lower():
                continue
            if chosen == "updates" and row.latest is None:
                continue
            if chosen == "held_back" and row.key not in self.held_back:
                continue
            if chosen == "new" and not self.is_new(row.key):
                continue
            rows.append(row)
        return rows

    def fill_table(self) -> None:
        """Show the visible rows, keeping the cursor on the same package where possible."""
        table = self.query_one("#package-table", DataTable)
        selected = self.selected_key()
        table.clear()
        for row in self.visible_rows():
            settings = self.app.config.package(row.key)
            # Plain Text, because Rich would read "[x]" as a style tag and hide it.
            mark = Text("[x]" if settings.checked and not settings.always_skip else "[ ]")
            table.add_row(
                mark,
                row.source,
                row.name,
                row.current,
                row.latest or "",
                self.status(row),
                key=row.key,
            )
        if selected is not None and selected in table.rows:
            table.move_cursor(row=table.get_row_index(selected))

    def selected_key(self) -> str | None:
        table = self.query_one("#package-table", DataTable)
        if table.row_count == 0:
            return None
        return table.coordinate_to_cell_key(table.cursor_coordinate).row_key.value

    def on_input_changed(self, event: Input.Changed) -> None:
        self.fill_table()

    def on_select_changed(self, event: Select.Changed) -> None:
        self.fill_table()

    # Changing package settings

    def settings_for(self, key: str) -> PackageSettings:
        """This package's saved settings, added to the config if it had none yet."""
        config = self.app.config
        return config.packages.setdefault(key, config.package(key))

    def action_toggle(self) -> None:
        if (key := self.selected_key()) is None:
            return
        settings = self.settings_for(key)
        settings.checked = not settings.checked
        self.app.save_config()
        self.fill_table()

    def action_toggle_source(self) -> None:
        """Check every package from the selected one's source, or uncheck them if all are."""
        if (key := self.selected_key()) is None:
            return
        source = key.split(":", 1)[0]
        keys = [row.key for row in self.rows if row.source == source]
        check = not all(self.app.config.package(k).checked for k in keys)
        for k in keys:
            self.settings_for(k).checked = check
        self.app.save_config()
        self.fill_table()

    def on_data_table_row_selected(self, event: DataTable.RowSelected) -> None:
        key = event.row_key.value
        row = next(row for row in self.rows if row.key == key)
        self.app.push_screen(
            PackageScreen(row, self.settings_for(key), self.held_back.get(key)),
            callback=lambda changed: self.after_package_screen(changed),
        )

    def after_package_screen(self, changed: bool | None) -> None:
        if changed:
            self.app.save_config()
        self.fill_table()

    # Building a fresh list

    def action_refresh_list(self) -> None:
        self.refresh_list()

    @work(exclusive=True)
    async def refresh_list(self) -> None:
        """Build a fresh package list in the background, then show it."""
        status = self.query_one("#status", Label)
        status.update("Looking for updates...")
        process = await asyncio.create_subprocess_exec(
            *refresh_command(),
            stdin=asyncio.subprocess.DEVNULL,
            stdout=asyncio.subprocess.DEVNULL,
            stderr=asyncio.subprocess.DEVNULL,
        )
        await process.wait()
        self.load_rows()
        status.update("" if process.returncode == 0 else "Could not refresh the list. See the log.")
