# SPDX-License-Identifier: AGPL-3.0-or-later
"""Builds the M3U playlist and the XMLTV guide that Jellyfin reads."""

from __future__ import annotations

import re
from datetime import datetime, timedelta, timezone
from functools import partial
from xml.etree import ElementTree as ET

from .monitor import Snapshot

LIVE = "\U0001F534"     # red circle, like the live dot on Twitch
OFFLINE = "⚫"      # black circle
REFRESH_ID = "jlp-refresh"
XMLTV_TIME = "%Y%m%d%H%M%S %z"

# Jellyfin sorts programmes into Sports, News, Kids and Movies by category name
# (Dashboard > Live TV > TV Guide Data Providers). These Twitch categories get an
# extra category from Jellyfin's default lists, so its guide filters find them.
GENRES = {
    "sports": "Sports",
    "fitness & health": "Sports",
    "politics": "News",
    "science & technology": "Documentary",
    "travel & outdoors": "Documentary",
}
SPORTS_GAMES = ("ea sports", "nba 2k", "madden nfl", "nhl", "mlb the show", "rocket league")


def categories(game: str) -> list[str]:
    """The Twitch category itself, plus a Jellyfin genre when one fits."""
    if not game:
        return []
    key = game.lower()
    genre = GENRES.get(key) or ("Sports" if key.startswith(SPORTS_GAMES) else "")
    return [game, genre] if genre else [game]


def _attr(value: str) -> str:
    """M3U attributes are quoted; a quote or line break would break the line."""
    return value.replace('"', "'").replace("\r", " ").replace("\n", " ")


def _name(snapshot: Snapshot, login: str, status_in_name: bool) -> str:
    name = snapshot.display_name(login)
    if status_in_name and snapshot.known:
        return f"{LIVE if login in snapshot.live else OFFLINE} {name}"
    return name


def playlist(snapshot: Snapshot, base_url: str, *, status_in_name: bool = True,
             refresh_channel: bool = False, token: str = "", now: datetime | None = None) -> str:
    query = f"?token={token}" if token else ""
    lines = ["#EXTM3U"]
    for number, login in enumerate(snapshot.channels, start=1):
        logo = snapshot.image(login)
        attrs = [f'tvg-id="{login}"', f'tvg-name="{_attr(snapshot.display_name(login))}"',
                 f'tvg-chno="{number}"']
        if logo:
            attrs.append(f'tvg-logo="{_attr(logo)}"')
        attrs.append('group-title="Twitch"')
        lines.append(f"#EXTINF:-1 {' '.join(attrs)},{_attr(_name(snapshot, login, status_in_name))}")
        lines.append(f"{base_url}/stream/{login}{query}")
    if refresh_channel:
        stamp = (now or datetime.now().astimezone()).strftime("%H:%M")
        lines.append(f'#EXTINF:-1 tvg-id="{REFRESH_ID}" tvg-chno="{len(snapshot.channels) + 1}" '
                     f'group-title="Twitch",Refresh guide ({stamp})')
        lines.append(f"{base_url}/stream/{REFRESH_ID}{query}")
    return "\n".join(lines) + "\n"


def _programme(tv: ET.Element, channel: str, start: datetime, stop: datetime, title: str,
               desc: str = "", cats: list[str] | None = None, icon: str = "", live: bool = False,
               wide: bool = False) -> None:
    prog = ET.SubElement(tv, "programme", start=start.strftime(XMLTV_TIME),
                         stop=stop.strftime(XMLTV_TIME), channel=channel)
    ET.SubElement(prog, "title").text = title
    if desc:
        ET.SubElement(prog, "desc").text = desc
    for category in cats or []:
        ET.SubElement(prog, "category").text = category
    if icon:
        # Jellyfin: <icon> is the Primary image, "still" the Thumb that its Programs tab shows.
        ET.SubElement(prog, "icon", src=icon)
        ET.SubElement(prog, "image", type="still").text = icon
        if wide:  # a landscape picture (the live preview) also fits as backdrop
            ET.SubElement(prog, "image", type="backdrop").text = icon
    if live:
        ET.SubElement(prog, "live")


SCHEDULE_AHEAD = timedelta(days=7)  # planned streams further ahead are left out


def xmltv(snapshot: Snapshot, *, now: datetime | None = None, picture: str = "preview") -> bytes:
    """Programmes cover the next 12 hours, so the guide is never empty.

    A live channel shows the stream title from the stream start, with the live
    preview as picture. An offline channel shows "Offline" from the start of
    the current hour, with its last title and category when Twitch knows them.
    Planned streams from the Twitch schedule follow for the next 7 days, with
    "Offline" in the gaps.
    After every status change the guide is rebuilt and Jellyfin reads it again.
    """
    now = (now or datetime.now(timezone.utc)).astimezone(timezone.utc)
    hour = now.replace(minute=0, second=0, microsecond=0)
    until = hour + timedelta(hours=12)
    tv = ET.Element("tv", {"generator-info-name": "jellyfin-livestream-proxy",
                           "source-info-name": "Twitch", "source-info-url": "https://www.twitch.tv"})
    for login in snapshot.channels:
        channel = ET.SubElement(tv, "channel", id=login)
        ET.SubElement(channel, "display-name").text = snapshot.display_name(login)
        if snapshot.image(login):
            ET.SubElement(channel, "icon", src=snapshot.image(login))
        ET.SubElement(channel, "url").text = f"https://www.twitch.tv/{login}"
    for login in snapshot.channels:
        name = snapshot.display_name(login)
        stream = snapshot.live.get(login)
        if not snapshot.known:
            _programme(tv, login, hour, until, name, f"Twitch channel of {name}.")
            continue
        last = snapshot.info.get(login)
        offline_desc = f"{name} is not streaming right now."
        if last and last.title:
            offline_desc += f" Last stream: {last.title}" + (f" ({last.game})." if last.game else ".")
        # offline(start, stop); only the Twitch category, so an offline channel is not listed under Sports
        offline = partial(_programme, tv, login, title="Offline", desc=offline_desc,
                          cats=[last.game] if last and last.game else [], icon=snapshot.picture(login, picture))

        free = hour  # the guide is filled up to here
        if stream:
            start = min(stream.started_at.astimezone(timezone.utc), hour)
            desc = f"{name} plays {stream.game}." if stream.game else f"Live stream of {name}."
            _programme(tv, login, start, until, stream.title or f"{name} is live",
                       desc, categories(stream.game), snapshot.picture(login, picture), live=True,
                       wide=picture == "preview" and bool(stream.thumbnail))
            free = until
        for seg in snapshot.schedule.get(login, []):
            start, stop = max(seg.start.astimezone(timezone.utc), free), seg.end.astimezone(timezone.utc)
            if stop <= start or start >= hour + SCHEDULE_AHEAD:
                continue  # over, overlaps the live stream, or too far ahead
            if start > free:
                offline(free, start)
            desc = f"Planned stream of {name}" + (f": {seg.game}." if seg.game else ".")
            pic = {"logo": snapshot.image(login), "none": ""}.get(picture, snapshot.box_art.get(seg.game_id, ""))
            _programme(tv, login, start, stop, seg.title or f"{name} (planned)", desc,
                       categories(seg.game), pic)
            free = stop
        if free < until:
            offline(free, until)
    ET.indent(tv)
    # Control characters are not allowed in XML; one in a title would break the whole guide.
    body = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f]", "", ET.tostring(tv, encoding="unicode"))
    return b'<?xml version="1.0" encoding="UTF-8"?>\n' + body.encode("utf-8") + b"\n"
