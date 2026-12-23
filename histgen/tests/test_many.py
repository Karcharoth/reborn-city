"""Shares of the real content that 200 histories are too few to judge."""
import unittest
from collections import Counter

from histgen.tests import helpers
from histgen.tests.survey import CHAIN, descent_counts, ranges, side_by_side

SEEDS = 1000
PROCESSES = 4


def _count(some):
    return descent_counts(helpers.real_content(), SEEDS, range(*some),
                          line_ups=False)


class Shares(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.count = Counter()
        for part in side_by_side(_count, ranges(SEEDS, PROCESSES)):
            cls.count.update(part)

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

    def share(self, some, of):
        """A percentage, and there must be something to take it of."""
        self.assertGreater(self.count[of], SEEDS)
        return 100 * self.count[some] / self.count[of]

    def test_what_settlers_keep(self):
        """Each kind keeps one thing that can be named, or nothing."""
        for name, who, low, high in (
                ("burial", "returned", 45, 100),
                ("burial", "newcomers", 0, 12),
                ("craft", "returned", 43, 100),
                ("craft", "conquerors", 40, 100),
                ("craft", "neighbours", 0, 22),
                ("craft", "newcomers", 0, 22),
                ("money", "neighbours", 33, 100)):
            key = "%s %s" % (name, who)
            if who != "conquerors":     # they are few
                self.assertGreater(self.count["both " + key], SEEDS)
            share = 100 * self.count["kept " + key] / self.count["both " + key]
            self.assertTrue(low <= share <= high, (key, share))
        self.assertGreaterEqual(
            self.share("kept money neighbours", "both money neighbours")
            - self.share("kept money newcomers", "both money newcomers"), 10)

    def test_neighbours_are_not_robbed_alike(self):
        self.assertLess(self.share("same prize", "late pairs"), 20)
        self.assertLess(self.share("same place and prize", "late pairs"), 7)
        self.assertLessEqual(self.share("same lesson", "late pairs"), 3)
        self.assertGreaterEqual(
            self.share("sealed stores, grain", "sealed stores"), 45)

    def test_a_plain_reader(self):
        """One who knows no weights finds the city below by the lines that say
        what is the same underfoot, where the old heart does not decide it."""
        self.assertGreaterEqual(self.share("plain lines", "plain open") / 6,
                                70)

    def test_oddities_seldom_come_twice_in_a_history(self):
        self.assertLessEqual(self.count["repeats"], SEEDS)


if __name__ == "__main__":
    unittest.main()
