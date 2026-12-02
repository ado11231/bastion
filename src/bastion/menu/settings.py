"""Settings screen: how new packages are handled, and cleanup."""

from __future__ import annotations

from textual.app import ComposeResult
from textual.containers import Horizontal, Vertical
from textual.widgets import Label, RadioButton, RadioSet, Switch

from bastion.store.config import NewPackages


class SettingsPane(Vertical):
    DEFAULT_CSS = """
    SettingsPane RadioSet {
        margin-bottom: 1;
    }
    SettingsPane Horizontal {
        height: auto;
    }
    SettingsPane Switch {
        margin-right: 2;
    }
    SettingsPane #cleanup-label {
        padding-top: 1;
    }
    """

    def compose(self) -> ComposeResult:
        config = self.app.config
        yield Label("When you install something new")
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
        with Horizontal():
            yield Switch(value=config.cleanup, id="cleanup")
            yield Label("Delete old downloads and versions after updating", id="cleanup-label")

    def on_radio_set_changed(self, event: RadioSet.Changed) -> None:
        self.app.config.new_packages = NewPackages(event.pressed.id)
        self.app.save_config()

    def on_switch_changed(self, event: Switch.Changed) -> None:
        self.app.config.cleanup = event.value
        self.app.save_config()
