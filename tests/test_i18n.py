# SPDX-License-Identifier: AGPL-3.0-or-later
import unittest

from jellyfin_livestream_proxy import i18n


class I18nTest(unittest.TestCase):
    def test_pick(self):
        self.assertEqual(i18n.pick(None, None), "en")
        self.assertEqual(i18n.pick(None, "de-AT"), "de")
        self.assertEqual(i18n.pick(None, "fr-FR, en;q=0.3, de;q=0.8"), "de")
        self.assertEqual(i18n.pick(None, "de;q=0, en"), "en")
        self.assertEqual(i18n.pick(None, "de;q=bad"), "en")
        self.assertEqual(i18n.pick("en", "de"), "en")
        self.assertEqual(i18n.pick("xx", "de"), "de")

    def test_same_keys_in_both_languages(self):
        self.assertEqual(set(i18n.TEXTS["en"]), set(i18n.TEXTS["de"]))

    def test_number(self):
        self.assertEqual(i18n.number("en", 12345), "12,345")
        self.assertEqual(i18n.number("de", 12345), "12.345")
