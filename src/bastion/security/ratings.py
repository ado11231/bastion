"""How serious a flaw is, read from an OSV record."""

from __future__ import annotations

import logging
from enum import IntEnum
from typing import Any

from cvss import CVSS3, CVSS4
from cvss.exceptions import CVSSError

log = logging.getLogger(__name__)


class Rating(IntEnum):
    """A flaw's rating. Higher is more serious, so ratings compare with < and >."""

    LOW = 1
    MEDIUM = 2
    HIGH = 3
    CRITICAL = 4

    def __str__(self) -> str:
        return self.name.lower()


# GitHub advisories say "MODERATE" where CVSS says "Medium". CVSS "None" is a score of 0.
RATING_WORDS = {
    "low": Rating.LOW,
    "none": Rating.LOW,
    "medium": Rating.MEDIUM,
    "moderate": Rating.MEDIUM,
    "high": Rating.HIGH,
    "critical": Rating.CRITICAL,
}


def rating_from_word(word: str | None) -> Rating | None:
    return RATING_WORDS.get((word or "").strip().lower())


def rating_from_vector(kind: str, vector: str) -> Rating | None:
    """Work out a rating from a CVSS vector such as "CVSS:3.1/AV:N/AC:L/...".

    CVSS version 2 vectors are old and rare in OSV, so they are not read.
    """
    try:
        if kind == "CVSS_V3":
            return rating_from_word(CVSS3(vector).severities()[0])
        if kind == "CVSS_V4":
            return rating_from_word(CVSS4(vector).severity)
    except CVSSError as error:
        log.warning("could not read CVSS vector %r: %s", vector, error)
    return None


def rating_from_osv(record: dict[str, Any]) -> Rating | None:
    """The rating of one OSV flaw record, or None if it has none.

    The GitHub advisory rating is used first, because a person reviewed it. If that is
    missing, the rating is worked out from the CVSS vector.
    """
    database_specific = record.get("database_specific") or {}
    if rating := rating_from_word(database_specific.get("severity")):
        return rating
    for severity in record.get("severity", []):
        if rating := rating_from_vector(severity.get("type", ""), severity.get("score", "")):
            return rating
    return None
