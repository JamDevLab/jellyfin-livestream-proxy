# SPDX-License-Identifier: AGPL-3.0-or-later
"""Fakes for the Twitch and Jellyfin APIs. Tests never touch the network."""

from __future__ import annotations

import json
import urllib.parse


class FakeTransport:
    """Answers requests from a table of handlers; records every call."""

    def __init__(self):
        self.calls: list[tuple[str, str, dict, bytes | None]] = []
        self.routes: dict[tuple[str, str], object] = {}

    def route(self, method: str, path: str, answer) -> None:
        """``answer`` is (status, data) or a callable(query, headers) returning that."""
        self.routes[(method, path)] = answer

    def __call__(self, method, url, headers, body):
        self.calls.append((method, url, headers, body))
        parts = urllib.parse.urlsplit(url)
        answer = self.routes.get((method, parts.path))
        if answer is None:
            return 404, None
        if callable(answer):
            return answer(urllib.parse.parse_qs(parts.query), headers)
        status, data = answer
        return status, json.loads(json.dumps(data))  # a fresh copy


def twitch_transport(live: dict[str, dict] | None = None, users: dict[str, dict] | None = None,
                     token: str = "token-1", channels: dict[str, dict] | None = None,
                     games: dict[str, str] | None = None,
                     schedules: dict[str, dict] | None = None) -> FakeTransport:
    """Users get the id "id-<login>"; ``channels`` (by login), ``games`` (id -> box art URL) and
    ``schedules`` (login -> the "data" object of /helix/schedule; other channels answer 404)."""
    live = {} if live is None else live   # keep the caller's dict, tests change it
    users = {} if users is None else users
    channels = {} if channels is None else channels
    games = {} if games is None else games
    schedules = {} if schedules is None else schedules
    fake = FakeTransport()
    fake.route("POST", "/oauth2/token", (200, {"access_token": token, "expires_in": 3600}))

    def streams(query, headers):
        if headers.get("Authorization") != f"Bearer {token}":
            return 401, {"message": "Invalid OAuth token"}
        logins = query.get("user_login", [])
        return 200, {"data": [dict(live[x], user_login=x, type="live") for x in logins if x in live]}

    def get_users(query, headers):
        logins = query.get("login", [])
        return 200, {"data": [dict(users[x], login=x, id=f"id-{x}") for x in logins if x in users]}

    def get_channels(query, headers):
        logins = [i.removeprefix("id-") for i in query.get("broadcaster_id", [])]
        return 200, {"data": [dict(channels[x], broadcaster_login=x) for x in logins if x in channels]}

    def get_games(query, headers):
        ids = query.get("id", [])
        return 200, {"data": [{"id": i, "box_art_url": games[i]} for i in ids if i in games]}

    def get_schedule(query, headers):
        login = query["broadcaster_id"][0].removeprefix("id-")
        if login not in schedules:
            return 404, {"message": "segments were either all canceled or not found"}
        return 200, {"data": schedules[login]}

    fake.route("GET", "/helix/schedule", get_schedule)
    fake.route("GET", "/helix/streams", streams)
    fake.route("GET", "/helix/users", get_users)
    fake.route("GET", "/helix/channels", get_channels)
    fake.route("GET", "/helix/games", get_games)
    return fake


def stream_info(title="Hello", game="Chess", started="2026-12-05T18:00:00Z", viewers=42,
                game_id="743", thumbnail="https://img/live-{width}x{height}.jpg") -> dict:
    return {"title": title, "game_name": game, "started_at": started, "viewer_count": viewers,
            "game_id": game_id, "thumbnail_url": thumbnail}


def channel_info(title="Last time", game="Science & Technology", game_id="509670") -> dict:
    return {"title": title, "game_name": game, "game_id": game_id}


def segment(start, end="", title="Planned", game="Chess", game_id="743", canceled=False) -> dict:
    return {"start_time": start, "end_time": end or None, "title": title, "canceled_until": end if canceled else None,
            "category": {"id": game_id, "name": game} if game else None}
