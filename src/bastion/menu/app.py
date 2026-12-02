"""The menu you open with `bastion`. Each tab is one screen from its own file.

The menu only reads and writes Bastion's saved files. It never runs brew or npm itself.
"""

from __future__ import annotations

from textual.app import App, ComposeResult
from textual.widgets import Footer, Header, TabbedContent, TabPane

from bastion.menu.history import HistoryPane
from bastion.menu.home import HomePane
from bastion.menu.packages import PackagesPane
from bastion.menu.schedule import SchedulePane
from bastion.menu.security import SecurityPane
from bastion.menu.settings import SettingsPane
from bastion.store.config import Config, load_config, save_config
from bastion.store.paths import Paths


class BastionApp(App):
    TITLE = "Bastion"
    SUB_TITLE = "Keeps your Mac up to date"
    BINDINGS = [("q", "quit", "Quit")]
    CSS = """
    TabPane {
        padding: 1 2;
    }
    """

    def __init__(self, paths: Paths) -> None:
        super().__init__()
        self.paths = paths
        self.config: Config = load_config(paths.config)

    def compose(self) -> ComposeResult:
        yield Header()
        with TabbedContent():
            with TabPane("Home", id="home"):
                yield HomePane()
            with TabPane("Packages", id="packages"):
                yield PackagesPane()
            with TabPane("Schedule", id="schedule"):
                yield SchedulePane()
            with TabPane("Security", id="security"):
                yield SecurityPane()
            with TabPane("Settings", id="settings"):
                yield SettingsPane()
            with TabPane("History", id="history"):
                yield HistoryPane()
        yield Footer()

    def save_config(self) -> None:
        """Save the settings after any change, so the next run uses them."""
        save_config(self.paths.config, self.config)
