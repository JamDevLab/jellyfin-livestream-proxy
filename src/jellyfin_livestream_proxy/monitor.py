# SPDX-License-Identifier: AGPL-3.0-or-later
"""Polls Twitch for the live status and tells Jellyfin when something changed."""

from __future__ import annotations

import logging
import threading
import time
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone

from .channels import ChannelStore
from .fetch import HttpError
from .jellyfin import JellyfinClient
from .twitch import ChannelInfo, Segment, Stream, TwitchClient, User

log = logging.getLogger(__name__)

USER_CACHE_SECONDS = 24 * 3600
SCHEDULE_CACHE_SECONDS = 3600  # one request per channel, so not on every poll
# Jellyfin keeps a downloaded XMLTV guide for one hour and serves that copy to every refresh in
# between. One more refresh after the hour brings the newest changes in.
FOLLOW_UP_SECONDS = 65 * 60
# The guide covers 12 hours; a regular refresh keeps it filled and the preview pictures fresh.
REGULAR_SECONDS = 6 * 3600
REQUEST_SECONDS = 60  # between refreshes started by the refresh channel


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
    info: dict[str, ChannelInfo] = field(default_factory=dict)   # last title and category
    box_art: dict[str, str] = field(default_factory=dict)        # game id -> picture
    schedule: dict[str, list[Segment]] = field(default_factory=dict)  # planned streams
    jellyfin_next: datetime | None = None                        # next planned guide refresh

    def display_name(self, login: str) -> str:
        user = self.users.get(login)
        return user.display_name if user else login

    def image(self, login: str) -> str:
        user = self.users.get(login)
        return user.image_url if user else ""

    def picture(self, login: str, kind: str = "preview") -> str:
        """The programme picture; ``kind`` is a value of ``JLP_PICTURE``.

        preview: live preview while live, else the picture of the (last) category.
        category: always the category picture. logo: the channel logo. none: no picture.
        """
        if kind == "logo":
            return self.image(login)
        if kind == "none":
            return ""
        stream = self.live.get(login)
        if kind == "preview" and stream and stream.thumbnail:
            # Twitch keeps the URL and swaps the image; a changing query makes Jellyfin fetch it again.
            stamp = int(self.last_poll.timestamp()) // 600 if self.last_poll else 0
            return f"{stream.thumbnail}?t={stamp}"
        info = self.info.get(login)
        game_id = stream.game_id if stream else (info.game_id if info else "")
        return self.box_art.get(game_id, "")


class Monitor:
    def __init__(self, store: ChannelStore, twitch: TwitchClient | None,
                 jellyfin: JellyfinClient | None, interval: int, schedule: bool = True):
        self.store = store
        self.twitch = twitch
        self.jellyfin = jellyfin
        self.interval = interval
        self.schedule = schedule  # False: never ask Twitch for the planned streams
        self._lock = threading.Lock()
        self._live: dict[str, Stream] = {}
        self._users: dict[str, User] = {}
        self._users_time: dict[str, float] = {}
        self._info: dict[str, ChannelInfo] = {}
        self._box_art: dict[str, str] = {}
        self._schedule: dict[str, list[Segment]] = {}
        self._schedule_time: dict[str, float] = {}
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
        self._clock = time.monotonic  # replaceable in tests
        self._refreshed_at: float | None = None
        self._follow_up = False
        self._requested_at: float | None = None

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
                info={k: v for k, v in self._info.items() if k in channels},
                box_art=dict(self._box_art),
                schedule={k: v for k, v in self._schedule.items() if k in channels},
                jellyfin_next=self._jellyfin_last + timedelta(
                    seconds=FOLLOW_UP_SECONDS if self._follow_up else REGULAR_SECONDS)
                if self._jellyfin_last and self.jellyfin else None,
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

    def refresh_requested(self) -> bool:
        """The refresh channel was opened. Players retry a failed channel, so at most once a minute."""
        now = self._clock()
        with self._lock:
            if self._requested_at is not None and now - self._requested_at < REQUEST_SECONDS:
                return False
            self._requested_at = now
        self.channels_changed()
        return True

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
            self._refreshed_at = self._clock()
        return True

    def poll(self) -> None:
        """Ask Twitch once; start a guide refresh if the live set changed."""
        channels = self.store.list()
        if self.twitch is not None and channels:
            try:
                live = self.twitch.streams(channels)
                self._update_users(channels)
                self._update_details(channels, live)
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
        changed = state != self._previous or self._refresh_wanted
        if self.jellyfin is None:
            self._previous = state
            self._refresh_wanted = False
        elif changed or self._refresh_due():
            if self.refresh_jellyfin():
                self._previous = state
                self._refresh_wanted = False
                self._follow_up = changed

    def _refresh_due(self) -> bool:
        """True when the last refresh may have read Jellyfin's cached guide, or is getting old."""
        with self._lock:
            if self._refreshed_at is None:
                return False
            since = self._clock() - self._refreshed_at
        return since >= REGULAR_SECONDS or (self._follow_up and since >= FOLLOW_UP_SECONDS)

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

    def _update_details(self, channels: list[str], live: dict[str, Stream]) -> None:
        """Last title and category pictures; extras, so an error here only logs a warning."""
        now = time.monotonic()
        with self._lock:
            ids = {c: self._users[c].id for c in channels if c in self._users and self._users[c].id}
            known_games = set(self._box_art)
            due = [c for c in ids if self.schedule
                   and now - self._schedule_time.get(c, -SCHEDULE_CACHE_SECONDS) >= SCHEDULE_CACHE_SECONDS]
        try:
            info = self.twitch.channel_info(list(ids.values())) if ids else {}
            schedule = {}
            for c in due:
                try:
                    schedule[c] = self.twitch.schedule(ids[c])
                except HttpError as exc:  # one broken channel must not cost the others their pictures
                    log.warning("%s", exc)
            games = ({i.game_id for i in info.values()} | {s.game_id for s in live.values()}
                     | {seg.game_id for segs in schedule.values() for seg in segs})
            missing = sorted(g for g in games - known_games if g)
            art = dict.fromkeys(missing, "")  # remember categories without a picture too
            art.update(self.twitch.box_art(missing) if missing else {})
        except HttpError as exc:
            log.warning("%s", exc)
            return
        with self._lock:
            self._info.update(info)
            self._box_art.update(art)
            self._schedule.update(schedule)
            self._schedule_time.update(dict.fromkeys(schedule, now))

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
