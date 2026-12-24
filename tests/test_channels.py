# SPDX-License-Identifier: AGPL-3.0-or-later
import tempfile
import unittest
from pathlib import Path

from jellyfin_livestream_proxy.channels import ChannelStore, normalize


class NormalizeTest(unittest.TestCase):
    def test_accepted_forms(self):
        for text in ("NASA", " nasa ", "@nasa", "twitch.tv/nasa",
                     "https://www.twitch.tv/NASA", "https://m.twitch.tv/nasa/"):
            with self.subTest(text=text):
                self.assertEqual(normalize(text), "nasa")

    def test_rejected(self):
        for text in ("", "a b", "x" * 26, "../etc", "name;rm", 'a"b', "https://evil.tv/x",
                     "twitch.tv/a/videos", "-flag"):
            with self.subTest(text=text):
                self.assertIsNone(normalize(text))


class StoreTest(unittest.TestCase):
    def setUp(self):
        self.path = Path(tempfile.mkdtemp()) / "sub" / "channels.txt"

    def test_merge_keeps_existing_and_skips_invalid(self):
        store = ChannelStore(self.path)
        store.add("nasa")
        added, invalid = store.merge("ESA\n# comment\n\nhttps://twitch.tv/NASA\nno way!\nesa  # twice\n")
        self.assertEqual(added, ["esa"])
        self.assertEqual(invalid, 1)
        self.assertEqual(ChannelStore(self.path).list(), ["nasa", "esa"])
        self.assertEqual(store.merge(""), ([], 0))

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
        self.path.write_text("NASA\n\n  other  # comment\nbad name\nnasa\n")
        self.assertEqual(ChannelStore(self.path).list(), ["nasa", "other"])

    def test_reads_file_with_byte_order_mark(self):
        self.path.parent.mkdir(parents=True)
        self.path.write_text("nasa\nother\n", encoding="utf-8-sig")
        self.assertEqual(ChannelStore(self.path).list(), ["nasa", "other"])


if __name__ == "__main__":
    unittest.main()
