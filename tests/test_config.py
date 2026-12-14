# SPDX-License-Identifier: AGPL-3.0-or-later
import tempfile
import unittest
from pathlib import Path

from jellyfin_livestream_proxy.config import ConfigError, load


class ConfigTest(unittest.TestCase):
    def test_defaults(self):
        cfg = load({})
        self.assertEqual(cfg.port, 5000)
        self.assertEqual(cfg.quality, "best")
        self.assertFalse(cfg.twitch_enabled)
        self.assertFalse(cfg.jellyfin_enabled)
        self.assertTrue(cfg.status_in_name)
        self.assertEqual(cfg.picture, "preview")
        self.assertTrue(cfg.schedule)
        self.assertFalse(load({"JLP_SCHEDULE": "0"}).schedule)
        self.assertEqual(load({"JLP_PICTURE": "Logo"}).picture, "logo")
        self.assertEqual(cfg.channels_file, Path("data/channels.txt"))

    def test_new_and_old_twitch_names(self):
        self.assertTrue(load({"TWITCH_CLIENT_ID": "a", "TWITCH_CLIENT_SECRET": "b"}).twitch_enabled)
        old = load({"CLIENT_ID": "a", "CLIENT_SECRET": "b"})
        self.assertEqual((old.twitch_client_id, old.twitch_client_secret), ("a", "b"))
        both = load({"TWITCH_CLIENT_ID": "new", "CLIENT_ID": "old"})
        self.assertEqual(both.twitch_client_id, "new")

    def test_secret_from_file(self):
        with tempfile.NamedTemporaryFile("w", delete=False) as f:
            f.write("s3cret\n")
        cfg = load({"TWITCH_CLIENT_SECRET_FILE": f.name})
        self.assertEqual(cfg.twitch_client_secret, "s3cret")
        with self.assertRaises(ConfigError):
            load({"JELLYFIN_API_KEY_FILE": "/does/not/exist"})

    def test_urls_trimmed_and_checked(self):
        cfg = load({"JELLYFIN_URL": "http://jf:8096/", "JLP_BASE_URL": "https://tv.example/"})
        self.assertEqual(cfg.jellyfin_url, "http://jf:8096")
        self.assertEqual(cfg.base_url, "https://tv.example")
        with self.assertRaises(ConfigError):
            load({"JELLYFIN_URL": "jf:8096"})

    def test_bad_values(self):
        for env in ({"JLP_PORT": "x"}, {"JLP_PORT": "70000"}, {"JLP_POLL_INTERVAL": "5"},
                    {"JLP_STATUS_IN_NAME": "maybe"}, {"JLP_WEB_PASSWORD": "short"},
                    {"JLP_QUALITY": "best; rm -rf"}, {"JLP_STREAMLINK_ARGS": "'unclosed"},
                    {"JLP_ACCESS_TOKEN": "short"}, {"JLP_ACCESS_TOKEN": "x" * 15 + "?"},
                    {"JLP_PICTURE": "banner"}):
            with self.subTest(env=env), self.assertRaises(ConfigError):
                load(env)

    def test_streamlink_args_split(self):
        cfg = load({"JLP_STREAMLINK_ARGS": "--twitch-low-latency --hls-live-edge 2"})
        self.assertEqual(cfg.streamlink_args, ("--twitch-low-latency", "--hls-live-edge", "2"))


if __name__ == "__main__":
    unittest.main()
