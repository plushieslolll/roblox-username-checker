import io
import unittest
from unittest.mock import patch

import checker as c


class Tests(unittest.TestCase):
    def test_duplicates(self):
        self.assertEqual(c.candidates("Moon,moon\nBun  BUN"), ["Moon", "Bun"])

    @patch("checker.urlopen")
    def test_invalid(self, request):
        for name in ("x", "_moon", "end_", "x__y", "a"*21, "a!b"):
            self.assertEqual(c.validate(name)[0], "Invalid")
        request.assert_not_called()

    @patch("checker.DELAY", 0)
    @patch("checker.urlopen")
    def test_throttle(self, request):
        request.side_effect = [io.BytesIO(b'{"code":0}'), io.BytesIO(b'{"code":1}'),
                               c.HTTPError("url", 429, "wait", {}, None)]
        rows = []
        c.run_batch(["Moon", "Mint", "Rose", "Star"], c.threading.Event(), rows.append)
        self.assertEqual([r[1] for r in rows], ["Available", "Unavailable", "Unknown"])
        self.assertEqual(request.call_count, 3)

    @patch("checker.urlopen")
    def test_cancel(self, request):
        stop = c.threading.Event()
        stop.set()
        c.run_batch(["Moon"], stop, self.fail)
        request.assert_not_called()

    @patch("checker.urlopen")
    def test_bad_reply(self, request):
        request.side_effect = [io.BytesIO(b'{}'), io.BytesIO(b'not json'), TimeoutError()]
        for _ in range(3):
            self.assertEqual(c.validate("Moon")[0], "Unknown")


if __name__ == "__main__":
    unittest.main()
