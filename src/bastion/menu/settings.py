"""Settings sections on the Home screen: strictness, new packages and cleanup."""

from __future__ import annotations

from textual.app import ComposeResult
from textual.containers import Horizontal, Vertical
from textual.widgets import RadioButton, RadioSet, Static, Switch

from bastion.menu.widgets import Toggle
from bastion.store.config import NewPackages, Strictness


class SettingsPane(Vertical):
    def compose(self) -> ComposeResult:
        config = self.app.config
        with Vertical(classes="section") as strictness_box:
            strictness_box.border_title = "Strictness"
            yield Static("Hold back a tool's update when its new version has:", classes="hint")
            with RadioSet(id="strictness"):
                yield RadioButton(
                    "Critical flaws only",
                    config.strictness is Strictness.CRITICAL,
                    id="critical",
                )
                yield RadioButton(
                    "Critical or High flaws",
                    config.strictness is Strictness.HIGH,
                    id="high",
                )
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
        if event.radio_set.id == "strictness":
            self.app.config.strictness = Strictness(event.pressed.id)
        else:
            self.app.config.new_packages = NewPackages(event.pressed.id)
        self.app.save_config()

    def on_switch_changed(self, event: Switch.Changed) -> None:
        # Stop here so the Home screen's own on and off switch handler does not see it.
        event.stop()
        self.app.config.cleanup = event.value
        self.app.save_config()
