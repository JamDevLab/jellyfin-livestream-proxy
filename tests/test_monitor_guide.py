# SPDX-License-Identifier: AGPL-3.0-or-later
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path
from xml.etree import ElementTree as ET

from jellyfin_livestream_proxy import guide
from jellyfin_livestream_proxy.channels import ChannelStore
from jellyfin_livestream_proxy.jellyfin import JellyfinClient
from jellyfin_livestream_proxy.monitor import Monitor
from jellyfin_livestream_proxy.twitch import TwitchClient

from support import FakeTransport, stream_info, twitch_transport

NOW = datetime(2026, 12, 5, 19, 30, tzinfo=timezone.utc)


def make(live=None, users=None, jellyfin=True):
    store = ChannelStore(Path(tempfile.mkdtemp()) / "channels.txt")
    for name in ("nasa", "twitchgaming"):
        store.add(name)
    tw = twitch_transport(live=live, users=users)
    jf = FakeTransport()
    jf.route("GET", "/ScheduledTasks", (200, [{"Key": "RefreshGuide", "Id": "t"}]))
    jf.route("POST", "/ScheduledTasks/Running/t", (204, None))
    monitor = Monitor(store, TwitchClient("id", "s", tw),
                      JellyfinClient("http://jf", "k", jf) if jellyfin else None, 60)
    return monitor, tw, jf


def refreshes(jf):
    return sum(1 for c in jf.calls if c[0] == "POST")


class MonitorTest(unittest.TestCase):
    def test_refresh_only_on_change(self):
        live = {}
        monitor, tw, jf = make(live=live)
        monitor.poll()
        self.assertEqual(refreshes(jf), 1)  # once after the start
        monitor.poll()
        self.assertEqual(refreshes(jf), 1)
        live["nasa"] = stream_info()
        monitor.poll()
        self.assertEqual(refreshes(jf), 2)
        self.assertTrue(monitor.is_offline("twitchgaming"))
        self.assertFalse(monitor.is_offline("nasa"))
        monitor.store.add("twitch")
        monitor.channels_changed()
        monitor.poll()
        self.assertEqual(refreshes(jf), 3)

    def test_twitch_error_keeps_old_state(self):
        monitor, tw, jf = make(live={"nasa": stream_info()})
        monitor.poll()
        tw.route("GET", "/helix/streams", (500, {"message": "boom"}))
        monitor.poll()
        snap = monitor.snapshot()
        self.assertIn("nasa", snap.live)
        self.assertIn("boom", snap.twitch_error)
        self.assertFalse(monitor.is_offline("twitchgaming"))  # unsure while Twitch fails

    def test_failed_refresh_is_retried(self):
        monitor, tw, jf = make()
        jf.route("POST", "/ScheduledTasks/Running/t", (500, None))
        monitor.poll()
        self.assertTrue(monitor.snapshot().jellyfin_error)
        jf.route("POST", "/ScheduledTasks/Running/t", (204, None))
        monitor.poll()
        self.assertEqual(monitor.snapshot().jellyfin_error, "")

    def test_users_cached(self):
        monitor, tw, jf = make(users={"nasa": {"display_name": "NASA", "profile_image_url": "u"}})
        monitor.poll()
        monitor.poll()
        user_calls = [c for c in tw.calls if "/helix/users" in c[1]]
        self.assertEqual(len(user_calls), 1)
        self.assertEqual(monitor.snapshot().display_name("nasa"), "NASA")

    def test_watch_count(self):
        monitor, _, _ = make()
        monitor.watch_started("nasa")
        monitor.watch_started("nasa")
        monitor.watch_ended("nasa")
        self.assertEqual(monitor.snapshot().watching, {"nasa": 1})
        monitor.watch_ended("nasa")
        self.assertEqual(monitor.snapshot().watching, {})


class GuideTest(unittest.TestCase):
    def snapshot(self, known=True):
        monitor, _, _ = make(live={"nasa": stream_info(title='Say "hi"\nnow')},
                             users={"nasa": {"display_name": "NASA", "profile_image_url": "https://i/a.png"}},
                             jellyfin=False)
        if known:
            monitor.poll()
        return monitor.snapshot()

    def test_playlist(self):
        text = guide.playlist(self.snapshot(), "http://h:5000", refresh_channel=True,
                              token="tok", now=NOW)
        lines = text.splitlines()
        self.assertEqual(lines[0], "#EXTM3U")
        self.assertIn('tvg-id="nasa"', lines[1])
        self.assertIn('tvg-logo="https://i/a.png"', lines[1])
        self.assertTrue(lines[1].endswith(f",{guide.LIVE} NASA"))
        self.assertEqual(lines[2], "http://h:5000/stream/nasa?token=tok")
        self.assertTrue(lines[3].endswith(f",{guide.OFFLINE} twitchgaming"))
        self.assertIn("Refresh guide", lines[5])
        self.assertEqual(lines[6], f"http://h:5000/stream/{guide.REFRESH_ID}?token=tok")

    def test_playlist_without_status(self):
        text = guide.playlist(self.snapshot(known=False), "http://h")
        self.assertIn(",nasa\n", text)
        self.assertNotIn(guide.OFFLINE, text)

    def test_xmltv(self):
        root = ET.fromstring(guide.xmltv(self.snapshot(), now=NOW))
        self.assertEqual([c.get("id") for c in root.iter("channel")], ["nasa", "twitchgaming"])
        progs = {p.get("channel"): p for p in root.iter("programme")}
        nasa = progs["nasa"]
        self.assertEqual(nasa.get("start"), "20261205180000 +0000")
        self.assertEqual(nasa.get("stop"), "20261206070000 +0000")
        self.assertEqual(nasa.findtext("title"), 'Say "hi"\nnow')
        self.assertEqual(nasa.findtext("category"), "Chess")
        self.assertIsNotNone(nasa.find("live"))
        self.assertEqual(progs["twitchgaming"].findtext("title"), "Offline")
        self.assertEqual(progs["twitchgaming"].get("start"), "20261205190000 +0000")


if __name__ == "__main__":
    unittest.main()
