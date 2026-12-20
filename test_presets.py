import unittest
from unittest.mock import patch
import checker as c


class Presets(unittest.TestCase):
    def test_bounds(self):
        self.assertEqual(c.name_at("4L", 0), "aaaa")
        self.assertEqual(c.name_at("4L", 26**4-1), "zzzz")
        self.assertEqual(c.name_at("3C", 36**3), "a_a")
        self.assertEqual(c.name_at("4C", 36**4), "a_aa")
        self.assertEqual(c.name_at("4C", c.SIZES["4C"]-1), "99_9")
        for mode in c.SIZES:
            with self.assertRaises(IndexError):
                c.name_at(mode, c.SIZES[mode])

    def test_progress(self):
        with patch("checker.STATE") as state:
            state.read_text.return_value = '{"3L":25,"4C":-2,"bogus":5}'
            self.assertEqual(c.read_progress(), {"3L":25})
