"""Names and changes that are set by hand, and the functions that other parts
of the generator call.

What the functions must give was worked out by hand from the words of seed 0 in
tests/data/words-seed-0.txt.
"""
import copy
import unittest
from collections import Counter

from histgen.check import check
from histgen.choose import State
from histgen.generate import generate
from histgen.model import HistoryError, Record
from histgen.names import (ALIKE, World, candidates, carry_name, coin_name,
                           state_of, tongue_of, unlike)
from histgen.tests import helpers
from histgen.tests.helpers import city_facts as facts
from histgen.tests.helpers import own_laws
from histgen.words import close, spell, split


def setUpModule():
    global CONTENT
    CONTENT = helpers.real_content()


class ByHand(unittest.TestCase):
    """Names and changes that are set."""

    def history(self, seed=5, cities=6, **values):
        return generate(seed, CONTENT, cities, {
            k.replace("_", "/"): v for k, v in values.items()})

    def faults(self, history):
        return check(history, [], CONTENT).open

    def test_any_well_formed_name_will_do(self):
        for name in ("Uruk", "Banana", "Abc", "Z" + "a" * 22):
            history = self.history(city_4_name=name)
            state = state_of(history, CONTENT)
            record = state.by_key["city/4/name"]
            self.assertEqual((record.value, record.won, record.how),
                             (name, 1, "roll"))
            self.assertEqual(record.total, len(candidates(state, 4)))
            self.assertEqual(self.faults(history), [])

    def test_others_are_refused(self):
        first = self.history(cities=1).records[-1]
        self.assertTrue(first.key.startswith("city/1/"))
        used = state_of(self.history(), CONTENT).value("city/2/name")
        good = self.history()
        for name in ("uruk", "Ur-uk", "Brrr", "A" * 1 + "a" * 23, "Ur", used):
            with self.assertRaisesRegex(HistoryError, "city/4/name cannot be"):
                self.history(city_4_name=name)
            bad = copy.deepcopy(good)
            for record in bad.records:
                if record.key == "city/4/name":
                    record.value = name
            self.assertIn("city/4/name", [key for key, _ in self.faults(bad)],
                          name)

    def test_the_total_is_checked(self):
        history = self.history(city_4_name="Uruk")
        for record in history.records:
            if record.key == "city/4/name":
                record.total += 1
        self.assertEqual([key for key, _ in self.faults(history)],
                         ["city/4/name"])

    def test_a_set_name_is_worn_when_it_is_kept(self):
        """Uruk, which is blocked, may be kept in a worn form that is too."""
        worn = Counter()
        for seed in range(40):
            history = generate(seed, CONTENT, 5, {"city/4/name": "Uruk"})
            state = state_of(history, CONTENT)
            old = state.by_key.get("city/5/old-name")
            if old is None:
                continue
            if state.value("city/5/named-for") != "kept":
                try:
                    history = generate(seed, CONTENT, 5, {
                        "city/4/name": "Uruk", "city/5/named-for": "kept"})
                except HistoryError:
                    continue
                state = state_of(history, CONTENT)
            self.assertEqual(state.value("city/5/name"), old.value)
            self.assertEqual(self.faults(history), [])
            worn["kept"] += 1
            worn["real"] += CONTENT.words.real(split(old.value))
        self.assertGreater(worn["kept"], 10)
        self.assertGreater(worn["real"], 0)

    def test_a_set_name_of_which_nothing_is_left(self):
        """Then the city takes a new name, and does not claim the old one."""
        name, found = "Nebuchadnezzarabaduk", 0
        for seed in range(40):
            history = generate(seed, CONTENT, 5, {"city/4/name": name})
            city = facts(state_of(history, CONTENT), 5)
            if city["settlers"] != "newcomers" and "old-name" not in city:
                found += 1
                self.assertNotEqual(city["named-for"], "kept")
                self.assertEqual(self.faults(history), [])
        self.assertGreater(found, 0)

    def test_a_change_must_be_one_that_is_offered(self):
        state = state_of(helpers.history(CONTENT, 0), CONTENT)
        n = [n for n in range(2, 16)
             if "city/%d/tongue/law" % n in state.by_key][0]
        key, before = "city/%d/tongue/law" % n, State(CONTENT, 0)
        for record in state.records:
            if record.key == key:
                break
            before.add(record)
        offered = tongue_of(before, "city/%d/tongue" % n).possible(
            own_laws(facts(state, n - 1)) if state.value(
                "city/%d/tongue/speech" % n) == "cousin" else ())
        for law in CONTENT.words.shifts:
            if law in offered:
                history = generate(0, CONTENT, n, {key: law})
                self.assertEqual(self.faults(history), [])
            else:
                with self.assertRaisesRegex(HistoryError, "cannot be"):
                    generate(0, CONTENT, n, {key: law})

    def test_damage(self):
        good = generate(0, CONTENT)
        for trait, value in (("law", "nonsense"), ("law2", "nonsense"),
                             ("old-name", "Nonsense"), ("name", "nonsense"),
                             ("kin", "city/1"), ("country", "city/1/tongue"),
                             ("stock", "desert"), ("speech", "silent")):
            bad = copy.deepcopy(good)
            record = [r for r in bad.records if r.trait == trait
                      and r.city > 2][-1]
            self.assertNotEqual(record.value, value)
            record.value = value
            self.assertIn(record.key, [key for key, _ in self.faults(bad)],
                          trait)


class Functions(unittest.TestCase):
    """What other parts of the generator call, on seed 0."""

    @classmethod
    def setUpClass(cls):
        cls.world = World(CONTENT.words, 0)

    def test_coin_name(self):
        """'well' in the river lands is mul, and at first the endings for a
        god were tried in the order of the file."""
        tongue = self.world.tongue("river", ("final-vowels-fall", "sh-to-s"))
        name, sense = coin_name(tongue, ["well"], "god", [])
        self.assertEqual((spell(name), sense), ("Mulun", "well"))
        other, sense = coin_name(tongue, ["well"], "god", [name], [name])
        self.assertEqual((spell(other), sense), ("Muldinal", "well"))
        self.assertGreater(unlike(name, other), ALIKE)

    def test_coin_name_keeps_clear_of_names(self):
        """More than one letter away from each of them; and None if nothing
        that it can make is. The next ending is ezzu, which lost its u."""
        tongue = self.world.tongue("river", ("final-vowels-fall", "sh-to-s"))
        self.assertEqual(coin_name(tongue, ["well"], "god", [], (),
                                   [split("Melun")])[0], split("Mulez"))
        self.assertEqual(coin_name(tongue, ["well"], "god", [], (),
                                   [split("Belun")])[0], split("Mulun"))
        made = []
        while True:
            found = coin_name(tongue, ["well"], "god", [], (), made)
            if found is None:
                break
            self.assertFalse(any(close(found[0], x) for x in made))
            made.append(found[0])
        self.assertGreater(len(made), 10)
        # Taking only what was given already would have left some.
        self.assertIsNotNone(coin_name(tongue, ["well"], "god", made))

    def test_coin_name_may_take_another_sense(self):
        """The caller sees which."""
        tongue = self.world.tongue("sands")
        apart, senses = [], []
        while True:
            found = coin_name(tongue, ["well"], "god", apart, apart)
            if found is None:
                break
            for other in apart:
                self.assertGreater(unlike(found[0], other), ALIKE)
            apart.append(found[0])
            senses.append(found[1])
        # And at last nothing is left that is unlike all of them.
        self.assertEqual(senses[0], "well")
        self.assertGreater(len(set(senses)), 1)
        self.assertLess(len(apart), 200)

    def carried(self, old, new, laws=None, name="Birdunna"):
        found, swaps = carry_name(split(name), old, new,
                                  new.laws if laws is None else laws)
        return spell(found), swaps

    def test_a_god_is_carried(self):
        """Birdunna, a god of rivers in the river lands."""
        world = self.world
        first = world.tongue("river")
        # The same people later: one change. The last a falls, and of the two
        # n that are left at the end one goes too.
        same = world.tongue("river", ("final-vowels-fall",))
        self.assertEqual(self.carried(first, same), ("Birdun", []))
        # A cousin that has only its own change: i became e.
        cousin = world.tongue("river", ("i-to-e",))
        self.assertEqual(self.carried(first, cousin), ("Berdunna", []))
        # From one cousin to the other: what they share is not done twice, and
        # what the first lost does not come back.
        self.assertEqual(self.carried(same, cousin, name="Birdun"),
                         ("Berdun", []))
        # The country's tongue, two changes later, takes back a name that it
        # knew before.
        country = world.tongue("river", ("i-to-e", "z-to-s"))
        self.assertEqual(self.carried(cousin, country, name="Berduzza"),
                         ("Berdussa", []))
        # Foreigners who lack b and d say p and t.
        hills = world.tongue("hills", ("k-to-kh",))
        self.assertNotIn("b", hills.sounds)
        self.assertNotIn("d", hills.sounds)
        name, swaps = self.carried(first, hills)
        self.assertEqual(dict(swaps), {"b": "p", "d": "t"})
        self.assertEqual(name[0] + name[3], "Pt")
        self.assertLessEqual(unlike(split("Birdunna"), split(name)), ALIKE)

    def test_any_key_with_a_stock_will_do(self):
        """Later there may be tongues that are no city's."""
        state = State(CONTENT, 0)
        key = "city/1/people/2/tongue"
        state.add(Record(key + "/stock", 1, "fact", "stock", "derived", key,
                         "marsh"))
        tongue = tongue_of(state, key)
        self.assertEqual((tongue.name, tongue.laws), ("marsh", ()))
        self.assertIs(tongue, tongue_of(state, key))


if __name__ == "__main__":
    unittest.main()
