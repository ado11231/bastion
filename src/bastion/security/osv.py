"""Looks up known flaws in OSV, the free public list of flaws at osv.dev."""

from __future__ import annotations

from typing import Any

from bastion.web import fetch_json

API = "https://api.osv.dev/v1"
# OSV accepts up to 1000 queries in one batch request.
BATCH_SIZE = 1000


def package_query(ecosystem: str, name: str, version: str) -> dict[str, Any]:
    """One OSV query. For GIT the name is the repo URL and the version is a tag."""
    return {"package": {"ecosystem": ecosystem, "name": name}, "version": version}


def query_batch(queries: list[dict[str, Any]]) -> list[list[str]]:
    """Look up many package versions at once and return the flaw IDs for each, in order.

    The batch answer only holds IDs. Use `fetch_flaw` for a flaw's details.
    Raises OSError or ValueError if OSV cannot be reached or answers badly.
    """
    flaw_ids: list[list[str]] = []
    for start in range(0, len(queries), BATCH_SIZE):
        answer = fetch_json(f"{API}/querybatch", {"queries": queries[start : start + BATCH_SIZE]})
        results = answer["results"]
        if len(results) != len(queries[start : start + BATCH_SIZE]):
            raise ValueError("OSV returned a different number of results than queries")
        flaw_ids.extend([vuln["id"] for vuln in result.get("vulns", [])] for result in results)
    return flaw_ids


def fetch_flaw(flaw_id: str) -> dict[str, Any]:
    """The full OSV record of one flaw, which holds its rating."""
    return fetch_json(f"{API}/vulns/{flaw_id}")
