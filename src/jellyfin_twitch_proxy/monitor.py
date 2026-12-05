# SPDX-License-Identifier: AGPL-3.0-or-later
"""Polls Twitch for the live status and tells Jellyfin when something changed."""

from __future__ import annotations

import logging
import threading
import time
from dataclasses import dataclass, field
from datetime import datetime, timezone

from .channels import ChannelStore
from .fetch import HttpError
from .jellyfin import JellyfinClient
from .twitch import Stream, TwitchClient, User

log = logging.getLogger(__name__)

USER_CACHE_SECONDS = 24 * 3600


@dataclass
class Snapshot:
    """What the playlist, the guide and the web page show. Read-only copy."""
    channels: list[str]
    live: dict[str, Stream]
    users: dict[str, User]
    known: bool                      # False while there is no Twitch data
    last_poll: datetime | None
    twitch_error: str
    jellyfin_last: datetime | None
    jellyfin_error: str
    watching: dict[str, int] = field(default_factory=dict)

    def display_name(self, login: str) -> str:
        user = self.users.get(login)
        return user.display_name if user else login

    def image(self, login: str) -> str:
        user = self.users.get(login)
        return user.image_url if user else ""


class Monitor:
    def __init__(self, store: ChannelStore, twitch: TwitchClient | None,
                 jellyfin: JellyfinClient | None, interval: int):
        self.store = store
        self.twitch = twitch
        self.jellyfin = jellyfin
        self.interval = interval
        self._lock = threading.Lock()
        self._live: dict[str, Stream] = {}
        self._users: dict[str, User] = {}
        self._users_time: dict[str, float] = {}
        self._known = False
        self._last_poll: datetime | None = None
        self._twitch_error = ""
        self._jellyfin_last: datetime | None = None
        self._jellyfin_error = ""
        self._watching: dict[str, int] = {}
        self._wake = threading.Event()
        self._stop = threading.Event()
        self._refresh_wanted = True  # tell Jellyfin once after the start
        self._previous: tuple[tuple[str, ...], frozenset[str]] | None = None

    # --- state for readers ---------------------------------------------------

    def snapshot(self) -> Snapshot:
        channels = self.store.list()
        with self._lock:
            return Snapshot(
                channels=channels,
                live={k: v for k, v in self._live.items() if k in channels},
                users=dict(self._users),
                known=self._known,
                last_poll=self._last_poll,
                twitch_error=self._twitch_error,
                jellyfin_last=self._jellyfin_last,
                jellyfin_error=self._jellyfin_error,
                watching=dict(self._watching),
            )

    def is_offline(self, login: str) -> bool:
        """True only when Twitch data is fresh and says the channel is offline."""
        with self._lock:
            return self._known and not self._twitch_error and login not in self._live

    def watch_started(self, login: str) -> None:
        with self._lock:
            self._watching[login] = self._watching.get(login, 0) + 1

    def watch_ended(self, login: str) -> None:
        with self._lock:
            count = self._watching.get(login, 0) - 1
            if count > 0:
                self._watching[login] = count
            else:
                self._watching.pop(login, None)

    # --- actions ------------------------------------------------------------

    def channels_changed(self) -> None:
        """Poll now and refresh the Jellyfin guide (the playlist changed)."""
        self._refresh_wanted = True
        self._wake.set()

    def refresh_jellyfin(self) -> bool:
        if self.jellyfin is None:
            return False
        try:
            self.jellyfin.refresh_guide()
        except HttpError as exc:
            log.warning("%s", exc)
            with self._lock:
                self._jellyfin_error = str(exc)
            return False
        with self._lock:
            self._jellyfin_last = datetime.now(timezone.utc)
            self._jellyfin_error = ""
        return True

    def poll(self) -> None:
        """Ask Twitch once; start a guide refresh if the live set changed."""
        channels = self.store.list()
        if self.twitch is not None and channels:
            try:
                live = self.twitch.streams(channels)
                self._update_users(channels)
            except HttpError as exc:
                log.warning("%s", exc)
                with self._lock:
                    self._twitch_error = str(exc)
            else:
                with self._lock:
                    for login in sorted(set(live) ^ set(self._live)):
                        if self._known:
                            log.info("%s is now %s", login, "live" if login in live else "offline")
                    self._live = live
                    self._known = True
                    self._twitch_error = ""
                    self._last_poll = datetime.now(timezone.utc)
        elif self.twitch is not None:
            with self._lock:
                self._live = {}
                self._known = True
                self._last_poll = datetime.now(timezone.utc)

        with self._lock:
            state = (tuple(channels), frozenset(self._live))
        if state != self._previous or self._refresh_wanted:
            if self.jellyfin is not None and self.refresh_jellyfin():
                self._previous = state
                self._refresh_wanted = False
            elif self.jellyfin is None:
                self._previous = state
                self._refresh_wanted = False

    def _update_users(self, channels: list[str]) -> None:
        now = time.monotonic()
        with self._lock:
            missing = [c for c in channels
                       if now - self._users_time.get(c, -USER_CACHE_SECONDS) >= USER_CACHE_SECONDS]
        if not missing:
            return
        users = self.twitch.users(missing)
        with self._lock:
            self._users.update(users)
            for login in missing:
                self._users_time[login] = now

    # --- loop ---------------------------------------------------------------

    def run(self) -> None:
        while not self._stop.is_set():
            try:
                self.poll()
            except Exception:  # keep the loop alive whatever happens
                log.exception("status poll failed")
            self._wake.wait(self.interval)
            self._wake.clear()

    def start(self) -> threading.Thread:
        thread = threading.Thread(target=self.run, name="monitor", daemon=True)
        thread.start()
        return thread

    def stop(self) -> None:
        self._stop.set()
        self._wake.set()
