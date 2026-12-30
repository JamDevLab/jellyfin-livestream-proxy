# SPDX-License-Identifier: AGPL-3.0-or-later
"""The web server on a free port (port 0) with a fake streamlink."""

import base64
import http.client
import json
import sys
import tempfile
import threading
import time
import unittest
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import replace
from pathlib import Path

from jellyfin_livestream_proxy.channels import ChannelStore
from jellyfin_livestream_proxy.config import Config
from jellyfin_livestream_proxy.monitor import Monitor
from jellyfin_livestream_proxy.twitch import TwitchClient
from jellyfin_livestream_proxy.web import App, make_server

from support import channel_info, stream_info, twitch_transport

DATA = b"\x47" + b"x" * 187  # one MPEG-TS sized packet
FAKE_OK = [sys.executable, "-c", f"import sys; sys.stdout.buffer.write({DATA!r} * 500)"]
FAKE_FAIL = [sys.executable, "-c",
             "import sys; print('error: No playable streams found', file=sys.stderr); sys.exit(1)"]


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


class WebTest(unittest.TestCase):
    config = Config()
    fake = FAKE_OK
    twitch_live: dict = {}
    twitch_users: dict = {}
    twitch_channels: dict = {}

    def setUp(self):
        self.config = replace(type(self).config, data_dir=Path(tempfile.mkdtemp()))
        self.store = ChannelStore(self.config.channels_file)
        self.store.add("nasa")
        twitch = TwitchClient("id", "s", twitch_transport(live=self.twitch_live, users=self.twitch_users,
                                                     channels=self.twitch_channels)) if self.twitch_live else None
        self.monitor = Monitor(self.store, twitch, None, 60)
        if twitch:
            self.monitor.poll()
        self.server = make_server(App(self.config, self.monitor, stream_command=lambda login: self.fake),
                                  "127.0.0.1", 0)
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        self.base = f"http://127.0.0.1:{self.server.server_address[1]}"
        self.opener = urllib.request.build_opener(NoRedirect)

    def tearDown(self):
        self.server.shutdown()
        self.server.server_close()

    def assert_no_viewers(self):
        # The server sends the last byte before its finally block ends the viewer.
        for _ in range(100):
            if not self.monitor.snapshot().watching:
                return
            time.sleep(0.01)
        self.assertEqual(self.monitor.snapshot().watching, {})

    def get(self, path, headers=None):
        try:
            with self.opener.open(urllib.request.Request(self.base + path, headers=headers or {})) as r:
                return r.status, r.read(), r.headers
        except urllib.error.HTTPError as exc:
            return exc.code, exc.read(), exc.headers

    def post(self, path, data, headers=None):
        body = urllib.parse.urlencode(data).encode()
        request = urllib.request.Request(self.base + path, data=body, headers=headers or {})
        try:
            with self.opener.open(request) as r:
                return r.status, r.headers
        except urllib.error.HTTPError as exc:
            return exc.code, exc.headers


class OpenServerTest(WebTest):
    def test_playlist_guide_and_aliases(self):
        for path in ("/playlist.m3u", "/m3u"):
            status, body, headers = self.get(path)
            self.assertEqual(status, 200)
            self.assertIn(f"{self.base}/stream/nasa".encode(), body)
        for path in ("/guide.xml", "/xmltv"):
            status, body, _ = self.get(path)
            self.assertEqual(status, 200)
            self.assertIn(b'<channel id="nasa">', body)

    def test_base_url_from_host_header(self):
        _, body, _ = self.get("/playlist.m3u", {"Host": "tv.lan:5096"})
        self.assertIn(b"http://tv.lan:5096/stream/nasa", body)
        _, body, _ = self.get("/playlist.m3u", {"Host": "evil\" injected"})
        self.assertNotIn(b"injected", body)

    def test_stream(self):
        for path in ("/stream/nasa", "/proxy/nasa"):
            status, body, headers = self.get(path)
            self.assertEqual(status, 200)
            self.assertEqual(headers["Content-Type"], "video/mp2t")
            self.assertEqual(body, DATA * 500)
        self.assert_no_viewers()

    def test_unknown_channel(self):
        self.assertEqual(self.get("/stream/twitchgaming")[0], 404)
        self.assertEqual(self.get("/stream/..%2Fetc")[0], 404)

    def test_add_remove_from_page(self):
        status, headers = self.post("/channels/add", {"channel": "https://twitch.tv/TwitchGaming"})
        self.assertEqual(status, 303)
        self.assertEqual(self.store.list(), ["nasa", "twitchgaming"])
        status, headers = self.post("/channels/add", {"channel": "no way!"})
        self.assertIn("msg=invalid", headers["Location"])
        self.post("/channels/remove", {"channel": "nasa"})
        self.assertEqual(self.store.list(), ["twitchgaming"])
        status, body, _ = self.get("/")
        self.assertEqual(status, 200)
        self.assertIn(b"twitchgaming", body)

    def test_cross_site_post_refused(self):
        status, _ = self.post("/channels/add", {"channel": "twitchgaming"}, {"Origin": "http://evil.example"})
        self.assertEqual(status, 403)
        self.assertEqual(self.store.list(), ["nasa"])
        host = self.base.split("//", 1)[1]
        status, _ = self.post("/channels/add", {"channel": "twitchgaming"}, {"Origin": f"http://{host}"})
        self.assertEqual(status, 303)

    def test_import_export(self):
        status, headers = self.post("/channels/import", {"channels": "twitchgaming\ntwitch\nbad name\nnasa"})
        self.assertEqual(status, 303)
        self.assertIn("msg=imported&n=2&skipped=1", headers["Location"])
        self.assertEqual(self.store.list(), ["nasa", "twitchgaming", "twitch"])
        status, body, headers = self.get("/channels.txt")
        self.assertEqual(status, 200)
        self.assertEqual(body, b"nasa\ntwitchgaming\ntwitch\n")
        self.assertIn("attachment", headers["Content-Disposition"])
        _, body, _ = self.get("/?msg=imported&n=2&skipped=1")
        self.assertIn(b"Imported 2 new channels. 1 lines", body)

    def test_import_of_a_full_text_field(self):
        names = "\r\n".join(f"channel{i:03d}" for i in range(666))  # about 8000 characters
        status, _ = self.post("/channels/import", {"channels": names})
        self.assertEqual(status, 303)
        self.assertEqual(len(self.store.list()), 667)

    def test_bad_content_length(self):
        for value in ("-1", "abc"):
            conn = http.client.HTTPConnection(self.base.split("//")[1], timeout=5)
            conn.putrequest("POST", "/channels/add")
            conn.putheader("Content-Length", value)
            conn.endheaders()
            self.assertEqual(conn.getresponse().status, 400)
            conn.close()

    def test_token_not_logged(self):
        with self.assertLogs("jellyfin_livestream_proxy", "DEBUG") as logs:
            self.get("/playlist.m3u?token=s3cret&x=1")
        self.assertNotIn("s3cret", "".join(logs.output))

    def test_language(self):
        _, body, _ = self.get("/", {"Accept-Language": "de-DE,de;q=0.9,en;q=0.8"})
        self.assertIn(b'<html lang="de">', body)
        self.assertIn("Kanal hinzufügen".encode(), body)
        _, body, headers = self.get("/?lang=en", {"Accept-Language": "de"})
        self.assertIn(b'<html lang="en">', body)
        self.assertIn("lang=en", headers["Set-Cookie"])
        _, body, _ = self.get("/log", {"Accept-Language": "de", "Cookie": "lang=en"})
        self.assertIn(b"Newest first", body)
        _, body, _ = self.get("/?lang=xx", {"Accept-Language": "fr, de;q=0.5"})
        self.assertIn(b'<html lang="de">', body)

    def test_app_shell(self):
        status, body, headers = self.get("/manifest.webmanifest")
        self.assertEqual(status, 200)
        self.assertEqual(headers["Content-Type"], "application/manifest+json")
        manifest = json.loads(body)
        self.assertEqual(manifest["start_url"], "/")
        for icon in manifest["icons"]:
            self.assertEqual(self.get(icon["src"])[0], 200)
        status, body, headers = self.get("/sw.js")
        self.assertEqual(status, 200)
        self.assertIn(b"jlp-", body)
        self.assertIn(b"event.request.method !== 'GET'", body)
        self.assertIn(b"'/stream/'", body)
        self.assertEqual(self.get("/apple-touch-icon.png")[0], 200)
        self.assertEqual(self.get("/offline.html")[0], 200)
        _, body, _ = self.get("/")
        self.assertIn(b'rel="manifest"', body)

    def test_page_escapes(self):
        status, body, _ = self.get("/?msg=added&channel=<script>")
        self.assertNotIn(b"<script>alert", body)
        self.assertNotIn(b"Added <script>", body)
        self.assertEqual(self.get("/log")[0], 200)
        self.assertEqual(self.get("/healthz")[0], 200)
        self.assertEqual(self.get("/favicon.svg")[0], 200)


class FailingStreamTest(WebTest):
    fake = FAKE_FAIL

    def test_streamlink_error(self):
        status, body, _ = self.get("/stream/nasa")
        self.assertEqual(status, 502)
        self.assertIn(b"No playable streams", body)
        self.assert_no_viewers()


class OfflineTest(WebTest):
    twitch_live = {"twitch": stream_info()}
    twitch_users = {"nasa": {"display_name": "NASA"}}
    twitch_channels = {"nasa": channel_info(title="Moon <landing>")}

    def test_last_stream_shown(self):
        _, body, _ = self.get("/")
        self.assertIn(b"Last stream: Moon &lt;landing&gt;", body)

    def test_offline_channel_not_started(self):
        status, body, _ = self.get("/stream/nasa")
        self.assertEqual(status, 404)
        self.assertIn(b"offline", body)


class ProtectedTest(WebTest):
    config = Config(web_password="correct horse", access_token="0123456789abcdef")

    def auth(self, password):
        return {"Authorization": "Basic " + base64.b64encode(f"admin:{password}".encode()).decode()}

    def test_page_needs_password(self):
        self.assertEqual(self.get("/")[0], 401)
        self.assertEqual(self.get("/", self.auth("wrong"))[0], 401)
        self.assertEqual(self.get("/", self.auth("correct horse"))[0], 200)
        self.assertEqual(self.post("/channels/add", {"channel": "twitchgaming"})[0], 401)
        self.assertEqual(self.store.list(), ["nasa"])

    def test_page_shows_token_only_with_password(self):
        self.assertIn(b"token=0123456789abcdef", self.get("/", self.auth("correct horse"))[1])
        app = self.server.RequestHandlerClass.app
        app.config = replace(app.config, web_password="")
        body = self.get("/")[1]
        self.assertNotIn(b"0123456789abcdef", body)
        self.assertIn(b"JLP_WEB_PASSWORD", body)

    def test_jellyfin_urls_need_token(self):
        for path in ("/playlist.m3u", "/guide.xml", "/stream/nasa"):
            self.assertEqual(self.get(path)[0], 403)
            self.assertEqual(self.get(path + "?token=wrong")[0], 403)
        status, body, _ = self.get("/playlist.m3u?token=0123456789abcdef")
        self.assertEqual(status, 200)
        self.assertIn(b"/stream/nasa?token=0123456789abcdef", body)
        self.assertEqual(self.get("/stream/nasa?token=0123456789abcdef")[0], 200)
        self.assertEqual(self.get("/healthz")[0], 200)

    def test_app_shell_and_list_without_password(self):
        for path in ("/manifest.webmanifest", "/sw.js", "/icon-192.png", "/offline.html"):
            self.assertEqual(self.get(path)[0], 200, path)
        self.assertEqual(self.get("/channels.txt")[0], 401)
        self.assertEqual(self.post("/channels/import", {"channels": "twitchgaming"})[0], 401)
        self.assertEqual(self.store.list(), ["nasa"])


if __name__ == "__main__":
    unittest.main()
