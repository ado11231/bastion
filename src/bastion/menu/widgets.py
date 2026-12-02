"""Small widgets shared by more than one screen."""

from __future__ import annotations

from rich.text import Text
from textual.widgets import DataTable, Switch

from bastion.menu.theme import FOREGROUND, GREEN, MUTED, PANEL_LIGHT


class RowTable(DataTable):
    """A table that moves by whole rows and leaves left and right free.

    A normal DataTable takes the left and right keys even when it only moves by rows,
    where they do nothing. Leaving them free lets them switch tabs instead.
    """

    inherit_bindings = False
    BINDINGS = [binding for binding in DataTable.BINDINGS if binding.key not in ("left", "right")]

    def __init__(self, **kwargs) -> None:
        super().__init__(cursor_type="row", **kwargs)


class Toggle(Switch):
    """An on and off switch drawn as a small slider: a round knob on a thin line.

    Off, the knob sits on the left in gray. On, it slides to the right and the line
    behind it fills in green. The knob turns brighter while the switch has focus.
    """

    TRACK_WIDTH = 5

    def render(self) -> Text:
        # The knob moves across the track as the switch animates between off and on.
        knob_at = round(self._slider_position * (self.TRACK_WIDTH - 1))
        filled = GREEN if self.value else MUTED
        knob = filled
        if self.has_focus or self.mouse_hover:
            knob = f"bold {GREEN}" if self.value else f"bold {FOREGROUND}"
        text = Text()
        text.append("━" * knob_at, style=filled)
        text.append("●", style=knob)
        text.append("━" * (self.TRACK_WIDTH - 1 - knob_at), style=PANEL_LIGHT)
        return text

    # Draw again when focus or the mouse arrives or leaves, so the knob's color follows.
    def on_focus(self) -> None:
        self.refresh()

    def on_blur(self) -> None:
        self.refresh()

    def on_enter(self) -> None:
        self.refresh()

    def on_leave(self) -> None:
        self.refresh()

    def get_content_width(self, container, viewport) -> int:
        return self.TRACK_WIDTH

    def get_content_height(self, container, viewport, width) -> int:
        return 1
