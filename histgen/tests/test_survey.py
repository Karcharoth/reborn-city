"""The survey in parts: together they must give what one run gives."""
import contextlib
import io
import os
import tempfile
import unittest

from histgen import names
from histgen.rulers import KING
from histgen.tests import helpers, survey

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

    def test_each_figure_stands_beside_its_name(self):
        """An oddity that is missing from one column moves nothing."""
        lines = self.whole.split("\n")
        quiet = helpers.real_content("loud")
        counted = [survey.Survey(content, range(SEEDS)) for content in (
            helpers.real_content(), quiet)]
        self.assertNotEqual(set(counted[0].oddities),
                            set(counted[1].oddities))
        lines = lines[lines.index("%-24s %-22s %d" % (
            "anomalies, by oddity", 15 * SEEDS, 15 * SEEDS)) + 1:]
        for line, name in zip(lines, sorted(quiet.oddities)):
            self.assertEqual(line.split(), [name] + [
                "%.1f%%" % (100 * c.oddities[name] / (15 * SEEDS))
                for c in counted])
        self.assertTrue(lines[len(quiet.oddities)].startswith("never"))

    def test_histories_without_names_are_the_same_otherwise(self):
        content = helpers.real_content()
        for seed in range(SEEDS):
            full = survey.by_city(helpers.history(content, seed))
            less = survey._without_names(content, seed)
            self.assertEqual(less, {city: [
                r for r in records if not (
                    names.is_about_names(r) or KING in r.key.split("/"))]
                for city, records in full.items()})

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
