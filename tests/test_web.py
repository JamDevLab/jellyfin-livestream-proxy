# SPDX-License-Identifier: AGPL-3.0-or-later
"""The web server on a free port (port 0) with a fake streamlink."""

import base64
import sys
import tempfile
import threading
import unittest
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import replace
from pathlib import Path

from jellyfin_twitch_proxy.channels import ChannelStore
from jellyfin_twitch_proxy.config import Config
from jellyfin_twitch_proxy.monitor import Monitor
from jellyfin_twitch_proxy.twitch import TwitchClient
from jellyfin_twitch_proxy.web import App, make_server

from support import stream_info, twitch_transport

DATA = b"\x47" + b"x" * 187  # one MPEG-TS sized packet
FAKE_OK = [sys.executable, "-c", f"import sys; sys.stdout.buffer.write({DATA!r} * 500)"]
FAKE_FAIL = [sys.executable, "-c", "import sys; print('error: No playable streams found', file=sys.stderr); sys.exit(1)"]


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


class WebTest(unittest.TestCase):
    config = Config()
    fake = FAKE_OK
    twitch_live: dict = {}

    def setUp(self):
        self.config = replace(type(self).config, data_dir=Path(tempfile.mkdtemp()))
        self.store = ChannelStore(self.config.channels_file)
        self.store.add("alpha")
        twitch = TwitchClient("id", "s", twitch_transport(live=self.twitch_live)) if self.twitch_live else None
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
            self.assertIn(f"{self.base}/stream/alpha".encode(), body)
        for path in ("/guide.xml", "/xmltv"):
            status, body, _ = self.get(path)
            self.assertEqual(status, 200)
            self.assertIn(b'<channel id="alpha">', body)

    def test_base_url_from_host_header(self):
        _, body, _ = self.get("/playlist.m3u", {"Host": "tv.lan:5096"})
        self.assertIn(b"http://tv.lan:5096/stream/alpha", body)
        _, body, _ = self.get("/playlist.m3u", {"Host": "evil\" injected"})
        self.assertNotIn(b"injected", body)

    def test_stream(self):
        for path in ("/stream/alpha", "/proxy/alpha"):
            status, body, headers = self.get(path)
            self.assertEqual(status, 200)
            self.assertEqual(headers["Content-Type"], "video/mp2t")
            self.assertEqual(body, DATA * 500)
        self.assertEqual(self.monitor.snapshot().watching, {})

    def test_unknown_channel(self):
        self.assertEqual(self.get("/stream/beta")[0], 404)
        self.assertEqual(self.get("/stream/..%2Fetc")[0], 404)

    def test_add_remove_from_page(self):
        status, headers = self.post("/channels/add", {"channel": "https://twitch.tv/Beta"})
        self.assertEqual(status, 303)
        self.assertEqual(self.store.list(), ["alpha", "beta"])
        status, headers = self.post("/channels/add", {"channel": "no way!"})
        self.assertIn("msg=invalid", headers["Location"])
        self.post("/channels/remove", {"channel": "alpha"})
        self.assertEqual(self.store.list(), ["beta"])
        status, body, _ = self.get("/")
        self.assertEqual(status, 200)
        self.assertIn(b"beta", body)

    def test_cross_site_post_refused(self):
        status, _ = self.post("/channels/add", {"channel": "beta"}, {"Origin": "http://evil.example"})
        self.assertEqual(status, 403)
        self.assertEqual(self.store.list(), ["alpha"])
        host = self.base.split("//", 1)[1]
        status, _ = self.post("/channels/add", {"channel": "beta"}, {"Origin": f"http://{host}"})
        self.assertEqual(status, 303)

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
        status, body, _ = self.get("/stream/alpha")
        self.assertEqual(status, 502)
        self.assertIn(b"No playable streams", body)
        self.assertEqual(self.monitor.snapshot().watching, {})


class OfflineTest(WebTest):
    twitch_live = {"someone_else": stream_info()}

    def test_offline_channel_not_started(self):
        status, body, _ = self.get("/stream/alpha")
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
        self.assertEqual(self.post("/channels/add", {"channel": "beta"})[0], 401)
        self.assertEqual(self.store.list(), ["alpha"])

    def test_jellyfin_urls_need_token(self):
        for path in ("/playlist.m3u", "/guide.xml", "/stream/alpha"):
            self.assertEqual(self.get(path)[0], 403)
            self.assertEqual(self.get(path + "?token=wrong")[0], 403)
        status, body, _ = self.get("/playlist.m3u?token=0123456789abcdef")
        self.assertEqual(status, 200)
        self.assertIn(b"/stream/alpha?token=0123456789abcdef", body)
        self.assertEqual(self.get("/stream/alpha?token=0123456789abcdef")[0], 200)
        self.assertEqual(self.get("/healthz")[0], 200)


if __name__ == "__main__":
    unittest.main()
