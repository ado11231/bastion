"""Works out whether a run is due."""

from __future__ import annotations

from datetime import datetime, timedelta

from bastion.store.config import Schedule


def next_due(last_finished: datetime | None, schedule: Schedule) -> datetime | None:
    """Return when the next run is due, or None if no run has ever finished.

    The next run is `every_days` after the day of the last finished run, at the set
    time. A run that happened late (because the Mac was off) moves the next one along.
    """
    if last_finished is None:
        return None
    day = last_finished.astimezone().date() + timedelta(days=schedule.every_days)
    # Build a local clock time first, then attach the time zone in effect on that day.
    # This keeps 9:00 at 9:00 across daylight saving changes.
    return datetime.combine(day, schedule.at).astimezone()


def is_due(last_finished: datetime | None, schedule: Schedule, now: datetime | None = None) -> bool:
    """Return True if a run should happen now."""
    due = next_due(last_finished, schedule)
    if due is None:
        return True
    return (now or datetime.now().astimezone()) >= due
