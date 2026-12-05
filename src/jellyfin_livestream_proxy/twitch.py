# SPDX-License-Identifier: AGPL-3.0-or-later
"""Read stream and channel information from the Twitch Helix API.

Uses an app access token (client credentials), so no user login is needed.
"""

from __future__ import annotations

import logging
import threading
import time
import urllib.parse
from dataclasses import dataclass
from datetime import datetime

from .fetch import HttpError, Transport, urllib_transport

log = logging.getLogger(__name__)

TOKEN_URL = "https://id.twitch.tv/oauth2/token"
API_URL = "https://api.twitch.tv/helix"
BATCH = 100  # Helix accepts up to 100 logins per request


@dataclass(frozen=True)
class Stream:
    login: str
    title: str
    game: str
    started_at: datetime
    viewers: int


@dataclass(frozen=True)
class User:
    login: str
    display_name: str
    image_url: str


def _parse_time(text: str) -> datetime:
    return datetime.fromisoformat(text.replace("Z", "+00:00"))


class TwitchClient:
    def __init__(self, client_id: str, client_secret: str, transport: Transport = urllib_transport):
        self._client_id = client_id
        self._client_secret = client_secret
        self._transport = transport
        self._token = ""
        self._token_expires = 0.0
        self._lock = threading.Lock()

    def _get_token(self, renew: bool = False) -> str:
        with self._lock:
            if self._token and not renew and time.monotonic() < self._token_expires:
                return self._token
            body = urllib.parse.urlencode({
                "client_id": self._client_id,
                "client_secret": self._client_secret,
                "grant_type": "client_credentials",
            }).encode()
            status, data = self._transport(
                "POST", TOKEN_URL, {"Content-Type": "application/x-www-form-urlencoded"}, body)
            if status != 200 or not isinstance(data, dict) or "access_token" not in data:
                message = data.get("message") if isinstance(data, dict) else None
                raise HttpError(status, f"Twitch login failed: {message or 'check the client ID and secret'}")
            self._token = data["access_token"]
            # renew a minute early
            self._token_expires = time.monotonic() + max(60, int(data.get("expires_in", 3600)) - 60)
            log.info("Twitch: got a new app access token")
            return self._token

    def _get(self, path: str, params: list[tuple[str, str]]) -> list[dict]:
        url = f"{API_URL}/{path}?{urllib.parse.urlencode(params)}"
        for attempt in (1, 2):
            headers = {"Client-ID": self._client_id,
                       "Authorization": f"Bearer {self._get_token(renew=attempt == 2)}"}
            status, data = self._transport("GET", url, headers, None)
            if status == 401 and attempt == 1:
                continue  # token expired or revoked: get a new one once
            if status != 200 or not isinstance(data, dict):
                message = data.get("message") if isinstance(data, dict) else None
                raise HttpError(status, f"Twitch API /{path}: {message or 'unexpected answer'}")
            return list(data.get("data") or [])
        raise HttpError(401, "Twitch API: token rejected")

    def streams(self, logins: list[str]) -> dict[str, Stream]:
        """Return the live streams among ``logins``; offline channels are missing."""
        result: dict[str, Stream] = {}
        for i in range(0, len(logins), BATCH):
            batch = logins[i:i + BATCH]
            params = [("user_login", login) for login in batch] + [("first", str(BATCH))]
            for item in self._get("streams", params):
                login = str(item.get("user_login", "")).lower()
                if item.get("type") not in (None, "live") or not login:
                    continue
                try:
                    started = _parse_time(item["started_at"])
                except (KeyError, ValueError):
                    started = datetime.now().astimezone()
                result[login] = Stream(
                    login=login,
                    title=str(item.get("title") or ""),
                    game=str(item.get("game_name") or ""),
                    started_at=started,
                    viewers=int(item.get("viewer_count") or 0),
                )
        return result

    def users(self, logins: list[str]) -> dict[str, User]:
        result: dict[str, User] = {}
        for i in range(0, len(logins), BATCH):
            params = [("login", login) for login in logins[i:i + BATCH]]
            for item in self._get("users", params):
                login = str(item.get("login", "")).lower()
                if login:
                    result[login] = User(
                        login=login,
                        display_name=str(item.get("display_name") or login),
                        image_url=str(item.get("profile_image_url") or ""),
                    )
        return result
