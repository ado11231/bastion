"""The menu you open with `bastion`. Each tab is one screen from its own file.

The menu only reads and writes Bastion's saved files. It never runs brew or npm itself.
"""

from __future__ import annotations

import sys

from textual.app import App, ComposeResult
from textual.widgets import Footer, TabbedContent, TabPane

from bastion.menu.history import HistoryPane
from bastion.menu.home import HomePane
from bastion.menu.packages import PackagesPane
from bastion.menu.schedule import SchedulePane
from bastion.menu.security import SecurityPane
from bastion.menu.settings import SettingsPane
from bastion.menu.theme import BACKGROUND, BASTION_THEME
from bastion.store.config import Config, load_config, save_config
from bastion.store.paths import Paths

# Escape codes that set and then restore the terminal window's own background.
# A terminal keeps a strip of padding around its text that no app can draw on, so
# without these that strip stays the terminal's usual color around the menu.
# Terminals that do not support them simply ignore them.
SET_TERMINAL_BACKGROUND = f"\033]11;{BACKGROUND}\007"
RESET_TERMINAL_BACKGROUND = "\033]111\007"


class BastionApp(App):
    TITLE = "Bastion"
    CSS_PATH = "bastion.tcss"
    BINDINGS = [("q", "quit", "Quit")]

    def __init__(self, paths: Paths) -> None:
        super().__init__()
        self.paths = paths
        self.config: Config = load_config(paths.config)
        self.register_theme(BASTION_THEME)
        self.theme = BASTION_THEME.name

    def compose(self) -> ComposeResult:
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


def run_menu(paths: Paths) -> None:
    """Open the menu, with the whole terminal window in the menu's background color."""
    terminal = sys.stdout.isatty()
    if terminal:
        sys.stdout.write(SET_TERMINAL_BACKGROUND)
        sys.stdout.flush()
    try:
        BastionApp(paths).run()
    finally:
        if terminal:
            sys.stdout.write(RESET_TERMINAL_BACKGROUND)
            sys.stdout.flush()
