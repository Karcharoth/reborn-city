"""The ruler whom a city went on quoting."""
import re
import unittest
from unittest import mock

from histgen import names, rulers
from histgen.check import check
from histgen.chronicle import chronicle, seen
from histgen.choose import Asking, State
from histgen.generate import generate
from histgen.model import HistoryError, Record
from histgen.names import ALIKE, RULER, split, state_of, unlike
from histgen.tests import helpers

SEEDS = range(30)
DEED = "king/deed"
# What can be remembered of a ruler because of each fall.
AFTER = {"flood": {"banks", "gathered"}, "fire": {"wide-streets"},
         "famine": {"oath", "gathered"}, "plague": {"pits"},
         "invasion": {"paid-off", "boast", "gathered"}}


def setUpModule():
    global CONTENT
    CONTENT = helpers.real_content()


def cities():
    """(state, city, its facts, those of the city before) for many cities;
    the last is None for a first city."""
    for seed in SEEDS:
        state = state_of(helpers.history(CONTENT, seed), CONTENT)
        before = None
        for n in range(1, 16):
            city = helpers.city_facts(state, n)
            yield state, n, city, before
            before = city


class Rulers(unittest.TestCase):
    def test_who_has_one(self):
        for _, n, city, _ in cities():
            self.assertEqual(RULER in city, city["size"] != "village")
            self.assertEqual(DEED in city, city["size"] != "village")

    def test_no_name_twice_and_none_like_another(self):
        for seed in SEEDS:
            state = state_of(helpers.history(CONTENT, seed), CONTENT)
            before = []
            for n in range(1, 16):
                city = helpers.city_facts(state, n)
                before.append(split(city["name"]))
                if RULER in city:
                    name = split(city[RULER])
                    self.assertFalse(CONTENT.words.unfit(name), city[RULER])
                    self.assertFalse(CONTENT.words.real(name), city[RULER])
                    for other in before:
                        self.assertGreater(unlike(name, other), ALIKE,
                                           (seed, name, other))
                    before.append(name)

    def test_a_name_speaks_of_who_ruled(self):
        """Mostly: where no such name can be made it speaks of something
        else."""
        named = fits = 0
        for state, n, city, _ in cities():
            if RULER not in city:
                continue
            tongue = names.tongue_of(state, "city/%d/tongue" % n)
            named += 1
            fits += any(
                split(city[RULER]) in [tongue.join([sense], ending)
                                       for ending in tongue.stock["man"]]
                + [tongue.join(tongue.both(sense, epithet))
                   for epithet in CONTENT.words.epithet]
                for sense in rulers.NAMED[city["ruler"]])
        self.assertGreater(named, 300)
        self.assertGreaterEqual(10 * fits, 9 * named)

    def test_another_name_if_none_is_unlike_the_rest(self):
        state = state_of(helpers.history(CONTENT, 1), CONTENT)
        own = "city/9/king"
        asking = Asking(own + "/name", own, "city/9", "king", "name", 9)
        asked = []

        def coin_name(tongue, senses, kind, used, apart_from=()):
            asked.append((kind, bool(apart_from)))
            return None if apart_from else (split("Tarkul"), senses[0])

        with mock.patch.object(names, "coin_name", coin_name):
            self.assertEqual(rulers.OPTIONS["king", "name"](state, asking),
                             [("Tarkul", 1)])
        self.assertEqual(asked, [("man", True), ("man", False)])

    def test_what_looks_back_fits_the_last_fall(self):
        back = set().union(*AFTER.values())
        met = set()
        for _, n, city, before in cities():
            if city.get(DEED) in back:
                self.assertIn(city[DEED], AFTER[before["fall/kind"]])
                met.add(city[DEED])
        self.assertEqual(met, back)

    def test_every_fall_may_be_remembered(self):
        """Whoever settled, wherever they drew their water."""
        by_fall = {}
        for owner, clause in CONTENT.clauses.values():
            if owner.name != "deed" or clause.option not in set().union(
                    *AFTER.values()):
                continue
            for condition in clause.conditions:
                if condition.path.text == "prev>fall/kind":
                    by_fall.setdefault(condition.literal, []).append(clause)
        self.assertEqual(set(by_fall), set(AFTER) - {None})
        for fall in ("flood", "fire", "famine", "plague"):
            self.assertGreaterEqual(len(by_fall[fall]), 2, fall)

    def test_four_in_a_row_have_other_reasons(self):
        for seed in SEEDS:
            deeds = [r.why[0].split(" ")[0] for r in helpers.history(
                CONTENT, seed).records if r.key.endswith("/" + DEED)]
            for n, id_ in enumerate(deeds):
                self.assertNotIn(id_, deeds[max(0, n - rulers.RESTED):n])

    def test_which_reasons_are_tired(self):
        """Those of the last four rulers, though a village lies between."""
        state = State(CONTENT, 0)
        for n, id_ in ((1, "a"), (2, "b"), (4, "c"), (5, "d"), (6, "e")):
            own = "city/%d/king" % n
            state.add(Record(own + "/deed", n, "fact", "deed", "derived",
                             own, "road", 1, 1, [id_ + " city/1", "z city/1"]))
        own = "city/7/king"
        self.assertEqual(rulers.TIRED["king", "deed"](state, Asking(
            own + "/deed", own, "city/7", "king", "deed", 7)),
            ["e", "d", "c", "b"])


class SetByHand(unittest.TestCase):
    def test_names(self):
        """As for a city: any that can be said and is not in use."""
        own = state_of(generate(5, CONTENT, 6), CONTENT)
        size = "city/6/size"
        self.assertNotEqual(own.value(size), "village")
        for name in ("Uruk", "Banana"):
            history = generate(5, CONTENT, 6, {"city/6/king/name": name})
            self.assertEqual(check(history, [], CONTENT).open, [])
        for name in ("uruk", "Brrr", own.value("city/6/name"),
                     own.value("city/2/name")):
            with self.assertRaisesRegex(HistoryError, "cannot be"):
                generate(5, CONTENT, 6, {"city/6/king/name": name})

    def test_no_later_name_is_the_same(self):
        history = generate(5, CONTENT, 6, {"city/5/king/name": "Banana"})
        self.assertEqual(check(history, [], CONTENT).open, [])
        with self.assertRaisesRegex(HistoryError, "cannot be"):
            generate(5, CONTENT, 6, {"city/5/king/name": "Banana",
                                     "city/6/name": "Banana"})


class Told(unittest.TestCase):
    def test_the_chronicle_and_what_is_seen(self):
        found = set()
        for seed in SEEDS:
            history = helpers.history(CONTENT, seed)
            state = state_of(history, CONTENT)
            told = chronicle(history, CONTENT).split("\n\n\n")
            shown = seen(history, CONTENT).split("\n\n\n")
            for n in range(1, 16):
                city = helpers.city_facts(state, n)
                text, sight = (" ".join(texts[n - 1].split())
                               for texts in (told, shown))
                if RULER not in city:
                    self.assertNotIn("went on quoting", text)
                    self.assertNotIn("One name is cut", sight)
                    self.assertNotIn("swear by one name", sight)
                    continue
                who = {"temple": "ruler", "palace": "ruler",
                       "elders": "man", "merchants": "man"}[city["ruler"]]
                deed = CONTENT.trait("king", "deed").option_for(city[DEED])
                self.assertIn("The %s they went on quoting was %s. %s" % (
                    who, city[RULER], deed.text), text)
                can_write = city["writing"] in ("clay", "stone", "ink")
                line = ("One name is cut over doors and stamped on bricks: "
                        "%s. %s" if can_write else "In the market people "
                        "swear by one name, %s. %s")
                # A reason may have a line of its own.
                reason = state.by_key["city/%d/%s" % (n, DEED)].why[0]
                clause = CONTENT.clauses[reason.split(" ")[0]][1]
                self.assertIn(line % (city[RULER], clause.seen or deed.seen),
                              sight)
                found.add((who, can_write))
        self.assertEqual(len(found), 4)

    def test_years(self):
        """A line for each layer, whose columns are the facts."""
        folder = helpers.Folder(self)
        path = folder.file("h.json")
        self.assertEqual(helpers.run_main("gen", "3", "--out", path)[0], 0)
        code, out, err = helpers.run_main("years", path)
        self.assertEqual((code, err), (0, ""))
        lines = out.splitlines()
        self.assertEqual(lines[0].split(), [
            "layer", "name", "founded", "fell", "age", "metal", "signs",
            "money", "ruler"])
        self.assertEqual(len(lines), 16)
        state = state_of(helpers.history(CONTENT, 3), CONTENT)
        for layer, line in enumerate(lines[1:], 1):
            city = helpers.city_facts(state, 16 - layer)
            self.assertEqual(re.split("  +", line), [
                str(layer), city["name"],
                "%d BC" % -int(city["founded"]), "%d BC" % -int(city["fell"]),
                city["age"], city["metal"], city.get("signs", "-"),
                city["money"], city.get(RULER, "-")])

    def test_years_needs_ages(self):
        folder = helpers.Folder(self)
        path = folder.file("h.json")
        data = helpers.os.path.join(helpers.DATA, "two-cities")
        with open(path, "wb") as f:
            f.write(helpers.rawfile.write(helpers.two_cities()))
        code, _, err = helpers.run_main("years", path, "--data", data)
        self.assertEqual(code, 2)
        self.assertIn("no ages", err)


if __name__ == "__main__":
    unittest.main()
