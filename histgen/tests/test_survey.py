"""The survey in parts: together they must give what one run gives."""
import contextlib
import io
import os
import tempfile
import unittest

from histgen.tests import survey

SEEDS = 12


def printed(*arguments):
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        survey.main([str(a) for a in arguments])
    return out.getvalue()


class Parts(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        folder = tempfile.TemporaryDirectory()
        cls.addClassCleanup(folder.cleanup)
        cls.whole = printed(SEEDS)
        cls.files = []
        for cut in ("0:5", "5:6", "6:12"):
            path = os.path.join(folder.name, cut.replace(":", "-"))
            printed(SEEDS, "--range", cut, "--out", path)
            cls.files.append(path)

    def test_merged_parts_give_the_figures_of_one_run(self):
        self.assertIn("line-up", self.whole)
        self.assertIn("strangers share", self.whole)
        self.assertEqual(printed("--merge", *self.files), self.whole)
        self.assertEqual(printed("--merge", *self.files[::-1]), self.whole)

    def test_processes_give_the_figures_of_one_run(self):
        self.assertEqual(printed(SEEDS, "--jobs", 2), self.whole)

    def test_parts_that_are_no_whole(self):
        for files in (self.files[:2], self.files[1:],
                      self.files + self.files[1:2]):
            with self.assertRaises(SystemExit) as caught:
                printed("--merge", *files)
            self.assertIn("seed", str(caught.exception))

    def test_ranges(self):
        self.assertEqual(survey.ranges(10, 3), [(0, 3), (3, 6), (6, 10)])
        self.assertEqual(survey.ranges(2, 3), [(0, 1), (1, 2)])


if __name__ == "__main__":
    unittest.main()
