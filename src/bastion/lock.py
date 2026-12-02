"""Makes sure only one run happens at a time.

The lock is an `flock` on bastion.lock. macOS releases it when the process ends,
even after a crash, so a stale lock cannot happen and needs no clean-up.
"""

from __future__ import annotations

import fcntl
import os
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path


class AlreadyRunning(Exception):
    """Another run holds the lock."""


@contextmanager
def run_lock(path: Path) -> Iterator[None]:
    """Hold the run lock for the duration of the `with` block.

    Raises AlreadyRunning straight away if another run holds it.
    """
    path.parent.mkdir(parents=True, exist_ok=True)
    fd = os.open(path, os.O_RDWR | os.O_CREAT, 0o644)
    try:
        try:
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise AlreadyRunning(str(path)) from None

        # The PID is only for people reading the file. The flock is the real lock.
        os.ftruncate(fd, 0)
        os.write(fd, f"{os.getpid()}\n".encode())
        yield
    finally:
        os.close(fd)  # closing the file releases the flock


def is_running(path: Path) -> bool:
    """Return True if a run holds the lock right now. Used by the menu to show progress."""
    try:
        with run_lock(path):
            return False
    except AlreadyRunning:
        return True
