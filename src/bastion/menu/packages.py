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
from textual.binding import Binding
from textual.containers import Horizontal, Vertical
from textual.widgets import DataTable, Input, Select

from bastion.menu.package import PackageScreen
from bastion.menu.theme import GREEN, STATUS_COLORS, colored, muted
from bastion.menu.widgets import RowTable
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
        # The list handles its own arrow keys. From the search box or filter, down
        # moves into the list.
        Binding("down", "focus_list", "Go to list", show=False),
    ]

    def __init__(self) -> None:
        super().__init__()
        self.rows: list[PackageRow] = []
        self.held_back: dict[str, dict[str, str]] = {}
        self.refreshing = False

    def compose(self) -> ComposeResult:
        with Horizontal(id="package-toolbar"):
            yield Input(placeholder="Search by name", id="search")
            yield Select(FILTERS, value="all", allow_blank=False, id="filter")
        with Vertical(id="package-list", classes="section") as package_list:
            package_list.border_title = "Packages"
            table = RowTable(zebra_stripes=True, id="package-table")
            table.add_columns("", "Source", "Name", "Current", "Latest", "Status")
            yield table

    def on_mount(self) -> None:
        self.load_rows()
        self.refresh_list()

    def on_show(self) -> None:
        # Settings and Security can change what is new or held back, so show it again.
        self.fill_table()
        # Focus the list, so the arrow keys work and its keys show in the footer.
        self.action_focus_list()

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

    def show_summary(self) -> None:
        """Sum up the whole list along the bottom of its box."""
        if self.refreshing:
            summary = "Looking for updates..."
        else:
            updates = sum(1 for row in self.rows if row.latest)
            summary = f"{len(self.rows)} packages, {updates} with updates"
            if self.held_back:
                summary += f", {len(self.held_back)} held back"
        self.query_one("#package-list").border_subtitle = summary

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
            checked = settings.checked and not settings.always_skip
            # Text, because Rich would read a plain "[x]" string as a style tag and hide it.
            mark = colored("[x]", GREEN) if checked else muted("[ ]")
            status = self.status(row)
            table.add_row(
                mark,
                muted(row.source),
                Text(row.name, style="bold" if row.latest else ""),
                row.current,
                colored(row.latest, GREEN) if row.latest else "",
                colored(status, STATUS_COLORS[status]) if status else "",
                key=row.key,
            )
        if selected is not None and selected in table.rows:
            table.move_cursor(row=table.get_row_index(selected))
        self.show_summary()

    def selected_key(self) -> str | None:
        table = self.query_one("#package-table", DataTable)
        if table.row_count == 0:
            return None
        return table.coordinate_to_cell_key(table.cursor_coordinate).row_key.value

    def on_input_changed(self, event: Input.Changed) -> None:
        self.fill_table()

    def on_input_submitted(self, event: Input.Submitted) -> None:
        self.action_focus_list()

    def action_focus_list(self) -> None:
        self.query_one("#package-table", DataTable).focus()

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
        self.refreshing = True
        self.show_summary()
        process = await asyncio.create_subprocess_exec(
            *refresh_command(),
            stdin=asyncio.subprocess.DEVNULL,
            stdout=asyncio.subprocess.DEVNULL,
            stderr=asyncio.subprocess.DEVNULL,
        )
        await process.wait()
        self.refreshing = False
        self.load_rows()
        if process.returncode != 0:
            self.notify("Could not refresh the list. See the log.", severity="error")
