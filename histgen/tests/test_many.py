"""Shares of the real content that 200 histories are too few to judge."""
import unittest

from histgen.tests import helpers
from histgen.tests.survey import CHAIN, descent_counts

SEEDS = 1000


class Shares(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.count = descent_counts(helpers.real_content(), SEEDS,
                                   range(SEEDS), line_ups=False)

    def test_the_chain_of_roots_that_favour_each_other(self):
        """Four or five of them meet in at most 7.5% of cities."""
        self.assertEqual(len(CHAIN), 5)
        long = self.count["chain 4"] + self.count["chain 5"]
        self.assertGreater(long, 0)
        self.assertLessEqual(1000 * long, 75 * 15 * SEEDS)

    def test_no_reason_is_told_too_often(self):
        """Not over 2.5 times in a history on average, nor over 6 times in
        more than 1% of histories."""
        told = 0
        for name, number in self.count.items():
            if name.startswith("told "):
                told += 1
                self.assertLessEqual(10 * number, 25 * SEEDS, name)
            elif name.startswith("often "):
                self.assertLessEqual(100 * number, SEEDS, name)
        self.assertGreater(told, 300)

    def test_what_is_seen_first(self):
        """One heart, or one heart with the same streets and dead."""
        count = self.count
        self.assertLessEqual(100 * count["one heart"], 15 * SEEDS)
        self.assertGreaterEqual(10 * count["sights"], 135 * SEEDS)
        self.assertLessEqual(100 * count["same sight"], 3 * 14 * SEEDS)

    def test_oddities_seldom_come_twice_in_a_history(self):
        self.assertLessEqual(self.count["repeats"], SEEDS)


if __name__ == "__main__":
    unittest.main()
