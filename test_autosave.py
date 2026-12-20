import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
import checker as c


class Autosave(unittest.TestCase):
    def test_across_sessions(self):
        with tempfile.TemporaryDirectory() as folder, patch.object(c, "AUTOSAVE", Path(folder)/"hits.txt"):
            c.autosave("Moon", c.saved_names())
            c.autosave("moon", c.saved_names())
            c.autosave("Star", c.saved_names())
            self.assertEqual(c.AUTOSAVE.read_text().splitlines(), ["Moon", "Star"])

    def test_failed_save(self):
        with tempfile.TemporaryDirectory() as folder, patch.object(c, "AUTOSAVE", Path(folder)):
            seen = set()
            with self.assertRaises(OSError):
                c.autosave("Moon", seen)
            self.assertFalse(seen)

    def test_local_rejections_do_not_wait(self):
        stop = c.threading.Event()
        with patch.object(stop, "wait") as wait:
            rows = []
            c.run_batch(["!", "_Bad", "xy"], stop, rows.append)
            wait.assert_not_called()
            self.assertEqual(len(rows), 3)
