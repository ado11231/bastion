"""Security screen: strictness, held back updates and overrides."""

from __future__ import annotations

from textual.app import ComposeResult
from textual.containers import Vertical
from textual.widgets import DataTable, Label, RadioButton, RadioSet

from bastion.menu.package import PackageScreen
from bastion.store.config import Strictness
from bastion.store.packages import PackageRow, load_packages
from bastion.store.state import load_state


class SecurityPane(Vertical):
    BINDINGS = [("d", "remove_override", "Remove override")]
    DEFAULT_CSS = """
    SecurityPane RadioSet {
        margin-bottom: 1;
    }
    SecurityPane DataTable {
        height: auto;
        max-height: 10;
        margin-bottom: 1;
    }
    SecurityPane .hint {
        color: $text-muted;
    }
    """

    def compose(self) -> ComposeResult:
        strictness = self.app.config.strictness
        yield Label("Hold back updates whose new version has")
        with RadioSet(id="strictness"):
            yield RadioButton(
                "Critical flaws only", strictness is Strictness.CRITICAL, id="critical"
            )
            yield RadioButton("Critical or High flaws", strictness is Strictness.HIGH, id="high")

        yield Label("Held back updates")
        held = DataTable(cursor_type="row", id="held-back-table")
        held.add_columns("Package", "Version", "Why")
        yield held
        yield Label("Press enter on one to install it anyway.", classes="hint")

        yield Label("\nOverrides")
        overrides = DataTable(cursor_type="row", id="overrides-table")
        overrides.add_columns("Package", "Installs", "Until")
        yield overrides
        yield Label("Press d on one to remove it.", classes="hint")

    def on_show(self) -> None:
        # Other tabs can hold back or override packages, so read again each time.
        self.fill_tables()

    def fill_tables(self) -> None:
        held = self.query_one("#held-back-table", DataTable)
        held.clear()
        for key, details in load_state(self.app.paths.state).held_back.items():
            held.add_row(key, details["version"], details["reason"], key=key)

        overrides = self.query_one("#overrides-table", DataTable)
        overrides.clear()
        for key, settings in sorted(self.app.config.packages.items()):
            if settings.override is not None:
                until = str(settings.override.until or "no end date")
                overrides.add_row(key, settings.override.version, until, key=key)

    def on_radio_set_changed(self, event: RadioSet.Changed) -> None:
        self.app.config.strictness = Strictness(event.pressed.id)
        self.app.save_config()

    def on_data_table_row_selected(self, event: DataTable.RowSelected) -> None:
        """Open a held back update's settings, where it can be overridden."""
        if event.data_table.id != "held-back-table":
            return
        key = event.row_key.value
        rows = {row.key: row for row in load_packages(self.app.paths.packages)}
        source, name = key.split(":", 1)
        row = rows.get(key) or PackageRow(key, source, name, "")
        config = self.app.config
        settings = config.packages.setdefault(key, config.package(key))
        held_back = load_state(self.app.paths.state).held_back.get(key)
        self.app.push_screen(PackageScreen(row, settings, held_back), self.after_package_screen)

    def after_package_screen(self, changed: bool | None) -> None:
        if changed:
            self.app.save_config()
        self.fill_tables()

    def action_remove_override(self) -> None:
        table = self.query_one("#overrides-table", DataTable)
        if not table.has_focus or table.row_count == 0:
            return
        key = table.coordinate_to_cell_key(table.cursor_coordinate).row_key.value
        self.app.config.packages[key].override = None
        self.app.save_config()
        self.fill_tables()
