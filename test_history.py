import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
import checker as c


class History(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.enter = patch.object(c, "HISTORY", Path(folder.name)/"checked.txt")
        self.enter.start()
        self.addCleanup(self.enter.stop)

    @patch("checker.DELAY", 0)
    def test_resume(self):
        rows = []
        with patch.object(c, "validate", side_effect=[
            ("Available", "ok"), ("Unavailable", "taken"), ("Unknown", "limit")
        ]):
            c.run_batch(["Moon", "Cloud", "Star"], c.threading.Event(), rows.append, set())
        history = c.read_history()
        self.assertEqual(history, {"moon", "cloud"})
        with patch.object(c, "validate", return_value=("Available", "ok")) as request:
            c.run_batch(["MOON", "Cloud", "star"], c.threading.Event(), rows.append, history)
            request.assert_called_once_with("star")
        self.assertEqual([x[1] for x in rows[-3:]], ["Skipped", "Skipped", "Available"])

    def test_skip_has_no_delay(self):
        stop = c.threading.Event()
        rows = []
        with patch.object(stop, "wait") as wait, patch.object(c, "urlopen") as request:
            c.run_batch(["Moon"], stop, rows.append, {"moon"})
            wait.assert_not_called()
            request.assert_not_called()
        self.assertEqual(rows[0][1], "Skipped")
