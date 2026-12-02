"""Package screen: the settings for one package, opened from the Packages list."""

from __future__ import annotations

from datetime import date

from rich.text import Text
from textual.app import ComposeResult
from textual.binding import Binding
from textual.containers import Horizontal, VerticalScroll
from textual.screen import ModalScreen
from textual.widgets import Button, Checkbox, Input, Static

from bastion.menu.theme import GREEN, RED, YELLOW, muted, reason_text
from bastion.store.config import Override, PackageSettings
from bastion.store.packages import PackageRow


def parse_until(text: str) -> date | None:
    """Read an end date typed as YYYY-MM-DD. Empty means no end date.

    Raises ValueError if the text is not a date.
    """
    text = text.strip()
    return date.fromisoformat(text) if text else None


class PackageScreen(ModalScreen[bool]):
    """Changes `settings` in place. Closes with True if anything changed."""

    AUTO_FOCUS = "#checked"

    BINDINGS = [
        ("escape", "close", "Close"),
        # Arrow keys move between the checkboxes, the date box and the buttons.
        Binding("down", "app.focus_next", "Next", show=False),
        Binding("up", "app.focus_previous", "Previous", show=False),
    ]

    def __init__(
        self, row: PackageRow, settings: PackageSettings, held_back: dict[str, str] | None
    ) -> None:
        super().__init__()
        self.row = row
        self.settings = settings
        self.held_back = held_back
        self.changed = False

    def compose(self) -> ComposeResult:
        row, settings = self.row, self.settings
        # The box only scrolls when the screen is short. It never takes focus itself,
        # so the arrow keys move between the controls inside it.
        with VerticalScroll(id="package-box", can_focus=False) as box:
            box.border_title = f"{row.name} ({row.source})"
            versions = Text.assemble("You have ", row.current or "an unknown version")
            if row.latest:
                versions.append(", and ")
                versions.append(row.latest, style=GREEN)
                versions.append(" is out")
            yield Static(versions, id="versions")

            yield Checkbox("Update this package", settings.checked, id="checked", compact=True)
            yield Checkbox(
                "Version lock: stay on the current main version",
                settings.version_lock,
                id="lock",
                compact=True,
            )
            yield Checkbox("Always skip", settings.always_skip, id="skip", compact=True)

            if self.held_back:
                held = Text(f"{self.held_back['version']} is held back: ", style=YELLOW)
                held.append_text(reason_text(self.held_back["reason"]))
                yield Static(held, id="held-back-info")
                if "harmful" in self.held_back["reason"]:
                    yield Static(
                        Text("This package is marked as harmful and is never installed.", RED)
                    )
                else:
                    yield from self.compose_override()

            with Horizontal(classes="row"):
                yield Button("Done", id="done", variant="primary")

    def compose_override(self) -> ComposeResult:
        """The controls to install a held back version anyway."""
        override = self.settings.override
        if override is not None:
            until = f" until {override.until}" if override.until else ""
            yield Static(muted(f"Override set: installs {override.version}{until}."))
        with Horizontal(classes="row"):
            yield Input(placeholder="End date YYYY-MM-DD", id="until")
            yield Button("Install anyway", id="override", variant="warning")
            if override is not None:
                yield Button("Remove override", id="remove-override")

    def on_checkbox_changed(self, event: Checkbox.Changed) -> None:
        name = {"checked": "checked", "lock": "version_lock", "skip": "always_skip"}[
            event.checkbox.id
        ]
        setattr(self.settings, name, event.value)
        self.changed = True

    def on_button_pressed(self, event: Button.Pressed) -> None:
        if event.button.id == "override":
            try:
                until = parse_until(self.query_one("#until", Input).value)
            except ValueError:
                self.notify("Type the end date as YYYY-MM-DD, or leave it empty.", severity="error")
                return
            self.settings.override = Override(self.held_back["version"], until)
            self.changed = True
            self.notify(f"{self.held_back['version']} will install at the next run.")
            self.dismiss(True)
        elif event.button.id == "remove-override":
            self.settings.override = None
            self.changed = True
            self.dismiss(True)
        else:
            self.dismiss(self.changed)

    def action_close(self) -> None:
        self.dismiss(self.changed)
