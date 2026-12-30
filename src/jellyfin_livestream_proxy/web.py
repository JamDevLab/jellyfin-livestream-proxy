# SPDX-License-Identifier: AGPL-3.0-or-later
"""The HTTP server: playlist, guide and streams for Jellyfin, plus a small web page.

Jellyfin reads ``/playlist.m3u``, ``/guide.xml`` and ``/stream/<channel>``;
these need no password. The web page and its actions are protected with
HTTP basic auth when ``JLP_WEB_PASSWORD`` is set. Standard library only.
"""

from __future__ import annotations

import base64
import binascii
import collections
import hmac
import html
import http.cookies
import json
import logging
import re
import urllib.parse
from datetime import datetime
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from importlib import resources
from typing import Callable

from . import __version__, guide, i18n
from .channels import normalize
from .config import Config
from .monitor import Monitor
from .streaming import StreamError, StreamProcess

log = logging.getLogger(__name__)

PROJECT_URL = "https://github.com/JamDevLab/jellyfin-livestream-proxy"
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


# Icons in the package; the PNGs are made from favicon.svg by tools/make-icons.mjs.
ICONS = {
    "/favicon.svg": "image/svg+xml",
    "/icon-192.png": "image/png",
    "/icon-512.png": "image/png",
    "/icon-maskable-512.png": "image/png",
    "/apple-touch-icon.png": "image/png",
}


def _asset(name: str) -> bytes:
    return resources.files(__package__).joinpath("assets", name).read_bytes()


def _manifest() -> bytes:
    """Web app manifest: lets phones install the web page as an app."""
    icons = [{"src": "/favicon.svg", "sizes": "any", "type": "image/svg+xml"},
             {"src": "/icon-192.png", "sizes": "192x192", "type": "image/png"},
             {"src": "/icon-512.png", "sizes": "512x512", "type": "image/png"},
             {"src": "/icon-maskable-512.png", "sizes": "512x512", "type": "image/png", "purpose": "maskable"}]
    return json.dumps({
        "name": "jellyfin-livestream-proxy",
        "short_name": "Livestream Proxy",
        "description": "Twitch channels as Live TV in Jellyfin",
        "id": "/", "start_url": "/", "scope": "/",
        "display": "standalone",
        "background_color": "#121019",
        "theme_color": "#5B3FA0",
        "icons": icons,
    }, indent=1).encode()


class Handler(BaseHTTPRequestHandler):
    app: App
    lang = "en"
    server_version = f"jellyfin-livestream-proxy/{__version__}"

    def log_message(self, fmt: str, *args) -> None:
        line = re.sub(r"\btoken=[^&\s\"]+", "token=***", fmt % args)  # people paste these logs into issues
        log.debug("%s %s", self.address_string(), line)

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
                   {"WWW-Authenticate": 'Basic realm="jellyfin-livestream-proxy", charset="UTF-8"'})
        return False

    def _token_ok(self, query: str) -> bool:
        """Playlist, guide and streams need ?token= when JLP_ACCESS_TOKEN is set."""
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
        # App shell for browsers and the installed app; no secrets, so no password.
        if path in ICONS:
            return self._send(HTTPStatus.OK, _asset(path[1:]), ICONS[path])
        if path == "/manifest.webmanifest":
            return self._send(HTTPStatus.OK, _manifest(), "application/manifest+json")
        if path == "/sw.js":
            return self._send(HTTPStatus.OK, SERVICE_WORKER.replace("{version}", __version__).encode(),
                              "text/javascript; charset=utf-8")
        if path == "/offline.html":
            return self._send(HTTPStatus.OK, self._page_offline(), "text/html; charset=utf-8")
        if path in ("/playlist.m3u", "/m3u", "/guide.xml", "/xmltv") or path.startswith(("/stream/", "/proxy/")):
            if not self._token_ok(url.query):
                return
        if path in ("/playlist.m3u", "/m3u"):
            return self._playlist()
        if path in ("/guide.xml", "/xmltv"):
            return self._guide()
        if path.startswith(("/stream/", "/proxy/")):
            return self._stream(path.split("/", 2)[2])
        if path in ("/", "/log"):
            if self._authorized():
                query = urllib.parse.parse_qs(url.query)
                headers = self._choose_language(query)
                page = self._page_index(query) if path == "/" else self._page_log()
                self._send(HTTPStatus.OK, page, "text/html; charset=utf-8", headers)
            return
        if path == "/channels.txt":
            if self._authorized():
                body = "".join(c + "\n" for c in self.app.monitor.store.list())
                self._send(HTTPStatus.OK, body.encode(), "text/plain; charset=utf-8",
                           {"Content-Disposition": 'attachment; filename="channels.txt"'})
            return
        self._text(HTTPStatus.NOT_FOUND, "Not found")

    def _choose_language(self, query: dict) -> dict:
        """Sets self.lang; ?lang=de|en also stores the choice in a cookie."""
        chosen = (query.get("lang") or [""])[0]
        cookie = http.cookies.SimpleCookie()
        try:
            cookie.load(self.headers.get("Cookie", ""))
        except http.cookies.CookieError:
            pass
        stored = cookie["lang"].value if "lang" in cookie else None
        self.lang = i18n.pick(chosen or stored, self.headers.get("Accept-Language"))
        if chosen in i18n.LANGS:
            return {"Set-Cookie": f"lang={chosen}; Path=/; Max-Age=31536000; SameSite=Lax"}
        return {}

    def do_POST(self) -> None:
        path = urllib.parse.urlsplit(self.path).path
        if not self._authorized() or not self._same_origin():
            return
        header = self.headers.get("Content-Length") or "0"
        if not (header.isascii() and header.isdigit()):
            return self._text(HTTPStatus.BAD_REQUEST, "Bad Content-Length")
        length = int(header)
        if length > 64_000:  # the import field: 8000 characters, up to 6 bytes each when encoded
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
        if path == "/channels/import":
            added, invalid = store.merge((form.get("channels") or [""])[0])
            if added:
                log.info("channels imported: %s", ", ".join(added))
                monitor.channels_changed()
            return self._redirect(f"/?msg=imported&n={len(added)}&skipped={invalid}")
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
        self._send(HTTPStatus.OK, guide.xmltv(self.app.monitor.snapshot(), picture=self.app.config.picture),
                   "application/xml; charset=utf-8")

    def _stream(self, name: str) -> None:
        monitor = self.app.monitor
        if name in (guide.REFRESH_ID, OLD_REFRESH_NAME):
            if monitor.refresh_requested():
                log.info("refresh channel opened: refreshing the Jellyfin guide")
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

    def _t(self, key: str, **values) -> str:
        return i18n.t(self.lang, key, **values)

    def _layout(self, title: str, current: str, body: str) -> bytes:
        t = self._t
        tabs = "".join(
            f'<a class="tab{" current" if key == current else ""}" href="{href}"'
            f'{" aria-current=page" if key == current else ""}>{t("tab." + key)}</a>'
            for key, href in (("channels", "/"), ("log", "/log")))
        other = "de" if self.lang == "en" else "en"
        here = "/" if current == "channels" else "/log"
        switch = (f'<a class="tab lang" href="{here}?lang={other}" hreflang="{other}" lang="{other}">'
                  f'{t("switch")}</a>')
        year = datetime.now().year
        page = f"""<!DOCTYPE html>
<html lang="{self.lang}"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<title>{html.escape(title)} · jellyfin-livestream-proxy</title>
<link rel="icon" href="/favicon.svg" type="image/svg+xml">
<link rel="manifest" href="/manifest.webmanifest">
<link rel="apple-touch-icon" href="/apple-touch-icon.png">
<meta name="apple-mobile-web-app-title" content="Livestream Proxy">
<meta name="theme-color" content="#5B3FA0" media="(prefers-color-scheme: light)">
<meta name="theme-color" content="#1b1825" media="(prefers-color-scheme: dark)">
<style>{CSS}</style></head><body>
<nav><a class="brand" href="/" aria-label="jellyfin-livestream-proxy">
<img src="/favicon.svg" width="28" height="28" alt="">
<span>jellyfin-livestream-proxy</span></a>{tabs}{switch}</nav>
<main>{body}</main>
<footer>jellyfin-livestream-proxy {__version__} · AGPL-3.0-or-later · Copyright (C) {year} JamDevLab ·
<a href="{PROJECT_URL}">{t("footer.source")}</a></footer>
<script>{SCRIPT}</script>
</body></html>"""
        return page.encode("utf-8")

    def _notice(self, query: dict) -> str:
        msg = (query.get("msg") or [""])[0]
        kinds = {"added": "ok", "removed": "ok", "invalid": "bad", "refreshed": "ok",
                 "refresh-failed": "bad", "imported": "ok"}
        if msg not in kinds:
            return ""
        if msg == "imported":
            def count(key: str) -> int:
                value = (query.get(key) or ["0"])[0]
                return int(value) if value.isdigit() else 0
            text = self._t("msg.imported", n=count("n"))
            if count("skipped"):
                text += " " + self._t("msg.skipped", n=count("skipped"))
        else:
            channel = html.escape(normalize((query.get("channel") or [""])[0]) or "")
            text = self._t("msg." + msg, c=channel)
        return f'<p class="notice {kinds[msg]}" role="status">{text}</p>'

    def _page_index(self, query: dict) -> bytes:
        snap = self.app.monitor.snapshot()
        config = self.app.config
        esc = html.escape
        t = self._t
        base = self._base_url()

        def fmt_time(value: datetime | None) -> str:
            return value.astimezone().strftime("%H:%M:%S") if value else t("never")

        def state(kind: str, label: str, detail: str) -> str:
            return f'<span class="{kind}">{t("state." + label)}</span><small>{detail}</small>'

        if not config.twitch_enabled:
            twitch = state("warn", "unset", t("twitch.unset"))
        elif snap.twitch_error:
            twitch = state("bad", "error", esc(snap.twitch_error))
        else:
            twitch = state("ok", "ok", t("last.check", t=fmt_time(snap.last_poll)))
        if not config.jellyfin_enabled:
            jelly = state("warn", "unset", t("jellyfin.unset"))
        elif snap.jellyfin_error:
            jelly = state("bad", "error", esc(snap.jellyfin_error))
        else:
            jelly = state("ok", "ok", t("last.refresh", t=fmt_time(snap.jellyfin_last)))
            if snap.jellyfin_next:
                jelly += f'<small>{t("next.refresh", t=snap.jellyfin_next.astimezone().strftime("%H:%M"))}</small>'
        cards = (f'<div class="cards"><div><small>{t("card.channels")}</small><b>{len(snap.channels)}</b></div>'
                 f'<div><small>{t("card.live")}</small><b>{len(snap.live)}</b></div>'
                 f'<div><small>{t("card.twitch")}</small>{twitch}</div>'
                 f'<div><small>{t("card.jellyfin")}</small>{jelly}</div></div>')

        rows = []
        for number, login in enumerate(snap.channels, start=1):
            stream = snap.live.get(login)
            if stream:
                status = f'<span class="pill live">● {t("pill.live")}</span>'
                viewers = t("viewers", n=i18n.number(self.lang, stream.viewers))
                now = (f'{esc(stream.title)}<small>{esc(stream.game)}'
                       f'{" · " if stream.game else ""}{viewers}</small>')
            elif snap.known:
                status = f'<span class="pill">{t("pill.offline")}</span>'
                last = snap.info.get(login)
                now = (f'<small>{t("last", t=esc(last.title))}{" · " + esc(last.game) if last.game else ""}</small>'
                       if last and last.title else "")
            else:
                status = f'<span class="pill warn">{t("pill.unknown")}</span>'
                now = ""
            watching = snap.watching.get(login, 0)
            if watching:
                now += f'<small class="ok">{t("watching", n=watching)}</small>'
            logo = snap.image(login)
            avatar = (f'<img class="avatar" src="{esc(logo)}" alt="" loading="lazy" referrerpolicy="no-referrer">'
                      if logo else '<span class="avatar"></span>')
            raw_name = snap.display_name(login)
            tools = (self._button("/channels/up", login, "↑", t("move.up", c=raw_name))
                     + self._button("/channels/down", login, "↓", t("move.down", c=raw_name))
                     + self._button("/channels/remove", login, "✕", t("remove", c=raw_name), "danger"))
            rows.append(f"""<tr><td class="num">{number}</td>
<td class="ch"><div class="who">{avatar}<div><a href="https://www.twitch.tv/{login}" rel="noreferrer">\
{esc(raw_name)}</a><small>{login}</small></div></div></td><td class="st">{status}</td>
<td class="now">{now}</td><td class="tools">{tools}</td></tr>""")
        if rows:
            table = (f'<table><thead><tr><th>#</th><th>{t("th.channel")}</th><th>{t("th.status")}</th>'
                     f'<th>{t("th.now")}</th><th><span class="sr-only">{t("th.actions")}</span></th></tr></thead>'
                     f'<tbody>{"".join(rows)}</tbody></table>')
        else:
            table = f'<p class="muted">{t("empty")}</p>'

        refresh = (f'<form method="post" action="/jellyfin/refresh"><button class="secondary">'
                   f'{t("jf.refresh")}</button></form>' if config.jellyfin_enabled else "")
        # Without a password anyone who opens this page could read the token.
        suffix = f"?token={config.access_token}" if config.access_token and config.web_password else ""
        token_hint = (f'<p class="hint">{t("jf.token")}</p>' if config.access_token and not config.web_password else "")
        urls = "".join(
            f'<label for="{key}">{t("jf." + key)}</label><div class="copy"><input id="{key}" type="text" readonly '
            f'value="{esc(base + path + suffix)}"><button type="button" class="secondary" data-copy="{key}" '
            f'data-done="{t("copied")}">{t("copy")}</button></div>'
            for key, path in (("m3u", "/playlist.m3u"), ("xmltv", "/guide.xml")))
        body = f"""<h1>{t("tab.channels")}</h1>{self._notice(query)}{cards}
<section><h2>{t("add.title")}</h2>
<form class="add" method="post" action="/channels/add">
<label class="sr-only" for="channel">{t("add.label")}</label>
<input id="channel" name="channel" type="text" placeholder="{t("add.placeholder")}" required maxlength="80"
 autocomplete="off" autocapitalize="none" spellcheck="false">
<button>{t("add.button")}</button></form></section>
<section class="list">{table}</section>
<section><h2>Jellyfin</h2>
<p class="hint">{t("jf.hint")}</p>{token_hint}{urls}{refresh}</section>
<section><details><summary><h2>{t("io.title")}</h2></summary>
<p class="hint">{t("io.hint")}</p>
<form method="post" action="/channels/import">
<label for="channels">{t("io.label")}</label>
<textarea id="channels" name="channels" rows="5" maxlength="8000" autocapitalize="none"
 spellcheck="false" placeholder="nasa&#10;twitch.tv/esa"></textarea>
<label for="file">{t("io.file")}</label><input id="file" type="file" accept=".txt,text/plain" data-into="channels">
<div class="row"><button>{t("io.import")}</button>
<a class="button secondary" href="/channels.txt" download>{t("io.export")}</a></div></form>
</details></section>"""
        return self._layout(t("tab.channels"), "channels", body)

    @staticmethod
    def _button(action: str, login: str, label: str, title: str, kind: str = "") -> str:
        return (f'<form method="post" action="{action}"><input type="hidden" name="channel" value="{login}">'
                f'<button class="icon {kind}" title="{html.escape(title)}" aria-label="{html.escape(title)}">'
                f'{label}</button></form>')

    def _page_log(self) -> bytes:
        lines = list(self.app.logs.lines)[-300:]
        text = html.escape("\n".join(reversed(lines))) or self._t("log.empty")
        body = f'<h1>Log</h1><p class="hint">{self._t("log.hint", n=len(lines))}</p><pre>{text}</pre>'
        return self._layout("Log", "log", body)

    def _page_offline(self) -> bytes:
        """Shown by the service worker of the installed app when the server is down."""
        self._choose_language({})
        t = self._t
        return f"""<!DOCTYPE html>
<html lang="{self.lang}"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{t("offline.title")} · jellyfin-livestream-proxy</title><style>{CSS}</style></head><body>
<main><h1>{t("offline.title")}</h1><p>{t("offline.text")}</p>
<p><a class="button" href="/">{t("offline.retry")}</a></p></main></body></html>""".encode()


SCRIPT = """\
document.querySelectorAll('[data-copy]').forEach(function (b) {
  var label = b.textContent;
  b.addEventListener('click', function () {
    var f = document.getElementById(b.dataset.copy); f.select();
    (navigator.clipboard ? navigator.clipboard.writeText(f.value) : Promise.reject())
      .catch(function () { document.execCommand('copy'); })
      .finally(function () {
        b.textContent = b.dataset.done;
        setTimeout(function () { b.textContent = label; }, 1500);
      });
  });
});
document.querySelectorAll('button.danger').forEach(function (b) {
  b.form.addEventListener('submit', function (e) { if (!confirm(b.title + '?')) e.preventDefault(); });
});
document.querySelectorAll('input[data-into]').forEach(function (input) {
  input.addEventListener('change', function () {
    var file = input.files[0]; if (!file) return;
    file.text().then(function (text) { document.getElementById(input.dataset.into).value = text; });
  });
});
// Service workers only run on https or localhost; on plain http the page works without one.
if ('serviceWorker' in navigator && window.isSecureContext) {
  navigator.serviceWorker.register('/sw.js').catch(function () {});
}"""

# Network first: the page always shows live data. Only when the server cannot
# be reached does the installed app show the cached offline page. Streams,
# playlist, guide and form posts are never touched.
SERVICE_WORKER = """\
const CACHE = 'jlp-{version}';
const OFFLINE = '/offline.html';
self.addEventListener('install', function (event) {
  event.waitUntil(caches.open(CACHE).then(function (c) { return c.addAll([OFFLINE, '/favicon.svg']); }));
  self.skipWaiting();
});
self.addEventListener('activate', function (event) {
  event.waitUntil(caches.keys().then(function (keys) {
    var old = keys.filter(function (k) { return k !== CACHE; });
    return Promise.all(old.map(function (k) { return caches.delete(k); }));
  }).then(function () { return self.clients.claim(); }));
});
// Never touch form posts, streams, playlist, guide or the channel list download.
const SKIP = ['/stream/', '/proxy/', '/playlist.m3u', '/m3u', '/guide.xml', '/xmltv', '/channels.txt'];
self.addEventListener('fetch', function (event) {
  if (event.request.method !== 'GET' || event.request.mode !== 'navigate') return;
  var path = new URL(event.request.url).pathname;
  if (SKIP.some(function (p) { return path.indexOf(p) === 0; })) return;
  event.respondWith(fetch(event.request).catch(function () { return caches.match(OFFLINE); }));
});
"""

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
html { -webkit-text-size-adjust:100%; }
body { margin:0; background:var(--bg); color:var(--fg); font:16px/1.5 system-ui, sans-serif; }
main { max-width:62rem; margin:0 auto; padding:0 16px 24px; }
a { color:var(--accent); }
nav { position:sticky; top:0; z-index:10; display:flex; flex-wrap:wrap; gap:4px 6px; align-items:center;
      padding:4px 16px; padding-top:max(4px, env(safe-area-inset-top)); background:var(--card);
      border-bottom:1px solid var(--line); }
nav .brand { display:flex; align-items:center; gap:10px; font-weight:700; margin-right:14px;
             color:var(--fg); text-decoration:none; min-height:44px; }
nav a.tab { display:inline-flex; align-items:center; min-height:44px; padding:0 12px; border-radius:6px;
            text-decoration:none; font-weight:600; color:var(--muted); }
nav a.tab:hover { background:var(--soft); }
nav a.tab.current { background:var(--accent-bg); color:var(--accent); }
nav a.lang { margin-left:auto; font-weight:500; }
h1 { font-size:1.45rem; margin:1.2rem 0 .6rem; }
h2 { font-size:1.05rem; margin:.4rem 0 .6rem; }
section { background:var(--card); border:1px solid var(--line); border-radius:10px;
          padding:12px 16px; margin:12px 0; min-width:0; }
summary { cursor:pointer; min-height:44px; display:flex; align-items:center; }
summary h2 { display:inline; margin:0; }
.cards { display:grid; grid-template-columns:repeat(auto-fit, minmax(10rem, 1fr)); gap:12px; }
.cards > div { background:var(--card); border:1px solid var(--line); border-radius:10px;
               padding:10px 14px; min-width:0; overflow-wrap:anywhere; }
.cards small { display:block; color:var(--muted); font-size:.8rem; }
.cards b { font-size:1.4rem; }
.cards span { font-weight:600; }
/* The message after an action hides itself after 6 seconds; no script needed. */
.notice { padding:8px 14px; border-radius:8px; margin:8px 0; max-height:8rem; overflow:hidden;
          animation:hide .4s 6s forwards; }
@keyframes hide { to { opacity:0; max-height:0; padding-top:0; padding-bottom:0; margin:0; } }
.notice.ok { background:var(--ok-bg); } .notice.bad { background:var(--bad-bg); }
.ok { color:var(--ok); } .bad { color:var(--bad); } .warn { color:var(--warn); }
table { border-collapse:collapse; width:100%; }
th, td { text-align:left; padding:8px 10px; vertical-align:middle; }
th { font-size:.8rem; color:var(--muted); font-weight:600; border-bottom:1px solid var(--line); }
tbody tr:nth-child(even) { background:var(--soft); }
td.num { color:var(--muted); width:2.5rem; }
td.now small, .who small { display:block; color:var(--muted); font-size:.82rem; }
td.now { overflow-wrap:anywhere; }
td.tools { white-space:nowrap; text-align:right; }
td.tools form { display:inline; }
/* break-word, not anywhere: the name column keeps the width of the longest name. */
.who { display:flex; align-items:center; gap:10px; min-width:0; overflow-wrap:break-word; }
.avatar { width:36px; height:36px; border-radius:50%; background:var(--soft); border:1px solid var(--line);
           flex:none; display:inline-block; }
.pill { display:inline-block; padding:1px 10px; border-radius:99px; font-size:.85rem; font-weight:600;
        background:var(--card); color:var(--muted); border:1px solid var(--line); white-space:nowrap; }
.pill.live { background:var(--live-bg); color:var(--live); border-color:transparent; }
.pill.warn { background:var(--warn-bg); color:var(--warn); }
input[type=text], textarea { width:100%; padding:10px; font:inherit; background:var(--bg); color:var(--fg);
                             border:1px solid var(--line); border-radius:6px; }
textarea { font-family:ui-monospace, monospace; font-size:.9rem; resize:vertical; }
input[type=file] { font:inherit; max-width:100%; }
input:focus-visible, textarea:focus-visible, button:focus-visible, a:focus-visible, summary:focus-visible {
  outline:2px solid var(--accent); outline-offset:1px; }
button, a.button { display:inline-flex; align-items:center; justify-content:center; min-height:44px;
         font:inherit; font-weight:600; padding:0 18px; border-radius:6px; cursor:pointer; text-decoration:none;
         border:1px solid var(--accent); background:var(--accent); color:var(--on-accent); }
button:hover, a.button:hover { background:var(--accent-dark); border-color:var(--accent-dark); }
button.secondary, a.button.secondary { background:transparent; color:var(--accent); padding:0 14px; }
button.secondary:hover, a.button.secondary:hover { background:var(--soft); }
button.icon { padding:0; width:2.75rem; height:2.75rem; background:transparent; color:var(--accent);
              border-color:transparent; }
button.icon:hover { background:var(--soft); border-color:var(--accent); }
button.icon.danger { color:var(--bad); } button.icon.danger:hover { border-color:var(--bad); }
form.add, .copy, .row { display:flex; gap:8px; flex-wrap:wrap; }
form.add input, .copy input { flex:1 1 12rem; min-width:0; }
.copy { margin-bottom:6px; }
.copy input { font-family:ui-monospace, monospace; font-size:.88rem; }
.row { margin-top:12px; }
label { display:block; margin:10px 0 4px; font-size:.9rem; font-weight:600; }
.hint, .muted { color:var(--muted); font-size:.9rem; margin:0 0 6px; }
section form button.secondary { margin-top:10px; }
pre { background:var(--card); border:1px solid var(--line); border-radius:10px; padding:10px 14px;
      overflow-x:auto; font-size:.82rem; line-height:1.4; white-space:pre-wrap; overflow-wrap:anywhere; }
.sr-only { position:absolute; width:1px; height:1px; overflow:hidden; clip:rect(0 0 0 0);
           white-space:nowrap; padding:0; border:0; margin:-1px; }
footer { max-width:62rem; margin:0 auto; padding:0 16px 24px;
         padding-bottom:max(24px, env(safe-area-inset-bottom));
         color:var(--muted); font-size:.82rem; }
footer a { color:inherit; }
/* Phones: each channel becomes a small card, nothing scrolls sideways. */
@media (max-width: 40rem) {
  nav .brand span { display:none; }
  section.list { padding:4px 8px; }
  thead { position:absolute; width:1px; height:1px; overflow:hidden; clip:rect(0 0 0 0); }
  tbody tr { display:grid; grid-template-columns:1.6rem minmax(0, 1fr) auto; align-items:center;
             grid-template-areas:"num ch st" "num now now" "num tools tools"; padding:6px 0;
             border-bottom:1px solid var(--line); }
  tbody tr:nth-child(even) { background:none; }
  tbody tr:last-child { border-bottom:0; }
  td { padding:2px 4px; }
  td.num { grid-area:num; width:auto; align-self:start; padding-top:12px; }
  td.ch { grid-area:ch; } td.st { grid-area:st; } td.now { grid-area:now; }
  td.now:empty { display:none; }
  td.tools { grid-area:tools; text-align:left; }
}"""
