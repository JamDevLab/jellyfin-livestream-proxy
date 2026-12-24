# SPDX-License-Identifier: AGPL-3.0-or-later
"""The list of Twitch channels, stored as one login name per line."""

from __future__ import annotations

import os
import re
import threading
from pathlib import Path

# Twitch login names: 1 to 25 letters, digits or underscores. Checking this
# keeps every name safe to use in URLs, the playlist, the guide and the
# streamlink command line.
_LOGIN = re.compile(r"^[a-z0-9_]{1,25}$")
_URL = re.compile(r"^(?:https?://)?(?:www\.|m\.)?twitch\.tv/([A-Za-z0-9_]{1,25})/?$")


def normalize(name: str) -> str | None:
    """Return the login name for user input, or None if it is not valid.

    Accepts ``Name``, ``@name`` and ``https://twitch.tv/name``.
    """
    text = name.strip()
    match = _URL.match(text)
    if match:
        text = match.group(1)
    text = text.lstrip("@").lower()
    return text if _LOGIN.match(text) else None


class ChannelStore:
    """Thread-safe channel list backed by a text file."""

    def __init__(self, path: Path):
        self._path = path
        self._lock = threading.Lock()
        self._channels: list[str] = []
        self._load()

    def _load(self) -> None:
        try:
            lines = self._path.read_text(encoding="utf-8-sig").splitlines()
        except FileNotFoundError:
            return
        seen: list[str] = []
        for line in lines:
            login = normalize(line.split("#", 1)[0])
            if login and login not in seen:
                seen.append(login)
        self._channels = seen

    def _save(self) -> None:
        self._path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self._path.with_name(self._path.name + ".tmp")
        tmp.write_text("".join(c + "\n" for c in self._channels), encoding="utf-8")
        os.replace(tmp, self._path)

    def list(self) -> list[str]:
        with self._lock:
            return list(self._channels)

    def __contains__(self, login: str) -> bool:
        with self._lock:
            return login in self._channels

    def add(self, name: str) -> str:
        """Add a channel and return its login name. Raises ValueError."""
        login = normalize(name)
        if login is None:
            raise ValueError(f"not a Twitch channel name: {name.strip()[:40]!r}")
        with self._lock:
            if login not in self._channels:
                self._channels.append(login)
                self._save()
        return login

    def merge(self, text: str) -> tuple[list[str], int]:
        """Add every channel from a pasted or uploaded list (one per line, ``#`` comments).

        Existing channels stay where they are. Returns the new logins and the
        number of lines that were not channel names.
        """
        added: list[str] = []
        invalid = 0
        with self._lock:
            for line in text.splitlines():
                entry = line.split("#", 1)[0].strip()
                if not entry:
                    continue
                login = normalize(entry)
                if login is None:
                    invalid += 1
                elif login not in self._channels:
                    self._channels.append(login)
                    added.append(login)
            if added:
                self._save()
        return added, invalid

    def remove(self, login: str) -> bool:
        with self._lock:
            if login not in self._channels:
                return False
            self._channels.remove(login)
            self._save()
            return True

    def move(self, login: str, offset: int) -> bool:
        """Move a channel up (-1) or down (+1); this sets the channel number."""
        with self._lock:
            if login not in self._channels:
                return False
            i = self._channels.index(login)
            j = max(0, min(len(self._channels) - 1, i + offset))
            if i == j:
                return False
            self._channels.insert(j, self._channels.pop(i))
            self._save()
            return True
