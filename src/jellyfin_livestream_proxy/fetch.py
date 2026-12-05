# SPDX-License-Identifier: AGPL-3.0-or-later
"""A small JSON over HTTP helper on top of urllib, easy to replace in tests."""

from __future__ import annotations

import json
import urllib.error
import urllib.parse
import urllib.request
from typing import Any, Callable

from . import __version__

USER_AGENT = f"jellyfin-livestream-proxy/{__version__}"


class HttpError(Exception):
    def __init__(self, status: int, message: str):
        super().__init__(f"HTTP {status}: {message}")
        self.status = status


# (method, url, headers, body) -> (status, parsed JSON or None)
Transport = Callable[[str, str, dict, bytes | None], tuple[int, Any]]


def urllib_transport(method: str, url: str, headers: dict, body: bytes | None) -> tuple[int, Any]:
    request = urllib.request.Request(url, data=body, method=method,
                                     headers={"User-Agent": USER_AGENT, **headers})
    try:
        with urllib.request.urlopen(request, timeout=15) as response:
            raw = response.read()
            status = response.status
    except urllib.error.HTTPError as exc:
        raw = exc.read()
        status = exc.code
    except (urllib.error.URLError, OSError) as exc:
        reason = getattr(exc, "reason", exc)
        raise HttpError(0, f"{urllib.parse.urlsplit(url).netloc}: {reason}") from None
    if not raw:
        return status, None
    try:
        return status, json.loads(raw)
    except ValueError:
        return status, None
