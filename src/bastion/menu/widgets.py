"""Small widgets shared by more than one screen."""

from __future__ import annotations

from rich.text import Text
from textual.widgets import DataTable, Switch

from bastion.menu.theme import FOREGROUND, GREEN, GREEN_BRIGHT, GREEN_DIM, MUTED, PANEL_LIGHT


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
    """An on and off switch drawn as a solid bar with a block knob.

    Off, the knob sits on the left in gray on a dark bar. On, it slides to the right
    and the bar fills in dim green behind a bright green knob. The knob turns brighter
    while the switch has focus or the mouse is over it.
    """

    TRACK_WIDTH = 6
    KNOB_WIDTH = 2

    def render(self) -> Text:
        # The knob moves along the bar as the switch animates between off and on.
        room = self.TRACK_WIDTH - self.KNOB_WIDTH
        knob_at = round(self._slider_position * room)
        bar = GREEN_DIM if self.value else PANEL_LIGHT
        knob = GREEN if self.value else MUTED
        if self.has_focus or self.mouse_hover:
            knob = GREEN_BRIGHT if self.value else FOREGROUND
        text = Text()
        text.append(" " * knob_at, style=f"on {bar}")
        text.append("█" * self.KNOB_WIDTH, style=f"{knob} on {bar}")
        text.append(" " * (room - knob_at), style=f"on {bar}")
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
