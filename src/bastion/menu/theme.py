"""The menu's colors, and helpers that color text the same way on every screen.

Each color means one thing everywhere: green is updated or fine, yellow is held back,
red is harmful or failed, blue is new or for information, and purple marks titles.
"""

from __future__ import annotations

from rich.text import Text
from textual.theme import Theme

BACKGROUND = "#1e2024"
SURFACE = "#25282d"
PANEL = "#2d3138"
PANEL_LIGHT = "#454b55"
FOREGROUND = "#d7dae0"
MUTED = "#7f848e"

BLUE = "#61afef"
ORANGE = "#d19a66"
GREEN = "#98c379"
GREEN_DIM = "#3e5035"
GREEN_BRIGHT = "#b5e09a"
YELLOW = "#e5c07b"
RED = "#e06c75"
PURPLE = "#c678dd"

BASTION_THEME = Theme(
    name="bastion",
    primary=BLUE,
    secondary=MUTED,
    accent=PURPLE,
    warning=YELLOW,
    error=RED,
    success=GREEN,
    foreground=FOREGROUND,
    background=BACKGROUND,
    surface=SURFACE,
    panel=PANEL,
    dark=True,
    # The key line at the bottom sits on the plain background, not a lighter strip.
    variables={
        "footer-background": BACKGROUND,
        "footer-description-foreground": MUTED,
    },
)

# The color of each package status in the Packages list.
STATUS_COLORS = {"held back": YELLOW, "harmful": f"bold {RED}", "new": BLUE}

# The color of each flaw rating, most serious first.
RATING_COLORS = {"critical": f"bold {RED}", "high": ORANGE, "medium": YELLOW, "low": MUTED}

# The color of each run outcome, in the order they are shown.
OUTCOME_COLORS = {"updated": GREEN, "held back": YELLOW, "skipped": MUTED, "failed": RED}


def colored(text: str, style: str) -> Text:
    return Text(text, style=style)


def muted(text: str) -> Text:
    return Text(text, style=MUTED)


def reason_text(reason: str) -> Text:
    """Color a held back reason such as "GHSA-1 high, CVE-2 critical" by each rating."""
    result = Text()
    for index, part in enumerate(reason.split(", ")):
        if index:
            result.append(", ")
        flaw_id, _, rating = part.rpartition(" ")
        if flaw_id and rating in RATING_COLORS:
            result.append(f"{flaw_id} ")
            result.append(rating, style=RATING_COLORS[rating])
        elif part.endswith("harmful"):
            result.append(part, style=f"bold {RED}")
        else:
            result.append(part)
    return result


def count_text(count: int, outcome: str) -> Text:
    """A count in its outcome's color, or a muted dash when it is zero."""
    if count == 0:
        return muted("-")
    return colored(str(count), OUTCOME_COLORS[outcome])
