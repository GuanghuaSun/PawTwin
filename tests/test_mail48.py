"""Check the paired correspondence used by both RC8 locales."""
from itertools import product
import unittest

from src.mail47 import reply, reply_en


class BilingualMailTests(unittest.TestCase):
    def test_full_cycle_matches_between_languages(self):
        for render, max_width in ((reply_en, 34), (reply, 16)):
            seen = set()
            for species, owner in product(("cat", "dog"), (False, True)):
                for topic in ("sun", "seat", "dream", "note", "month"):
                    size = 12 if topic == "month" else 3
                    for turn in range(size):
                        with self.subTest(language=render.__name__, species=species,
                                          owner=owner, topic=topic, turn=turn):
                            lines = render(species, owner, topic, turn)
                            self.assertEqual(len(lines), 3)
                            for line in lines:
                                self.assertEqual(line.strip(), line)
                                self.assertTrue(1 <= len(line) <= max_width, line)
                            self.assertEqual(lines, render(species, owner, topic, turn + size))
                            self.assertNotIn(tuple(lines), seen)
                            seen.add(tuple(lines))
                            if render is reply_en:
                                self.assertNotRegex(" ".join(lines), r"[\u4e00-\u9fff]")
                                self.assertNotRegex(" ".join(lines).lower(),
                                                    r"donat|adopt|rescu|fundrais|payment|treatment")
            self.assertEqual(len(seen), 96)

    def test_voices_and_languages_do_not_mix(self):
        for render in (reply_en, reply):
            first = render("dog", False, "seat", 0)
            self.assertNotEqual(first, render("dog", True, "seat", 0))
            first.clear()
            self.assertEqual(len(render("dog", False, "seat", 0)), 3)
        self.assertIn("膝", reply("dog", False, "seat", 0)[1])
        self.assertIn("knee", reply_en("dog", False, "seat", 0)[1])

    def test_both_languages_reject_invalid_context(self):
        for render in (reply, reply_en):
            for context in (("fox", False, "note", 1), ("cat", 0, "month", 0),
                            ("dog", True, "paid", 1), ("cat", True, "seat", -1),
                            ("dog", True, "dream", True), ("cat", True, "sun", 1.2),
                            ("cat", True, [], 0)):
                with self.subTest(language=render.__name__, context=context):
                    with self.assertRaises(ValueError):
                        render(*context)
