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
from datetime import datetime, timedelta
from typing import Any

from .fetch import HttpError, Transport, urllib_transport

log = logging.getLogger(__name__)

TOKEN_URL = "https://id.twitch.tv/oauth2/token"
API_URL = "https://api.twitch.tv/helix"
BATCH = 100  # Helix accepts up to 100 logins per request
PREVIEW_SIZE = (1280, 720)   # live preview image in the guide
BOX_ART_SIZE = (285, 380)    # category picture, Twitch's portrait format
SEGMENT_LENGTH = timedelta(hours=2)  # for a planned stream without end time


@dataclass(frozen=True)
class Stream:
    login: str
    title: str
    game: str
    started_at: datetime
    viewers: int
    thumbnail: str = ""      # live preview image, refreshed by Twitch every few minutes
    game_id: str = ""


@dataclass(frozen=True)
class User:
    login: str
    display_name: str
    image_url: str
    id: str = ""


@dataclass(frozen=True)
class ChannelInfo:
    """Title and category a channel set last; also known while it is offline."""
    login: str
    title: str
    game: str
    game_id: str


@dataclass(frozen=True)
class Segment:
    """A planned stream from the channel's Twitch schedule."""
    start: datetime
    end: datetime
    title: str
    game: str
    game_id: str


def _sized(url: str, size: tuple[int, int]) -> str:
    """Twitch image URLs contain {width}x{height} placeholders."""
    return url.replace("{width}", str(size[0])).replace("{height}", str(size[1]))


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
        return list(self._get_data(path, params) or [])

    def _get_data(self, path: str, params: list[tuple[str, str]]) -> Any:
        """The "data" field of a Helix answer: a list for most endpoints, an object for /schedule."""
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
            return data.get("data")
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
                    thumbnail=_sized(str(item.get("thumbnail_url") or ""), PREVIEW_SIZE),
                    game_id=str(item.get("game_id") or ""),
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
                        id=str(item.get("id") or ""),
                    )
        return result

    def channel_info(self, user_ids: list[str]) -> dict[str, ChannelInfo]:
        """Last title and category per channel, keyed by login."""
        result: dict[str, ChannelInfo] = {}
        for i in range(0, len(user_ids), BATCH):
            params = [("broadcaster_id", uid) for uid in user_ids[i:i + BATCH]]
            for item in self._get("channels", params):
                login = str(item.get("broadcaster_login", "")).lower()
                if login:
                    result[login] = ChannelInfo(
                        login=login,
                        title=str(item.get("title") or ""),
                        game=str(item.get("game_name") or ""),
                        game_id=str(item.get("game_id") or ""),
                    )
        return result

    def box_art(self, game_ids: list[str]) -> dict[str, str]:
        """Category pictures, keyed by game id."""
        result: dict[str, str] = {}
        for i in range(0, len(game_ids), BATCH):
            params = [("id", gid) for gid in game_ids[i:i + BATCH]]
            for item in self._get("games", params):
                gid = str(item.get("id") or "")
                if gid and item.get("box_art_url"):
                    result[gid] = _sized(str(item["box_art_url"]), BOX_ART_SIZE)
        return result

    def schedule(self, user_id: str) -> list[Segment]:
        """Planned streams of one channel (Helix has no batch call for this); empty without a schedule."""
        try:
            data = self._get_data("schedule", [("broadcaster_id", user_id), ("first", "25")])
        except HttpError as exc:
            if exc.status == 404:  # the channel has no schedule
                return []
            raise
        data = data if isinstance(data, dict) else {}
        vacation = data.get("vacation") or {}
        try:
            away = (_parse_time(vacation["start_time"]), _parse_time(vacation["end_time"]))
        except (KeyError, TypeError, ValueError):
            away = None
        result = []
        for item in data.get("segments") or []:
            if item.get("canceled_until"):
                continue
            try:
                start = _parse_time(item["start_time"])
                end = _parse_time(item["end_time"]) if item.get("end_time") else start + SEGMENT_LENGTH
            except (KeyError, TypeError, ValueError):
                continue
            if away and start < away[1] and end > away[0]:
                continue  # the channel paused its schedule
            category = item.get("category") or {}
            result.append(Segment(start, end, str(item.get("title") or ""),
                                  str(category.get("name") or ""), str(category.get("id") or "")))
        return result
