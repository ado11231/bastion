"""Small widgets shared by more than one screen."""

from __future__ import annotations

from textual.widgets import DataTable


class RowTable(DataTable):
    """A table that moves by whole rows and leaves left and right free.

    A normal DataTable takes the left and right keys even when it only moves by rows,
    where they do nothing. Leaving them free lets them switch tabs instead.
    """

    inherit_bindings = False
    BINDINGS = [binding for binding in DataTable.BINDINGS if binding.key not in ("left", "right")]

    def __init__(self, **kwargs) -> None:
        super().__init__(cursor_type="row", **kwargs)
