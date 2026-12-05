# SPDX-License-Identifier: AGPL-3.0-or-later
"""The HTTP server: playlist, guide and streams for Jellyfin, plus a small web page.

Jellyfin reads ``/playlist.m3u``, ``/guide.xml`` and ``/stream/<channel>``;
these need no password. The web page and its actions are protected with
HTTP basic auth when ``JTP_WEB_PASSWORD`` is set. Standard library only.
"""

from __future__ import annotations

import base64
import binascii
import collections
import hmac
import html
import logging
import re
import urllib.parse
from datetime import datetime
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from importlib import resources
from typing import Callable

from . import __version__, guide
from .channels import normalize
from .config import Config
from .monitor import Monitor
from .streaming import StreamError, StreamProcess

log = logging.getLogger(__name__)

PROJECT_URL = "https://github.com/JamDevLab/jellyfin-twitch-proxy"
_HOST = re.compile(r"^[A-Za-z0-9.\-]+(?::\d{1,5})?$|^\[[0-9A-Fa-f:.]+\](?::\d{1,5})?$")
OLD_REFRESH_NAME = "timestream"   # name of the refresh entry before version 1.0


class LogBuffer(logging.Handler):
    """Keeps the last log lines for the log page."""

    def __init__(self, size: int = 500):
        super().__init__()
        self.lines: collections.deque[str] = collections.deque(maxlen=size)
        self.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(message)s", "%Y-%m-%d %H:%M:%S"))

    def emit(self, record: logging.LogRecord) -> None:
        try:
            self.lines.append(self.format(record))
        except Exception:
            self.handleError(record)


class App:
    """Everything a request handler needs."""

    def __init__(self, config: Config, monitor: Monitor, logs: LogBuffer | None = None,
                 stream_command: Callable[[str], list[str]] | None = None):
        from .streaming import command
        self.config = config
        self.monitor = monitor
        self.logs = logs or LogBuffer()
        self.stream_command = stream_command or (
            lambda login: command(login, config.quality, config.streamlink_args))


def make_server(app: App, bind: str | None = None, port: int | None = None) -> ThreadingHTTPServer:
    handler = type("Handler", (Handler,), {"app": app})
    server = ThreadingHTTPServer((bind if bind is not None else app.config.bind,
                                  port if port is not None else app.config.port), handler)
    server.daemon_threads = True
    return server


def _icon() -> bytes:
    return resources.files(__package__).joinpath("favicon.svg").read_bytes()


class Handler(BaseHTTPRequestHandler):
    app: App
    server_version = f"jellyfin-twitch-proxy/{__version__}"

    def log_message(self, fmt: str, *args) -> None:
        log.debug("%s %s", self.address_string(), fmt % args)

    # --- helpers -------------------------------------------------------------

    def _send(self, status: int, body: bytes, ctype: str, headers: dict | None = None) -> None:
        self.send_response(status)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        for key, value in (headers or {}).items():
            self.send_header(key, value)
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(body)

    def _text(self, status: int, text: str) -> None:
        self._send(status, (text + "\n").encode(), "text/plain; charset=utf-8")

    def _redirect(self, location: str) -> None:
        self.send_response(HTTPStatus.SEE_OTHER)
        self.send_header("Location", location)
        self.send_header("Content-Length", "0")
        self.end_headers()

    def _base_url(self) -> str:
        if self.app.config.base_url:
            return self.app.config.base_url
        host = self.headers.get("Host", "")
        if not _HOST.match(host):
            host = f"{self.server.server_address[0]}:{self.server.server_address[1]}"
        proto = self.headers.get("X-Forwarded-Proto", "http").lower()
        return f"{'https' if proto == 'https' else 'http'}://{host}"

    def _authorized(self) -> bool:
        password = self.app.config.web_password
        if not password:
            return True
        header = self.headers.get("Authorization", "")
        if header.startswith("Basic "):
            try:
                decoded = base64.b64decode(header[6:], validate=True).decode("utf-8")
            except (binascii.Error, UnicodeDecodeError):
                decoded = ""
            given = decoded.split(":", 1)[1] if ":" in decoded else ""
            if hmac.compare_digest(given.encode(), password.encode()):
                return True
        self._send(HTTPStatus.UNAUTHORIZED, b"Password required\n", "text/plain; charset=utf-8",
                   {"WWW-Authenticate": 'Basic realm="jellyfin-twitch-proxy", charset="UTF-8"'})
        return False

    def _token_ok(self, query: str) -> bool:
        """Playlist, guide and streams need ?token= when JTP_ACCESS_TOKEN is set."""
        token = self.app.config.access_token
        if not token:
            return True
        given = (urllib.parse.parse_qs(query).get("token") or [""])[0]
        if hmac.compare_digest(given.encode(), token.encode()):
            return True
        self._text(HTTPStatus.FORBIDDEN, "Missing or wrong token")
        return False

    def _same_origin(self) -> bool:
        """Reject form posts from other web sites (CSRF)."""
        source = self.headers.get("Origin") or self.headers.get("Referer")
        if not source:
            return True  # not a browser (curl, scripts)
        if urllib.parse.urlsplit(source).netloc == self.headers.get("Host", ""):
            return True
        self._text(HTTPStatus.FORBIDDEN, "Request from another site refused")
        return False

    # --- routes --------------------------------------------------------------

    def do_HEAD(self) -> None:
        url = urllib.parse.urlsplit(self.path)
        if url.path.startswith(("/stream/", "/proxy/")):
            if self._token_ok(url.query):
                self._send(HTTPStatus.OK, b"", "video/mp2t")
        else:
            self.do_GET()

    def do_GET(self) -> None:
        url = urllib.parse.urlsplit(self.path)
        path = url.path
        if path == "/healthz":
            return self._text(HTTPStatus.OK, "ok")
        if path == "/favicon.svg":
            return self._send(HTTPStatus.OK, _icon(), "image/svg+xml")
        if path in ("/playlist.m3u", "/m3u", "/guide.xml", "/xmltv") or path.startswith(("/stream/", "/proxy/")):
            if not self._token_ok(url.query):
                return
        if path in ("/playlist.m3u", "/m3u"):
            return self._playlist()
        if path in ("/guide.xml", "/xmltv"):
            return self._guide()
        if path.startswith(("/stream/", "/proxy/")):
            return self._stream(path.split("/", 2)[2])
        if path == "/":
            if self._authorized():
                self._send(HTTPStatus.OK, self._page_index(urllib.parse.parse_qs(url.query)),
                           "text/html; charset=utf-8")
            return
        if path == "/log":
            if self._authorized():
                self._send(HTTPStatus.OK, self._page_log(), "text/html; charset=utf-8")
            return
        self._text(HTTPStatus.NOT_FOUND, "Not found")

    def do_POST(self) -> None:
        path = urllib.parse.urlsplit(self.path).path
        if not self._authorized() or not self._same_origin():
            return
        length = int(self.headers.get("Content-Length") or 0)
        if length > 10_000:
            return self._text(HTTPStatus.REQUEST_ENTITY_TOO_LARGE, "Too large")
        form = urllib.parse.parse_qs(self.rfile.read(length).decode("utf-8", "replace"))
        value = (form.get("channel") or [""])[0]
        monitor = self.app.monitor
        store = monitor.store
        if path == "/channels/add":
            try:
                login = store.add(value)
            except ValueError:
                return self._redirect("/?msg=invalid")
            log.info("channel added: %s", login)
            monitor.channels_changed()
            return self._redirect("/?msg=added&channel=" + login)
        if path == "/channels/remove":
            login = normalize(value) or ""
            if store.remove(login):
                log.info("channel removed: %s", login)
                monitor.channels_changed()
            return self._redirect("/?msg=removed&channel=" + login)
        if path in ("/channels/up", "/channels/down"):
            if store.move(normalize(value) or "", -1 if path.endswith("up") else 1):
                monitor.channels_changed()
            return self._redirect("/")
        if path == "/jellyfin/refresh":
            ok = monitor.refresh_jellyfin()
            return self._redirect("/?msg=" + ("refreshed" if ok else "refresh-failed"))
        self._text(HTTPStatus.NOT_FOUND, "Not found")

    def _playlist(self) -> None:
        config = self.app.config
        body = guide.playlist(self.app.monitor.snapshot(), self._base_url(),
                              status_in_name=config.status_in_name,
                              refresh_channel=config.refresh_channel,
                              token=config.access_token)
        self._send(HTTPStatus.OK, body.encode("utf-8"), "audio/x-mpegurl; charset=utf-8")

    def _guide(self) -> None:
        self._send(HTTPStatus.OK, guide.xmltv(self.app.monitor.snapshot()),
                   "application/xml; charset=utf-8")

    def _stream(self, name: str) -> None:
        monitor = self.app.monitor
        if name in (guide.REFRESH_ID, OLD_REFRESH_NAME):
            log.info("refresh channel opened: refreshing the Jellyfin guide")
            monitor.channels_changed()
            return self._text(HTTPStatus.SERVICE_UNAVAILABLE, "Guide refresh started")
        login = normalize(name)
        if login is None or login not in monitor.store:
            return self._text(HTTPStatus.NOT_FOUND, "Unknown channel")
        if monitor.is_offline(login):
            return self._text(HTTPStatus.NOT_FOUND, f"{login} is offline")
        log.info("stream %s: viewer %s connected", login, self.client_address[0])
        monitor.watch_started(login)
        sent = False
        try:
            with StreamProcess(self.app.stream_command(login), login) as chunks:
                self.send_response(HTTPStatus.OK)
                self.send_header("Content-Type", "video/mp2t")
                self.send_header("Cache-Control", "no-store")
                self.send_header("Connection", "close")
                self.end_headers()
                sent = True
                for chunk in chunks:
                    self.wfile.write(chunk)
        except StreamError as exc:
            log.warning("stream %s: no data from streamlink: %s", login, exc)
            if not sent:
                self._text(HTTPStatus.BAD_GATEWAY, f"Stream not available: {exc}")
        except (BrokenPipeError, ConnectionResetError):
            pass
        finally:
            monitor.watch_ended(login)
            log.info("stream %s: viewer %s left", login, self.client_address[0])

    # --- pages ----------------------------------------------------------------

    def _layout(self, title: str, current: str, body: str) -> bytes:
        tabs = "".join(
            f'<a class="tab{" current" if key == current else ""}" href="{href}">{label}</a>'
            for key, href, label in (("index", "/", "Channels"), ("log", "/log", "Log")))
        page = f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{html.escape(title)} · jellyfin-twitch-proxy</title>
<link rel="icon" href="/favicon.svg" type="image/svg+xml">
<style>{CSS}</style></head><body>
<nav><a class="brand" href="/"><img src="/favicon.svg" width="28" height="28" alt="">jellyfin-twitch-proxy</a>{tabs}</nav>
<main>{body}</main>
<footer>jellyfin-twitch-proxy {__version__} · <a href="{PROJECT_URL}">GitHub</a></footer>
<script>{SCRIPT}</script>
</body></html>"""
        return page.encode("utf-8")

    def _page_index(self, query: dict) -> bytes:
        snap = self.app.monitor.snapshot()
        config = self.app.config
        esc = html.escape
        base = self._base_url()

        messages = {
            "added": ("ok", "Added {c}."),
            "removed": ("ok", "Removed {c}."),
            "invalid": ("bad", "That is not a Twitch channel name. Use the name from the "
                               "channel URL, for example twitch.tv/<b>name</b>."),
            "refreshed": ("ok", "Jellyfin is refreshing the guide."),
            "refresh-failed": ("bad", "Jellyfin did not start the guide refresh. See the log."),
        }
        notice = ""
        msg = (query.get("msg") or [""])[0]
        if msg in messages:
            kind, text = messages[msg]
            channel = esc(normalize((query.get("channel") or [""])[0]) or "")
            notice = f'<p class="notice {kind}" role="status">{text.format(c=channel)}</p>'

        def fmt_time(value: datetime | None) -> str:
            return value.astimezone().strftime("%H:%M:%S") if value else "never"

        if not config.twitch_enabled:
            twitch = '<span class="warn">not set up</span><small>Without it there is no live status.</small>'
        elif snap.twitch_error:
            twitch = f'<span class="bad">error</span><small>{esc(snap.twitch_error)}</small>'
        else:
            twitch = f'<span class="ok">ok</span><small>last check {fmt_time(snap.last_poll)}</small>'
        if not config.jellyfin_enabled:
            jelly = '<span class="warn">not set up</span><small>The guide is not refreshed automatically.</small>'
        elif snap.jellyfin_error:
            jelly = f'<span class="bad">error</span><small>{esc(snap.jellyfin_error)}</small>'
        else:
            jelly = f'<span class="ok">ok</span><small>last refresh {fmt_time(snap.jellyfin_last)}</small>'
        cards = (f'<div class="cards"><div><small>Channels</small><b>{len(snap.channels)}</b></div>'
                 f'<div><small>Live now</small><b>{len(snap.live)}</b></div>'
                 f'<div><small>Twitch API</small>{twitch}</div>'
                 f'<div><small>Jellyfin</small>{jelly}</div></div>')

        rows = []
        for number, login in enumerate(snap.channels, start=1):
            stream = snap.live.get(login)
            if stream:
                status = '<span class="pill live">live</span>'
                now = (f'{esc(stream.title)}<small>{esc(stream.game)}'
                       f'{" · " if stream.game else ""}{stream.viewers:,} viewers</small>')
            elif snap.known:
                status = '<span class="pill">offline</span>'
                now = ""
            else:
                status = '<span class="pill warn">unknown</span>'
                now = ""
            watching = snap.watching.get(login, 0)
            if watching:
                now += f'<small class="ok">{watching} watching here</small>'
            logo = snap.image(login)
            avatar = (f'<img class="avatar" src="{esc(logo)}" alt="" loading="lazy" referrerpolicy="no-referrer">'
                      if logo else '<span class="avatar"></span>')
            raw_name = snap.display_name(login)
            name = esc(raw_name)
            rows.append(f"""<tr><td class="num">{number}</td>
<td><div class="who">{avatar}<div><a href="https://www.twitch.tv/{login}" rel="noreferrer">{name}</a>
<small>{login}</small></div></div></td><td>{status}</td><td class="now">{now}</td>
<td class="tools">{self._button("/channels/up", login, "↑", f"Move {raw_name} up")}{self._button("/channels/down", login, "↓", f"Move {raw_name} down")}{self._button("/channels/remove", login, "✕", f"Remove {raw_name}", "danger")}</td></tr>""")
        if rows:
            table = ('<div class="scroll"><table><thead><tr><th>#</th><th>Channel</th><th>Status</th>'
                     '<th>Now</th><th><span class="sr-only">Actions</span></th></tr></thead><tbody>'
                     + "".join(rows) + "</tbody></table></div>")
        else:
            table = '<p class="muted">No channels yet. Add one above.</p>'

        refresh = ('<form method="post" action="/jellyfin/refresh"><button class="secondary">'
                   'Refresh Jellyfin guide now</button></form>' if config.jellyfin_enabled else "")
        suffix = f"?token={config.access_token}" if config.access_token else ""
        urls = "".join(
            f'<label for="{key}">{label}</label><div class="copy"><input id="{key}" type="text" readonly '
            f'value="{esc(base + path + suffix)}"><button type="button" class="secondary" data-copy="{key}">Copy</button></div>'
            for key, label, path in (("m3u", "M3U tuner URL", "/playlist.m3u"),
                                     ("xmltv", "XMLTV guide URL", "/guide.xml")))
        body = f"""<h1>Channels</h1>{notice}{cards}
<section><h2>Add a channel</h2>
<form class="add" method="post" action="/channels/add">
<label class="sr-only" for="channel">Twitch channel</label>
<input id="channel" name="channel" type="text" placeholder="Channel name or twitch.tv link" required maxlength="80" autocomplete="off">
<button>Add</button></form></section>
<section>{table}</section>
<section><h2>Jellyfin</h2>
<p class="hint">In Jellyfin, add the first URL under Live TV → Tuner Devices (M3U Tuner) and the
second under TV Guide Data Providers (XMLTV).</p>{urls}{refresh}</section>"""
        return self._layout("Channels", "index", body)

    @staticmethod
    def _button(action: str, login: str, label: str, title: str, kind: str = "") -> str:
        return (f'<form method="post" action="{action}"><input type="hidden" name="channel" value="{login}">'
                f'<button class="icon {kind}" title="{html.escape(title)}" aria-label="{html.escape(title)}">'
                f'{label}</button></form>')

    def _page_log(self) -> bytes:
        lines = list(self.app.logs.lines)[-300:]
        text = html.escape("\n".join(reversed(lines))) or "Nothing logged yet."
        body = f'<h1>Log</h1><p class="hint">Newest first, last {len(lines)} lines.</p><pre>{text}</pre>'
        return self._layout("Log", "log", body)


SCRIPT = """\
document.querySelectorAll('[data-copy]').forEach(function (b) {
  b.addEventListener('click', function () {
    var f = document.getElementById(b.dataset.copy); f.select();
    (navigator.clipboard ? navigator.clipboard.writeText(f.value) : Promise.reject())
      .catch(function () { document.execCommand('copy'); })
      .finally(function () { b.textContent = 'Copied'; setTimeout(function () { b.textContent = 'Copy'; }, 1500); });
  });
});
document.querySelectorAll('button.danger').forEach(function (b) {
  b.form.addEventListener('submit', function (e) { if (!confirm(b.title + '?')) e.preventDefault(); });
});"""

CSS = """\
:root { color-scheme: light dark; --bg:#f5f4fa; --fg:#1c1a26; --card:#fff; --line:#dcd8e8;
        --soft:#efedf6; --muted:#5d586e; --accent:#5B3FA0; --accent-dark:#46307D;
        --on-accent:#fff; --accent-bg:#e7e1f5;
        --bad:#b42318; --ok:#17703f; --warn:#8f5f00; --live:#c62828;
        --bad-bg:#fdecea; --ok-bg:#e0f3e8; --warn-bg:#fdf3d8; --live-bg:#fde4e4; }
@media (prefers-color-scheme: dark) {
  :root { --bg:#121019; --fg:#e7e4f0; --card:#1b1825; --line:#302b40; --soft:#221e2e;
          --muted:#a39db6; --accent:#B49BEA; --accent-dark:#c9b6f1; --on-accent:#1a1128;
          --accent-bg:#2c2443;
          --bad:#ff9a8f; --ok:#6fd49a; --warn:#e8c060; --live:#ff8a80;
          --bad-bg:#3a1e1b; --ok-bg:#16321f; --warn-bg:#352c13; --live-bg:#3d1a1a; } }
* { box-sizing:border-box; }
body { margin:0; background:var(--bg); color:var(--fg); font:16px/1.5 system-ui, sans-serif; }
main { max-width:62rem; margin:0 auto; padding:0 16px 24px; }
a { color:var(--accent); }
nav { position:sticky; top:0; z-index:10; display:flex; flex-wrap:wrap; gap:4px 6px; align-items:center;
      padding:8px 16px; background:var(--card); border-bottom:1px solid var(--line); }
nav .brand { display:flex; align-items:center; gap:10px; font-weight:700; margin-right:14px;
             color:var(--fg); text-decoration:none; }
nav a.tab { padding:6px 12px; border-radius:6px; text-decoration:none; font-weight:600; color:var(--muted); }
nav a.tab:hover { background:var(--soft); }
nav a.tab.current { background:var(--accent-bg); color:var(--accent); }
h1 { font-size:1.45rem; margin:1.2rem 0 .6rem; }
h2 { font-size:1.05rem; margin:.4rem 0 .6rem; }
section { background:var(--card); border:1px solid var(--line); border-radius:10px;
          padding:12px 16px; margin:12px 0; min-width:0; }
.cards { display:grid; grid-template-columns:repeat(auto-fit, minmax(11rem, 1fr)); gap:12px; }
.cards > div { background:var(--card); border:1px solid var(--line); border-radius:10px;
               padding:10px 14px; min-width:0; overflow-wrap:anywhere; }
.cards small { display:block; color:var(--muted); font-size:.8rem; }
.cards b { font-size:1.4rem; }
.cards span { font-weight:600; }
.notice { padding:8px 14px; border-radius:8px; margin:8px 0; }
.notice.ok { background:var(--ok-bg); } .notice.bad { background:var(--bad-bg); }
.ok { color:var(--ok); } .bad { color:var(--bad); } .warn { color:var(--warn); }
.scroll { overflow-x:auto; }
table { border-collapse:collapse; width:100%; min-width:36rem; }
th, td { text-align:left; padding:8px 10px; vertical-align:middle; }
th { font-size:.8rem; color:var(--muted); font-weight:600; border-bottom:1px solid var(--line); }
tbody tr:nth-child(even) { background:var(--soft); }
td.num { color:var(--muted); width:2.5rem; }
td.now small, .who small { display:block; color:var(--muted); font-size:.82rem; }
td.now { overflow-wrap:anywhere; }
td.tools { white-space:nowrap; text-align:right; }
td.tools form { display:inline; }
.who { display:flex; align-items:center; gap:10px; }
.avatar { width:36px; height:36px; border-radius:50%; background:var(--soft); border:1px solid var(--line);
           flex:none; display:inline-block; }
.pill { display:inline-block; padding:1px 10px; border-radius:99px; font-size:.85rem; font-weight:600;
        background:var(--card); color:var(--muted); border:1px solid var(--line); }
.pill.live { background:var(--live-bg); color:var(--live); border-color:transparent; }
.pill.warn { background:var(--warn-bg); color:var(--warn); }
input[type=text] { width:100%; padding:8px 10px; font:inherit; background:var(--bg); color:var(--fg);
                   border:1px solid var(--line); border-radius:6px; }
input:focus-visible, button:focus-visible, a:focus-visible { outline:2px solid var(--accent); outline-offset:1px; }
button { font:inherit; font-weight:600; padding:8px 18px; border-radius:6px; cursor:pointer;
         border:1px solid var(--accent); background:var(--accent); color:var(--on-accent); }
button:hover { background:var(--accent-dark); border-color:var(--accent-dark); }
button.secondary { background:transparent; color:var(--accent); padding:6px 14px; }
button.secondary:hover { background:var(--soft); }
button.icon { padding:0; width:2.1rem; height:2.1rem; background:transparent; color:var(--accent);
              border-color:transparent; }
button.icon:hover { background:var(--soft); border-color:var(--accent); }
button.icon.danger { color:var(--bad); } button.icon.danger:hover { border-color:var(--bad); }
form.add { display:flex; gap:8px; }
.copy { display:flex; gap:8px; margin-bottom:6px; }
.copy input { font-family:ui-monospace, SFMono-Regular, Menlo, Consolas, monospace; font-size:.88rem; }
label { display:block; margin:10px 0 4px; font-size:.9rem; font-weight:600; }
.hint, .muted { color:var(--muted); font-size:.9rem; margin:0 0 6px; }
section form button.secondary { margin-top:10px; }
pre { background:var(--card); border:1px solid var(--line); border-radius:10px; padding:10px 14px;
      overflow-x:auto; font-size:.82rem; line-height:1.4; white-space:pre-wrap; overflow-wrap:anywhere; }
.sr-only { position:absolute; width:1px; height:1px; overflow:hidden; clip:rect(0 0 0 0);
           white-space:nowrap; padding:0; border:0; margin:-1px; }
footer { max-width:62rem; margin:0 auto; padding:0 16px 24px; color:var(--muted); font-size:.82rem; }
footer a { color:inherit; }"""
