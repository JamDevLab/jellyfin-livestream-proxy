# SPDX-License-Identifier: AGPL-3.0-or-later
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path
from xml.etree import ElementTree as ET

from jellyfin_livestream_proxy import guide
from jellyfin_livestream_proxy import monitor as monitor_mod
from jellyfin_livestream_proxy.channels import ChannelStore
from jellyfin_livestream_proxy.jellyfin import JellyfinClient
from jellyfin_livestream_proxy.monitor import Monitor
from jellyfin_livestream_proxy.twitch import TwitchClient

from support import FakeTransport, channel_info, segment, stream_info, twitch_transport

NOW = datetime(2026, 12, 5, 19, 30, tzinfo=timezone.utc)


def make(live=None, users=None, jellyfin=True, channels=None, games=None, schedules=None):
    store = ChannelStore(Path(tempfile.mkdtemp()) / "channels.txt")
    for name in ("nasa", "twitchgaming"):
        store.add(name)
    tw = twitch_transport(live=live, users=users, channels=channels, games=games, schedules=schedules)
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

    def test_refresh_channel_works_once_a_minute(self):
        monitor, _, jf = make()
        clock = [0.0]
        monitor._clock = lambda: clock[0]
        monitor.poll()
        self.assertTrue(monitor.refresh_requested())
        monitor.poll()
        self.assertEqual(refreshes(jf), 2)
        clock[0] = 59
        self.assertFalse(monitor.refresh_requested())
        monitor.poll()
        self.assertEqual(refreshes(jf), 2)
        clock[0] = 60
        self.assertTrue(monitor.refresh_requested())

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

    def test_follow_up_and_regular_refresh(self):
        monitor, tw, jf = make()
        clock = [0.0]
        monitor._clock = lambda: clock[0]
        monitor.poll()  # start: refresh, then one follow-up after Jellyfin's guide cache expired
        snap = monitor.snapshot()
        self.assertEqual((snap.jellyfin_next - snap.jellyfin_last).total_seconds(), monitor_mod.FOLLOW_UP_SECONDS)
        clock[0] = monitor_mod.FOLLOW_UP_SECONDS - 1
        monitor.poll()
        self.assertEqual(refreshes(jf), 1)
        clock[0] = monitor_mod.FOLLOW_UP_SECONDS
        monitor.poll()
        self.assertEqual(refreshes(jf), 2)
        clock[0] += monitor_mod.REGULAR_SECONDS - 1  # no change: no second follow-up
        monitor.poll()
        self.assertEqual(refreshes(jf), 2)
        clock[0] += 1
        monitor.poll()
        self.assertEqual(refreshes(jf), 3)

    def test_watch_count(self):
        monitor, _, _ = make()
        monitor.watch_started("nasa")
        monitor.watch_started("nasa")
        monitor.watch_ended("nasa")
        self.assertEqual(monitor.snapshot().watching, {"nasa": 1})
        monitor.watch_ended("nasa")
        self.assertEqual(monitor.snapshot().watching, {})


class DetailsTest(unittest.TestCase):
    USERS = {"nasa": {"display_name": "NASA"}, "twitchgaming": {"display_name": "TwitchGaming"}}

    def test_last_title_and_pictures(self):
        monitor, tw, _ = make(live={"nasa": stream_info(game_id="743")}, users=self.USERS,
                              channels={"twitchgaming": channel_info(game_id="509670")},
                              games={"509670": "https://box/509670-{width}x{height}.jpg"}, jellyfin=False)
        monitor.poll()
        snap = monitor.snapshot()
        self.assertEqual(snap.info["twitchgaming"].title, "Last time")
        self.assertEqual(snap.picture("twitchgaming"), "https://box/509670-285x380.jpg")
        self.assertRegex(snap.picture("nasa"), r"^https://img/live-1280x720\.jpg\?t=\d+$")
        monitor.poll()  # known categories are not asked again
        self.assertEqual(sum(1 for c in tw.calls if "/helix/games" in c[1]), 1)

    def test_schedule_cached(self):
        monitor, tw, _ = make(users=self.USERS, jellyfin=False, games={"743": "https://box/{width}x{height}.jpg"},
                              schedules={"nasa": {"segments": [segment("2026-12-06T18:00:00Z")]}})
        monitor.poll()
        monitor.poll()
        snap = monitor.snapshot()
        self.assertEqual([s.title for s in snap.schedule["nasa"]], ["Planned"])
        self.assertEqual(snap.schedule["twitchgaming"], [])
        self.assertEqual(sum(1 for c in tw.calls if "/helix/schedule" in c[1]), 2)  # once per channel
        self.assertEqual(snap.box_art["743"], "https://box/285x380.jpg")  # category of the plan

    def test_one_failing_schedule_keeps_the_others(self):
        monitor, tw, jf = make(live={}, users={"nasa": {}, "twitchgaming": {}},
                               schedules={"nasa": {"segments": [segment("2026-12-06T18:00:00Z")]}})
        ok = tw.routes[("GET", "/helix/schedule")]
        tw.route("GET", "/helix/schedule", lambda query, headers:
                 (500, {"message": "boom"}) if query["broadcaster_id"] == ["id-twitchgaming"] else ok(query, headers))
        monitor.poll()
        self.assertEqual([s.title for s in monitor.snapshot().schedule["nasa"]], ["Planned"])

    def test_control_characters_do_not_break_the_guide(self):
        monitor, tw, jf = make(live={"nasa": dict(stream_info(), title="a\x0bb")})
        monitor.poll()
        ET.fromstring(guide.xmltv(monitor.snapshot(), now=NOW))

    def test_schedule_off(self):
        monitor, tw, _ = make(users=self.USERS, jellyfin=False,
                              schedules={"nasa": {"segments": [segment("2026-12-06T18:00:00Z")]}})
        monitor.schedule = False
        monitor.poll()
        self.assertEqual(monitor.snapshot().schedule, {})
        self.assertFalse([c for c in tw.calls if "/helix/schedule" in c[1]])

    def test_details_error_keeps_status(self):
        monitor, tw, _ = make(live={"nasa": stream_info()}, users=self.USERS, jellyfin=False)
        tw.route("GET", "/helix/channels", (500, {"message": "boom"}))
        monitor.poll()
        snap = monitor.snapshot()
        self.assertIn("nasa", snap.live)
        self.assertEqual(snap.twitch_error, "")
        self.assertEqual(snap.picture("twitchgaming"), "")


class GuideTest(unittest.TestCase):
    def snapshot(self, known=True):
        monitor, _, _ = make(live={"nasa": stream_info(title='Say "hi"\nnow', game="Sports")},
                             users={"nasa": {"display_name": "NASA", "profile_image_url": "https://i/a.png"},
                                    "twitchgaming": {"display_name": "twitchgaming"}},
                             channels={"twitchgaming": channel_info()},
                             games={"509670": "https://box/{width}x{height}.jpg"},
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
        self.assertEqual([c.text for c in nasa.iter("category")], ["Sports", "Sports"])
        self.assertTrue(nasa.find("icon").get("src").startswith("https://img/live-1280x720.jpg?t="))
        images = {i.get("type"): i.text for i in nasa.iter("image")}
        self.assertEqual(images, {"still": nasa.find("icon").get("src"), "backdrop": nasa.find("icon").get("src")})
        self.assertIsNotNone(nasa.find("live"))
        offline = progs["twitchgaming"]
        self.assertEqual(offline.findtext("title"), "Offline")
        self.assertEqual(offline.get("start"), "20261205190000 +0000")
        self.assertIn("Last stream: Last time (Science & Technology).", offline.findtext("desc"))
        self.assertEqual([c.text for c in offline.iter("category")], ["Science & Technology"])
        self.assertEqual(offline.find("icon").get("src"), "https://box/285x380.jpg")
        self.assertEqual([(i.get("type"), i.text) for i in offline.iter("image")],
                         [("still", "https://box/285x380.jpg")])

    def test_picture_setting(self):
        snap = self.snapshot()
        for kind, nasa, offline in (("category", "", "https://box/285x380.jpg"),
                                    ("logo", "https://i/a.png", ""), ("none", "", "")):
            with self.subTest(kind=kind):
                root = ET.fromstring(guide.xmltv(snap, now=NOW, picture=kind))
                progs = {p.get("channel"): p for p in root.iter("programme")}
                self.assertEqual([i.text for i in progs["nasa"].iter("image")], [nasa] if nasa else [])
                self.assertEqual([i.text for i in progs["twitchgaming"].iter("image")],
                                 [offline] if offline else [])

    def test_planned_streams(self):
        monitor, _, _ = make(live={"nasa": stream_info()},
                             users={"nasa": {"display_name": "NASA"}, "twitchgaming": {"display_name": "TG"}},
                             schedules={
                                 "twitchgaming": {"segments": [
                                     segment("2026-12-05T21:30:00Z", "2026-12-05T23:30:00Z", "Showcase", "Sports"),
                                     segment("2026-12-20T18:00:00Z", "2026-12-20T20:00:00Z", "Too far")]},
                                 "nasa": {"segments": [
                                     segment("2026-12-05T20:00:00Z", "2026-12-05T22:00:00Z", "During live"),
                                     segment("2026-12-06T09:00:00Z", "2026-12-06T10:00:00Z", "Tomorrow")]}},
                             jellyfin=False)
        monitor.poll()
        root = ET.fromstring(guide.xmltv(monitor.snapshot(), now=NOW))

        def plan(channel):
            return [(p.get("start")[8:12], p.get("stop")[8:12], p.findtext("title"))
                    for p in root.iter("programme") if p.get("channel") == channel]
        self.assertEqual(plan("twitchgaming"), [("1900", "2130", "Offline"), ("2130", "2330", "Showcase"),
                                                ("2330", "0700", "Offline")])
        self.assertEqual(plan("nasa"), [("1800", "0700", "Hello"), ("0700", "0900", "Offline"),
                                        ("0900", "1000", "Tomorrow")])
        showcase = [p for p in root.iter("programme") if p.findtext("title") == "Showcase"][0]
        self.assertEqual([c.text for c in showcase.iter("category")], ["Sports", "Sports"])

    def test_without_twitch_api(self):
        root = ET.fromstring(guide.xmltv(self.snapshot(known=False), now=NOW))
        prog = next(root.iter("programme"))
        self.assertEqual(prog.findtext("title"), "nasa")
        self.assertIsNone(prog.find("icon"))
        self.assertIsNone(prog.find("image"))
        self.assertIsNone(prog.find("category"))

    def test_categories(self):
        self.assertEqual(guide.categories(""), [])
        self.assertEqual(guide.categories("Just Chatting"), ["Just Chatting"])
        self.assertEqual(guide.categories("Science & Technology"), ["Science & Technology", "Documentary"])
        self.assertEqual(guide.categories("EA Sports FC 26"), ["EA Sports FC 26", "Sports"])


if __name__ == "__main__":
    unittest.main()
