"""Tests for histgen/rng.py.

Counting tests use fixed seeds, so they cannot fail by bad luck. Each allows
five standard errors, checked in whole numbers: (count - expected)^2 is at most
25 times the variance. The independence tests use a chi-squared test instead.
"""
import itertools
import os
import shutil
import subprocess
import tempfile
import unittest
from collections import Counter

from histgen.rng import Rng, _mix, stream

TWO32 = 1 << 32
MAX64 = (1 << 64) - 1
NAMES = ["city/3/god/2/name", "a", "", "Šuruppak/\U00012000"]
SEEDS = [0, 1, 0x0123456789ABCDEF, MAX64]


class CountingCase(unittest.TestCase):
    def assert_share(self, count, trials, num, den):
        """count is within five standard errors of trials * num / den."""
        off = count * den - trials * num
        self.assertLessEqual(off * off, 25 * trials * num * (den - num),
                             "%d of %d, expected %d/%d"
                             % (count, trials, num, den))


class PublishedValues(unittest.TestCase):
    """Round 1 of the reference program pcg32-demo.c, as published in the
    expected output of the PCG C library (check-pcg32.out)."""

    OUTPUTS = [0xA15C02B7, 0x7B47F409, 0xBA1D3330,
               0x83D2F293, 0xBFA4784B, 0xCBED606E]
    COINS = ("HHTTTHTHHHTHTTTHHHHHTTTHHHTHTHTHTTHTTTHHHHHHTTTTHHTTTTTHTTTTTTTHT")
    ROLLS = "3 4 1 1 2 2 3 2 4 3 2 4 3 3 5 2 3 1 3 1 5 1 4 1 5 6 4 6 6 2 6 3 3"
    CARDS = ("Qd Ks 6d 3s 3d 4c 3h Td Kc 5c Jh Kd Jd As 4s 4h Ad Th Ac Jc 7s Qs "
             "2s 7h Kh 2d 6c Ah 4d Qh 9h 6s 5s 2c 9c Ts 8d 9s 3c 8c Js 5d 2h 6h "
             "7d 8s 9d 5h 8h Qc 7c Tc")

    def test_reference_program(self):
        rng = Rng(42, 54)
        self.assertEqual([rng.draw() for _ in range(6)], self.OUTPUTS)
        # The reference program then uses its bounded call for coins and
        # dice, and a shuffle from the top index down for cards.
        coins = "".join("TH"[rng.below(2)] for _ in self.COINS)
        self.assertEqual(coins, self.COINS)
        rolls = [rng.between(1, 6) for _ in self.ROLLS.split()]
        self.assertEqual(rolls, [int(x) for x in self.ROLLS.split()])
        deck = [number + suit for number in "A23456789TJQK" for suit in "hcds"]
        self.assertEqual(rng.shuffle(deck), self.CARDS.split())


    def test_splitmix64_finaliser(self):
        # SplitMix64 started from 0 adds this constant before each output;
        # these are its well-known first three outputs.
        gamma = 0x9E3779B97F4A7C15
        self.assertEqual([_mix(gamma * i & MAX64) for i in (1, 2, 3)],
                         [0xE220A8397B1DCDAF, 0x6E789E6AA1B965F4,
                          0x06C45D188009454F])


class AgainstC(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        compiler = shutil.which("cc") or shutil.which("gcc") \
            or shutil.which("clang")
        if compiler is None:
            raise unittest.SkipTest("no C compiler: rng.py was not compared "
                                    "with the C version")
        scratch = tempfile.TemporaryDirectory()
        cls.addClassCleanup(scratch.cleanup)
        cls.program = os.path.join(scratch.name, "rng_check")
        source = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                              "rng_check.c")
        subprocess.run([compiler, "-std=c99", "-O2", "-Wall", "-Wextra",
                        "-Werror", "-o", cls.program, source], check=True)

    def run_c(self, *args):
        return subprocess.run([self.program] + [str(a) for a in args],
                              check=True, capture_output=True,
                              text=True).stdout.splitlines()

    def test_raw_outputs(self):
        for initstate, initseq in [(42, 54), (0, 0), (MAX64, MAX64)]:
            with self.subTest(initstate=initstate, initseq=initseq):
                rng = Rng(initstate, initseq)
                self.assertEqual([str(rng.draw()) for _ in range(1000)],
                                 self.run_c("raw", initstate, initseq, 1000))

    def test_streams(self):
        for seed, name in itertools.product(SEEDS, NAMES):
            with self.subTest(seed=seed, name=name):
                rng = stream(seed, name)
                self.assertEqual([str(rng.draw()) for _ in range(1000)],
                                 self.run_c("stream", seed,
                                            name.encode("utf-8").hex(), 1000))

    def test_calls(self):
        for seed, name in itertools.product(SEEDS, NAMES):
            with self.subTest(seed=seed, name=name):
                rng = stream(seed, name)
                lines = []
                for _ in range(200):
                    lines += self.all_calls(rng)
                self.assertEqual(lines,
                                 self.run_c("calls", seed,
                                            name.encode("utf-8").hex(), 200))

    @staticmethod
    def all_calls(rng):
        """The same calls in the same order as all_calls() in rng_check.c."""
        low, high = -(1 << 63), (1 << 63) - 1
        weights = list(enumerate([0, 3, 0, 1, 4000000000, 0]))
        return [str(x) for x in (
            rng.below(1),
            rng.below(6),
            rng.below((1 << 31) + 1),
            rng.below(TWO32),
            rng.between(-7, 5),
            rng.between(low, low + 9),
            rng.between(high - 9, high),
            int(rng.chance(1, 3)),
            int(rng.chance(0, 3)),
            int(rng.chance(TWO32 - 1, TWO32)),
            rng.pick(["barley", "bitumen", "lintel"]),
            rng.weighted(weights),
            rng.weighted(weights[:4]),
            " ".join(str(i) for i in rng.shuffle(list(range(10)))),
            rng.draw(),
        )]


class Streams(unittest.TestCase):
    def test_streams_do_not_affect_each_other(self):
        alone = stream(7, "a")
        expected = [alone.draw() for _ in range(50)]
        a, b = stream(7, "a"), stream(7, "b")
        mixed = []
        for i in range(50):
            for _ in range(i % 4):
                b.draw()
            mixed.append(a.draw())
            stream(7, "a").draw()
        self.assertEqual(mixed, expected)

    def test_seed_and_name_both_matter(self):
        starts = set()
        for seed, name in itertools.product(SEEDS, NAMES):
            rng = stream(seed, name)
            starts.add(tuple(rng.draw() for _ in range(4)))
        self.assertEqual(len(starts), len(SEEDS) * len(NAMES))

    def test_bad_arguments(self):
        for seed in (-1, MAX64 + 1):
            with self.subTest(seed=seed), self.assertRaises(ValueError):
                stream(seed, "a")
        for seed in (1.0, "1", None, True):
            with self.subTest(seed=seed), self.assertRaises(TypeError):
                stream(seed, "a")
        for name in (b"a", 1, None):
            with self.subTest(name=name), self.assertRaises(TypeError):
                stream(1, name)


    def test_bad_generator_seeds(self):
        for error, values in ((ValueError, (-1, MAX64 + 1)),
                              (TypeError, (1.0, "1", None, True))):
            for value in values:
                for args in ((value, 0), (0, value)):
                    with self.subTest(args=args):
                        with self.assertRaises(error):
                            Rng(*args)


class Independence(unittest.TestCase):
    """A quick check that similar names and neighbouring seeds are unrelated.

    It is large enough to fail clearly if the finaliser is left out."""

    SEEDS = 5000
    # The chi-squared value exceeded with probability 0.001, for (n - 1)^2
    # degrees of freedom.
    CRITICAL = {4: 27.88, 6: 52.62, 8: 85.35, 12: 174.82, 16: 296.29}

    def first_draws(self, name, first_seed=0):
        return {n: [stream(seed, name).below(n) for seed in
                    range(first_seed, first_seed + self.SEEDS)]
                for n in self.CRITICAL}

    def assert_independent(self, first, second):
        for n, critical in self.CRITICAL.items():
            joint = Counter(zip(first[n], second[n]))
            rows, columns = Counter(first[n]), Counter(second[n])
            chi2 = 0
            for a, b in itertools.product(range(n), repeat=2):
                expected = rows[a] * columns[b] / self.SEEDS
                chi2 += (joint[a, b] - expected) ** 2 / expected
            with self.subTest(n=n):
                self.assertLess(chi2, critical)

    def test_similar_names(self):
        base = self.first_draws("city/3/god/4")
        for other in ("city/3/god/5", "city/4/god/4", "city/3/god/4/name"):
            with self.subTest(other=other):
                self.assert_independent(base, self.first_draws(other))

    def test_neighbouring_seeds(self):
        self.assert_independent(self.first_draws("city/3/god/4"),
                                self.first_draws("city/3/god/4", 1))


class Numbers(CountingCase):
    def test_below(self):
        rng = stream(1, "below")
        trials = 60000
        for n in (1, 2, 6, 7, 100):
            with self.subTest(n=n):
                counts = Counter(rng.below(n) for _ in range(trials))
                self.assertEqual(sorted(counts), list(range(n)))
                for count in counts.values():
                    self.assert_share(count, trials, 1, n)

    def test_below_is_not_a_bare_modulo(self):
        # With n = 3 * 2^30 a bare modulo would put half of all results in
        # the lowest third; an unbiased one puts a third there.
        rng = stream(1, "biased")
        n, trials = 3 << 30, 30000
        low = sum(rng.below(n) < 1 << 30 for _ in range(trials))
        self.assert_share(low, trials, 1, 3)

    def test_below_full_range(self):
        rng, raw = stream(1, "full"), stream(1, "full")
        self.assertEqual([rng.below(TWO32) for _ in range(100)],
                         [raw.draw() for _ in range(100)])

    def test_certain_results_still_use_a_draw(self):
        for call in (lambda rng: rng.below(1), lambda rng: rng.between(4, 4),
                     lambda rng: rng.chance(0, 8), lambda rng: rng.chance(8, 8),
                     lambda rng: rng.pick(["x"]),
                     lambda rng: rng.weighted([("x", 1)])):
            rng, raw = stream(1, "one"), stream(1, "one")
            call(rng)
            raw.draw()
            self.assertEqual(rng.draw(), raw.draw())

    def test_between(self):
        rng = stream(1, "between")
        trials = 60000
        for a, b in ((-3, 2), (-9, -5), (4, 4), (0, 9)):
            with self.subTest(a=a, b=b):
                counts = Counter(rng.between(a, b) for _ in range(trials))
                self.assertEqual(sorted(counts), list(range(a, b + 1)))
                for count in counts.values():
                    self.assert_share(count, trials, 1, b - a + 1)

    def test_chance(self):
        rng = stream(1, "chance")
        trials = 60000
        for num, den in ((1, 3), (0, 5), (5, 5), (99, 100), (1, 1000)):
            with self.subTest(num=num, den=den):
                count = sum(rng.chance(num, den) for _ in range(trials))
                self.assert_share(count, trials, num, den)

    def test_bad_arguments_use_no_draws(self):
        rng, untouched = stream(1, "bad"), stream(1, "bad")
        bad_values = [(rng.below, (n,)) for n in (0, -1, TWO32 + 1)]
        bad_values += [(rng.between, args) for args in (
            (2, 1), (0, TWO32), (-(1 << 63) - 1, -(1 << 63)),
            ((1 << 63) - 1, 1 << 63))]
        bad_values += [(rng.chance, args) for args in (
            (1, 0), (-1, 2), (3, 2), (1, -2), (1, TWO32 + 1))]
        wrong_types = [(rng.below, (n,)) for n in (2.0, "2", None, True)]
        wrong_types += [(rng.between, args) for args in ((0.0, 1), (0, 1.0))]
        wrong_types += [(rng.chance, args) for args in ((0.5, 1), (1, 2.0))]
        wrong_types += [(rng.weighted, ([("a", weight)],))
                        for weight in (1.0, "1", None, True)]
        for error, calls in ((ValueError, bad_values),
                             (TypeError, wrong_types)):
            for call, args in calls:
                with self.subTest(call=call.__name__, args=args):
                    with self.assertRaises(error):
                        call(*args)
        self.assertEqual(rng.draw(), untouched.draw())


class Sequences(CountingCase):
    def test_pick(self):
        rng = stream(1, "pick")
        trials = 60000
        for seq in (["x", "y", "z"], ("x", "y", "z")):
            counts = Counter(rng.pick(seq) for _ in range(trials))
            self.assertEqual(sorted(counts), ["x", "y", "z"])
            for count in counts.values():
                self.assert_share(count, trials, 1, 3)

    def test_weighted(self):
        rng = stream(1, "weighted")
        trials = 60000
        pairs = [("never", 0), ("one", 1), ("nor", 0), ("three", 3),
                 ("six", 6), ("last", 0)]
        counts = Counter(rng.weighted(pairs) for _ in range(trials))
        self.assertEqual(sorted(counts), ["one", "six", "three"])
        self.assert_share(counts["one"], trials, 1, 10)
        self.assert_share(counts["three"], trials, 3, 10)
        self.assert_share(counts["six"], trials, 6, 10)

    def test_shuffle(self):
        rng = stream(1, "shuffle")
        trials = 60000
        items = ["x", "y", "z"]
        counts = Counter(tuple(rng.shuffle(items)) for _ in range(trials))
        self.assertEqual(items, ["x", "y", "z"])
        self.assertEqual(sorted(counts), sorted(itertools.permutations(items)))
        for count in counts.values():
            self.assert_share(count, trials, 1, 6)

    def test_shuffle_returns_a_new_list(self):
        rng, untouched = stream(1, "new"), stream(1, "new")
        for items in ([], ["x"]):
            result = rng.shuffle(items)
            self.assertEqual(result, items)
            self.assertIsNot(result, items)
        self.assertEqual(rng.shuffle(("x",)), ["x"])
        self.assertEqual(rng.draw(), untouched.draw())

    def test_unordered_is_refused(self):
        rng = stream(1, "unordered")
        for call in (rng.pick, rng.weighted, rng.shuffle):
            for bad in ({("a", 1)}, frozenset([("a", 1)]), {("a", 1): 1},
                        iter([("a", 1)]), "ab", None):
                with self.subTest(call=call.__name__, bad=bad):
                    with self.assertRaises(TypeError):
                        call(bad)

    def test_unordered_pair_is_refused(self):
        rng, untouched = stream(1, "pair"), stream(1, "pair")
        for bad in ({5, 3}, frozenset([5, 3]), {3: 1, 4: 2}, iter([5, 3])):
            # Also after a good pair, so that every pair must be checked.
            for pairs in ([bad], [("a", 1), bad]):
                with self.subTest(pairs=pairs):
                    with self.assertRaises(TypeError):
                        rng.weighted(pairs)
        self.assertEqual(rng.draw(), untouched.draw())

    def test_bad_values(self):
        rng = stream(1, "bad")
        with self.assertRaises(ValueError):
            rng.pick([])
        for pairs in ([], [("a", 0), ("b", 0)], [("a", 2), ("b", -1)],
                      [("a", TWO32), ("b", 1)]):
            with self.subTest(pairs=pairs), self.assertRaises(ValueError):
                rng.weighted(pairs)


if __name__ == "__main__":
    unittest.main()
