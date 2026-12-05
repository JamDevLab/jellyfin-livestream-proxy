# SPDX-License-Identifier: AGPL-3.0-or-later
import unittest
from datetime import datetime, timezone

from jellyfin_livestream_proxy.fetch import HttpError
from jellyfin_livestream_proxy.jellyfin import JellyfinClient
from jellyfin_livestream_proxy.twitch import TwitchClient

from support import FakeTransport, segment, stream_info, twitch_transport


class TwitchTest(unittest.TestCase):
    def test_streams_and_users(self):
        fake = twitch_transport(live={"a": stream_info(title="Hi", viewers=7)},
                                users={"a": {"display_name": "A", "profile_image_url": "https://img/a.png"}})
        client = TwitchClient("id", "secret", fake)
        live = client.streams(["a", "b"])
        self.assertEqual(list(live), ["a"])
        self.assertEqual(live["a"].title, "Hi")
        self.assertEqual(live["a"].viewers, 7)
        self.assertEqual(live["a"].started_at, datetime(2026, 12, 5, 18, tzinfo=timezone.utc))
        users = client.users(["a", "b"])
        self.assertEqual(users["a"].display_name, "A")
        self.assertNotIn("b", users)
        # one token request for both API calls
        self.assertEqual(sum(1 for c in fake.calls if c[0] == "POST"), 1)
        self.assertEqual(fake.calls[1][2]["Client-ID"], "id")

    def test_batches_of_100(self):
        fake = twitch_transport()
        TwitchClient("id", "s", fake).streams([f"c{i}" for i in range(250)])
        gets = [c for c in fake.calls if c[0] == "GET"]
        self.assertEqual(len(gets), 3)

    def test_renews_rejected_token(self):
        fake = twitch_transport(live={"a": stream_info()}, token="good")
        tokens = iter(["stale", "good"])
        fake.route("POST", "/oauth2/token", lambda q, h: (200, {"access_token": next(tokens)}))
        self.assertIn("a", TwitchClient("id", "s", fake).streams(["a"]))
        self.assertEqual(sum(1 for c in fake.calls if c[0] == "POST"), 2)

    def test_schedule(self):
        fake = twitch_transport(schedules={"a": {
            "segments": [segment("2026-12-06T18:00:00Z", "2026-12-06T20:00:00Z", "Launch"),
                         segment("2026-12-07T18:00:00Z", game=""),  # no end time, no category
                         segment("2026-12-08T18:00:00Z", "2026-12-08T20:00:00Z", canceled=True),
                         segment("2026-12-10T18:00:00Z", "2026-12-10T20:00:00Z")],
            "vacation": {"start_time": "2026-12-09T00:00:00Z", "end_time": "2026-12-11T00:00:00Z"}}})
        client = TwitchClient("id", "s", fake)
        segs = client.schedule("id-a")
        self.assertEqual([(s.title, s.game, s.start.day, s.end.hour) for s in segs],
                         [("Launch", "Chess", 6, 20), ("Planned", "", 7, 20)])
        self.assertEqual(client.schedule("id-b"), [])  # 404: no schedule

    def test_login_failure(self):
        fake = FakeTransport()
        fake.route("POST", "/oauth2/token", (400, {"message": "invalid client secret"}))
        with self.assertRaisesRegex(HttpError, "invalid client secret"):
            TwitchClient("id", "bad", fake).streams(["a"])


class JellyfinTest(unittest.TestCase):
    def setUp(self):
        self.fake = FakeTransport()
        self.fake.route("GET", "/ScheduledTasks", (200, [
            {"Key": "Other", "Id": "1"}, {"Key": "RefreshGuide", "Id": "abc"}]))
        self.fake.route("POST", "/ScheduledTasks/Running/abc", (204, None))

    def test_refresh(self):
        client = JellyfinClient("http://jf:8096/", 'key"1', self.fake)
        client.refresh_guide()
        client.refresh_guide()
        methods = [(c[0], c[1]) for c in self.fake.calls]
        self.assertEqual(methods, [("GET", "http://jf:8096/ScheduledTasks?isHidden=false"),
                                   ("POST", "http://jf:8096/ScheduledTasks/Running/abc"),
                                   ("POST", "http://jf:8096/ScheduledTasks/Running/abc")])
        self.assertIn('Token="key1"', self.fake.calls[0][2]["Authorization"])

    def test_bad_key(self):
        self.fake.route("GET", "/ScheduledTasks", (401, None))
        with self.assertRaisesRegex(HttpError, "API key"):
            JellyfinClient("http://jf", "k", self.fake).refresh_guide()

    def test_task_missing(self):
        self.fake.route("GET", "/ScheduledTasks", (200, [{"Key": "Other", "Id": "1"}]))
        with self.assertRaisesRegex(HttpError, "RefreshGuide"):
            JellyfinClient("http://jf", "k", self.fake).refresh_guide()


if __name__ == "__main__":
    unittest.main()
