"""Settings screen: how new packages are handled, and cleanup."""

from __future__ import annotations

from textual.app import ComposeResult
from textual.containers import Horizontal, Vertical
from textual.widgets import RadioButton, RadioSet, Static, Switch

from bastion.menu.widgets import Toggle
from bastion.store.config import NewPackages


class SettingsPane(Vertical):
    def compose(self) -> ComposeResult:
        config = self.app.config
        with Vertical(classes="section") as new_box:
            new_box.border_title = "Additions"
            yield Static("When you install something new:", classes="hint")
            with RadioSet(id="new-packages"):
                yield RadioButton(
                    "Include it: check and update it from then on",
                    config.new_packages is NewPackages.INCLUDE,
                    id="include",
                )
                yield RadioButton(
                    "Ask: show it as new and leave it unchecked",
                    config.new_packages is NewPackages.ASK,
                    id="ask",
                )
        with Vertical(classes="section") as cleanup_box:
            cleanup_box.border_title = "Cleanup"
            with Horizontal(classes="switch-row"):
                yield Toggle(value=config.cleanup, id="cleanup")
                yield Static("Delete old downloads and versions after updating")

    def on_radio_set_changed(self, event: RadioSet.Changed) -> None:
        self.app.config.new_packages = NewPackages(event.pressed.id)
        self.app.save_config()

    def on_switch_changed(self, event: Switch.Changed) -> None:
        self.app.config.cleanup = event.value
        self.app.save_config()
