import checker as c
import unittest


class Studio(unittest.TestCase):
    def test_word(self):
        for word in ("fox", "plush"):
            names = c.suggestions(word)
            self.assertEqual(names[:2], [word+"ify", word+"ification"])
            self.assertEqual(len(set(names)), 10)

    def test_limits(self):
        with self.assertRaises(ValueError):
            c.suggestions("two words")
        self.assertEqual(c.matches("foxification"), list(c.PATTERNS))

    def test_patterns(self):
        self.assertNotIn("Discord", c.matches("fox..me"))
        self.assertNotIn("GitHub", c.matches("fox_me"))
        self.assertNotIn("Instagram", c.matches("fox-me"))
        self.assertIn("GitHub", c.matches("fox-me"))
