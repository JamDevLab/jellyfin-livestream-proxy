# SPDX-License-Identifier: AGPL-3.0-or-later
import tempfile
import unittest
from pathlib import Path

from jellyfin_twitch_proxy.channels import ChannelStore, normalize


class NormalizeTest(unittest.TestCase):
    def test_accepted_forms(self):
        for text in ("SomeOne", " someone ", "@someone", "twitch.tv/someone",
                     "https://www.twitch.tv/SomeOne", "https://m.twitch.tv/someone/"):
            with self.subTest(text=text):
                self.assertEqual(normalize(text), "someone")

    def test_rejected(self):
        for text in ("", "a b", "x" * 26, "../etc", "name;rm", 'a"b', "https://evil.tv/x",
                     "twitch.tv/a/videos", "-flag"):
            with self.subTest(text=text):
                self.assertIsNone(normalize(text))


class StoreTest(unittest.TestCase):
    def setUp(self):
        self.path = Path(tempfile.mkdtemp()) / "sub" / "channels.txt"

    def test_add_remove_persist(self):
        store = ChannelStore(self.path)
        self.assertEqual(store.add("B_one"), "b_one")
        store.add("a_two")
        store.add("b_one")  # no duplicate
        self.assertEqual(store.list(), ["b_one", "a_two"])
        self.assertEqual(ChannelStore(self.path).list(), ["b_one", "a_two"])
        self.assertTrue(store.remove("b_one"))
        self.assertFalse(store.remove("b_one"))
        self.assertEqual(ChannelStore(self.path).list(), ["a_two"])

    def test_invalid_add(self):
        with self.assertRaises(ValueError):
            ChannelStore(self.path).add("not valid!")

    def test_move(self):
        store = ChannelStore(self.path)
        for name in ("a", "b", "c"):
            store.add(name)
        self.assertTrue(store.move("c", -1))
        self.assertEqual(store.list(), ["a", "c", "b"])
        self.assertFalse(store.move("a", -1))
        self.assertTrue(store.move("a", 1))
        self.assertEqual(store.list(), ["c", "a", "b"])

    def test_reads_old_file_with_junk(self):
        self.path.parent.mkdir(parents=True)
        self.path.write_text("SomeOne\n\n  other  # comment\nbad name\nsomeone\n")
        self.assertEqual(ChannelStore(self.path).list(), ["someone", "other"])


if __name__ == "__main__":
    unittest.main()
