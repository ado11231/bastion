"""Small JSON requests to the web, for PyPI, npm and OSV lookups."""

from __future__ import annotations

import json
import urllib.request
from typing import Any

TIMEOUT_SECONDS = 30
USER_AGENT = "bastion"


def fetch_json(url: str, body: Any = None) -> Any:
    """GET a URL, or POST `body` as JSON when given, and return the JSON answer.

    Raises OSError (which includes urllib's URLError and HTTPError) when the request
    fails, and ValueError when the answer is not JSON.
    """
    headers = {"User-Agent": USER_AGENT, "Accept": "application/json"}
    data = None
    if body is not None:
        data = json.dumps(body).encode()
        headers["Content-Type"] = "application/json"
    request = urllib.request.Request(url, data=data, headers=headers)
    with urllib.request.urlopen(request, timeout=TIMEOUT_SECONDS) as response:
        return json.load(response)


def is_online(url: str = "https://formulae.brew.sh") -> bool:
    """Return True if a known website answers, so a run does not start without internet."""
    request = urllib.request.Request(url, method="HEAD", headers={"User-Agent": USER_AGENT})
    try:
        with urllib.request.urlopen(request, timeout=10):
            return True
    except OSError:
        return False
