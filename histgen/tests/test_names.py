"""The tongues of the cities and the names made in them.

What is expected here comes from the rules for tongues and names. Names that
are set by hand are in test_by_hand.py, and what a person is shown of all this
in test_shown.py.
"""
import copy
import itertools
import unittest
from collections import Counter
from unittest import mock

from histgen import names
from histgen.choose import Asking, State, weigh
from histgen.generate import generate
from histgen.model import HistoryError, Record
from histgen.names import (World, candidates, coin_name, gloss, line,
                           state_of, tongue_of)
from histgen.tests import helpers
from histgen.tests.helpers import city_facts as facts
from histgen.tests.helpers import own_laws
from histgen.words import (ENDINGS, change, close, echoes, heavy, spell,
                           split, vowel, well_formed)

SEEDS = 60


def setUpModule():
    global CONTENT, STATES
    CONTENT = helpers.real_content()
    STATES = [state_of(helpers.history(CONTENT, seed), CONTENT)
              for seed in range(SEEDS)]


def neighbours():
    """(state, city, its facts, those of the one before) of every city that
    has one before it."""
    for state in STATES:
        yield from helpers.neighbours(state)


class Tongues(unittest.TestCase):
    def test_the_first_city_has_no_kin(self):
        for state in STATES:
            first = facts(state, 1)
            for name in ("speech", "country", "kin", "law", "law2"):
                self.assertNotIn("tongue/" + name, first)
            self.assertIn("tongue/stock", first)
            self.assertNotIn("old-name", first)

    def test_who_settled_decides_what_they_spoke(self):
        seen = set()
        for _, _, city, _ in neighbours():
            settlers, speech = city["settlers"], city["tongue/speech"]
            seen.add((settlers, speech))
        self.assertEqual({s for s in seen if s[0] == "newcomers"},
                         {("newcomers", "foreign")})
        self.assertEqual({s for s in seen if s[0] == "returned"},
                         {("returned", "same")})
        self.assertGreaterEqual(len(seen), 6)

    def test_where_a_stock_comes_from(self):
        """It is inherited; or it is neither the old city's nor that of the
        villages round about."""
        count = Counter()
        for state, n, city, old in neighbours():
            speech, stock = city["tongue/speech"], city["tongue/stock"]
            country = old.get("tongue/country")
            country = country and state.value(country + "/stock")
            count[speech] += 1
            if speech in ("same", "cousin"):
                self.assertEqual(stock, old["tongue/stock"])
            elif speech == "country":
                self.assertEqual(stock, country)
            else:
                self.assertNotIn(stock, (old["tongue/stock"], country))
        self.assertEqual(sorted(count), ["country", "cousin", "foreign",
                                         "same"])

    def test_what_the_villages_speak(self):
        """Under foreigners: what the old city's did, or else its tongue."""
        handed_on = 0
        for _, n, city, old in neighbours():
            if city["tongue/speech"] != "foreign":
                self.assertNotIn("tongue/country", city)
                continue
            before = old.get("tongue/country")
            handed_on += before is not None
            self.assertEqual(city["tongue/country"],
                             before or "city/%d/tongue" % (n - 1))
        self.assertGreater(handed_on, 0)

    def test_the_nearest_kin(self):
        came_back = 0
        for state, n, city, old in neighbours():
            speech, kin = city["tongue/speech"], city.get("tongue/kin")
            if speech in ("same", "cousin"):
                self.assertEqual(kin, "city/%d/tongue" % (n - 1))
            elif speech == "country":
                self.assertEqual(kin, old["tongue/country"])
            else:
                earlier = [m for m in range(1, n) if facts(state, m)[
                    "tongue/stock"] == city["tongue/stock"]]
                self.assertEqual(kin, "city/%d/tongue" % earlier[-1]
                                 if earlier else None)
                came_back += bool(earlier)
        self.assertGreater(came_back, 0)

    def test_how_many_changes(self):
        """None without kin, one if they had stayed together, two if not."""
        for _, _, city, _ in neighbours():
            expected = (0 if "tongue/kin" not in city else
                        1 if city["tongue/speech"] == "same" else 2)
            self.assertEqual(len(own_laws(city)), expected)

    def test_a_cousin_has_not_been_through_the_last_changes(self):
        cousins = 0
        for state, n, city, old in neighbours():
            if "tongue/kin" not in city:
                continue
            of_kin = line(state, city["tongue/kin"])
            own = own_laws(city)
            if city["tongue/speech"] == "cousin":
                cousins += 1
                last = own_laws(old)
                of_kin = of_kin[:len(of_kin) - len(last)]
                self.assertFalse(set(own) & set(last))
            self.assertEqual(line(state, "city/%d/tongue" % n), of_kin + own)
        self.assertGreater(cousins, 50)

    def test_every_stock_is_left_a_reason(self):
        """Whatever the city lives by, and whatever two stocks are barred."""
        trait = CONTENT.trait("tongue", "stock")
        stocks = [o.id for o in trait.options]
        self.assertEqual(stocks, list(CONTENT.words.stocks))
        options = {name: [o.id for o in CONTENT.trait("city", name).options]
                   for name in ("livelihood", "arms", "water")}
        always = {c.id for c in trait.clauses}
        for speech, old, country in itertools.product(
                ("same", "cousin", "country", "foreign"), stocks, stocks):
            for values in itertools.product(*options.values()):
                draw = self.draw_of_a_stock(speech, old, country, dict(
                    zip(options, values)))
                live = [r.option.id for r in draw.rows if r.weight]
                always &= {f.clause.id for r in draw.rows for f in r.fired}
                if speech == "foreign":
                    self.assertTrue(live)
                    self.assertNotIn(old, live)
                    self.assertNotIn(country, live)
                else:
                    self.assertEqual(live, [country if speech == "country"
                                            else old])
        self.assertEqual(always, set())

    def draw_of_a_stock(self, speech, old, country, roots):
        state = State(CONTENT, 0)
        state.add(Record("world", 0, "thing", "world", "fixed"))
        for n, stock in ((1, country), (2, old), (3, None)):
            own = "city/%d" % n
            state.add(Record(own, n, "thing", "city", "fixed", "world"))
            state.add(Record(own + "/tongue", n, "thing", "tongue", "fixed",
                             own))
            if stock:
                state.add(Record(own + "/tongue/stock", n, "fact", "stock",
                                 "derived", own + "/tongue", stock))
        state.add(Record("city/2/tongue/country", 2, "fact", "country",
                         "fixed", "city/2/tongue", "city/1/tongue"))
        for name, value in roots.items():
            state.add(Record("city/3/" + name, 3, "fact", name, "roll",
                             "city/3", value))
            state.settled.add(("city/3", name))
        state.add(Record("city/3/tongue/speech", 3, "fact", "speech",
                         "derived", "city/3/tongue", speech))
        state.settled.add(("city/3", "tongue"))
        state.settled.add(("city/3/tongue", "speech"))
        trait = CONTENT.trait("tongue", "stock")
        return weigh(state, Asking(
            "city/3/tongue/stock", "city/3/tongue", "city/3", "tongue",
            "stock", 3), trait, trait.options)


class Possible(unittest.TestCase):
    def by_the_rule(self, tongue):
        """What may change next, and whether any of it is regular: it alters
        12 to 70% of the core words, is new, undoes nothing, and leaves enough
        sounds. Failing that, what is new and alters a core word; and failing
        that, whatever alters one."""
        shifts = CONTENT.words.shifts
        core = [tongue.word(s) for s in CONTENT.words.core]
        heard = {x for word in core for x in word}
        vowels = {x for x in heard if vowel(x)}
        regular, new, alters = [], [], []
        for id_, shift in shifts.items():
            a, b = shift[:2]
            hit = sum(change(w, shift) != w for w in core)
            if not hit:
                continue
            alters.append(id_)
            if id_ in tongue.laws:
                continue
            new.append(id_)
            merges = b in heard and (
                len(vowels) <= 3 if vowel(b) else len(heard - vowels) <= 8)
            undoes = any(shifts[x][0] == b and shifts[x][1] == a
                         for x in tongue.laws)
            if (12 * len(core) <= 100 * hit <= 70 * len(core)
                    and not merges and not undoes):
                regular.append(id_)
        return regular or new or alters, bool(regular)

    def test_what_may_change_next(self):
        offered = 0
        for state in STATES[:25]:
            for n in range(1, 16):
                tongue = tongue_of(state, "city/%d/tongue" % n)
                expected, regular = self.by_the_rule(tongue)
                offered += len(expected) if regular else 0
                self.assertEqual(tongue.possible(), expected)
                self.assertTrue(expected)
        self.assertGreater(offered, 25 * 15 * 3)

    def test_what_may_change_when_nothing_regular_is_left(self):
        """Tongues put through one change after another until that is so, and
        then through a few more."""
        irregular = 0
        for seed in range(5):
            world = World(CONTENT.words, seed)
            for stock in CONTENT.words.stocks:
                tongue, left = world.tongue(stock), 4
                while left:
                    expected, regular = self.by_the_rule(tongue)
                    self.assertEqual(tongue.possible(), expected,
                                     (seed, stock, tongue.laws))
                    irregular += not regular
                    left -= not regular
                    tongue = world.tongue(stock, tongue.laws + (
                        expected[len(tongue.laws) % len(expected)],))
        self.assertEqual(irregular, 5 * len(CONTENT.words.stocks) * 4)

    def test_the_last_resorts(self):
        """If nothing new is left, a change comes again."""
        world = World(CONTENT.words, 0)
        first = world.tongue("river")
        all_but_one = [x for x in first.possible() if x != "a-to-o"]
        self.assertEqual(first.possible(all_but_one), ["a-to-o"])
        every = list(CONTENT.words.shifts)
        again = first.possible(every)
        self.assertTrue(again)
        for id_ in again:
            shift = CONTENT.words.shifts[id_]
            self.assertTrue(any(change(w, shift) != w
                                for w in first.words.values()), id_)


class CityNames(unittest.TestCase):
    def test_a_kept_name_is_the_old_name(self):
        kept = 0
        for _, _, city, _ in neighbours():
            if city["named-for"] == "kept":
                kept += 1
                self.assertEqual(city["name"], city["old-name"])
                self.assertNotIn("epithet", city)
            else:
                self.assertIn("epithet", city)
        self.assertGreater(kept, SEEDS)

    def test_newcomers_never_heard_the_old_name(self):
        without = 0
        for _, _, city, _ in neighbours():
            if city["settlers"] == "newcomers":
                self.assertNotIn("old-name", city)
            else:
                without += "old-name" not in city
        self.assertGreater(without, 0)

    def test_kept_needs_an_old_name(self):
        """It cannot be drawn without one, nor set by hand."""
        tried = 0
        for state, n, city, _ in neighbours():
            if "old-name" in city:
                continue
            self.assertNotEqual(city["named-for"], "kept")
            if tried < 5:
                tried += 1
                with self.assertRaisesRegex(HistoryError, "cannot be 'kept'"):
                    generate(state.seed, CONTENT, n, {
                        "city/%d/named-for" % n: "kept"})
        self.assertEqual(tried, 5)

    def test_every_name_is_one_that_code_offers(self):
        for state in STATES:
            for n in range(1, 16):
                name = state.value("city/%d/name" % n)
                offered = [spell(x) for x, _ in candidates(state, n)]
                self.assertIn(name, offered)
                record = state.by_key["city/%d/name" % n]
                self.assertEqual((record.won, record.total),
                                 (1, len(offered)))

    def test_no_name_comes_twice_and_no_new_one_is_like_an_old_one(self):
        for state in STATES:
            before = []
            for n in range(1, 16):
                name = split(state.value("city/%d/name" % n))
                self.assertNotIn(name, before)
                if state.value("city/%d/named-for" % n) != "kept":
                    for old in before:
                        self.assertFalse(close(name, old), (name, old))
                before.append(name)

    def test_how_names_look(self):
        for state in STATES:
            for n in range(1, 16):
                text = state.value("city/%d/name" % n)
                self.assertTrue(well_formed(text), text)
                self.assertLessEqual(len(text), 14)
                name = split(text)
                self.assertGreaterEqual(len(name), 3)
                self.assertFalse(CONTENT.words.unfit(name), text)
                self.assertFalse(CONTENT.words.real(name), text)
                if state.value("city/%d/named-for" % n) != "kept":
                    self.assertGreaterEqual(len(name), 5)
                    self.assertFalse(heavy(name) or echoes(name), text)
                    self.assertLess(name.count("kh"), 2, text)

    def test_a_meaning_follows_from_the_facts(self):
        both = 0
        for state in STATES:
            for n in range(1, 16):
                city, senses = facts(state, n), gloss(state, n)
                named_for = city["named-for"]
                if named_for == "kept":
                    self.assertEqual(senses, ())
                    continue
                if (len(senses) == 1 or senses[1] == city["epithet"]) and (
                        senses[0] in CONTENT.words.heads[named_for,
                                                         city[named_for]]):
                    both += len(senses) == 2
                    continue
                # A spare form: rare, and told as what it is.
                self.assertTrue(names.of_making(state, n))
        self.assertGreater(both, SEEDS)

    def test_a_name_has_its_epithet_if_any_good_one_does(self):
        """Such a name may have ten sounds, and any other new one nine. Then
        no more than a fifth of epithets are left out."""
        words, count = CONTENT.words, Counter()
        for state in STATES:
            before = []
            for n in range(1, 16):
                city, used = facts(state, n), list(before)
                before.append(split(city["name"]))
                if names.RULER in city:
                    before.append(split(city[names.RULER]))
                epithet = city.get("epithet", "none")
                if epithet == "none":
                    continue
                tongue = tongue_of(state, "city/%d/tongue" % n)
                named_for = city["named-for"]
                fit = []
                for head in words.heads[named_for, city[named_for]]:
                    name = tongue.join(tongue.both(head, epithet))
                    if names.good(words, name, used, 5, 10) and not any(
                            close(name, old) for old in used):
                        fit.append(name)
                inside = epithet in gloss(state, n)[1:]
                count["all"] += 1
                count["long"] += len(split(city["name"])) == 10
                count["left out"] += not inside
                self.assertEqual(inside, bool(fit), (state.seed, n))
                if fit:
                    self.assertEqual([x for x, _ in candidates(state, n)],
                                     list(dict.fromkeys(fit)))
        self.assertGreater(count["long"], 0)
        self.assertGreater(count["left out"], 0)
        self.assertLessEqual(5 * count["left out"], count["all"])

    def test_the_last_resort_keeps_its_distance_too(self):
        """Names one letter from all that could be given are put among the
        older ones, until only the last resort is left, and then until every
        name that it can make is one letter from an older one."""
        state = STATES[1]
        n = [n for n in range(5, 16)
             if state.value("city/%d/named-for" % n) != "kept"][0]
        used, last, near = [], 0, 0

        def beside(name):
            x = "i" if name[1] != "i" else "u"
            return name[:1] + (x,) + name[2:]

        with mock.patch.object(names, "_names_before", lambda *_: used):
            for _ in range(500):
                with mock.patch.object(names, "coin_name",
                                       wraps=coin_name) as coined:
                    found = candidates(state, n)
                calls = coined.call_count
                last += calls == 1
                self.assertTrue(found)
                for name, _ in found:
                    self.assertNotIn(name, used)
                    if calls < 2:
                        self.assertFalse(any(close(name, u) for u in used))
                if calls == 2:
                    # A city must have a name.
                    near += 1
                    break
                used += [beside(name) for name, _ in found]
        self.assertGreater(last, 0)
        self.assertEqual(near, 1)

    def test_a_sound_is_swapped_only_if_the_tongue_lacks_it(self):
        """In its core words and in its endings, after all changes."""
        swapped = 0
        for state, n, city, old in neighbours():
            found = names.explained(state, n)
            if not found or not found.swaps:
                continue
            swapped += 1
            tongue = tongue_of(state, "city/%d/tongue" % n)
            heard = {x for s in CONTENT.words.core for x in tongue.word(s)}
            for kind in ENDINGS:
                for ending in tongue.stock[kind]:
                    heard.update(tongue.tail(ending))
            for was, to in found.swaps:
                self.assertNotIn(was, heard)
                if to:
                    self.assertIn(to, heard)
                    self.assertIn(to, found.name)
        self.assertGreater(swapped, 5)

    def test_a_swap_that_cannot_be_seen(self):
        """The new vowel gives way to the one beside it, or the new consonant
        falls together with it. Then the old sound is simply gone, even if
        the name has the new one elsewhere."""
        world = World(CONTENT.words, 0)
        tongue = copy.copy(world.tongue("grass"))
        tongue.stock = dict(tongue.stock, join=["gd"], link="e")
        tongue.sounds = list("aeioudglr")
        for name, new, swaps in (
                ("loyog", "log", [("y", "")]),
                ("loyogid", "logid", [("y", "")]),
                ("gedzeg", "gedeg", [("z", "")]),
                ("gyd", "gid", [("y", "i")]),
                # One is lost and one is not.
                ("loyogyd", "logid", [("y", "i")]),
                ("logud", "logud", [])):
            self.assertEqual(tongue.swapped(split(name)),
                             (split(new), swaps), name)
            self.assertIs(type(tongue.swapped(split(name))[0][1]), str)

    def test_the_meaning_in_english(self):
        state = copy.copy(STATES[0])
        n = [n for n in range(1, 16) if len(gloss(state, n)) == 2
             and names.says_epithet(state, n)][0]
        head, epithet = gloss(state, n)
        self.assertEqual(names.meaning(state, n), epithet + " " + head)


class Blocked(unittest.TestCase):
    def test_the_five_lists(self):
        table = CONTENT.words

        def refused(text):
            word = split(text)
            return table.unfit(word) or table.real(word)

        # A real name; one letter from it; one inside another.
        for text in ("Marduk", "Mardukh", "Mardak", "Belmarduk", "Uruk",
                     # At the start of a longer name, but not further in.
                     "Ashuritu", "Urukkal", "Nabuzer", "Sikhesini",
                     "Emetona", "Neatepat",
                     # At the end, but not further in.
                     "Naddibol", "Limugulz", "Fitoktork", "Tershirt",
                     "Weshort", "Boldirod", "Ofonofon",
                     # A slur anywhere; a word as a whole name.
                     "Benigger", "Hotel", "Banana",
                     # The same with another vowel, or as others say it.
                     "Lakarranugga", "Uneggerri", "Enegerid", "Ospik"):
            self.assertTrue(refused(text), text)
        # Living peoples, and one letter from them.
        for text in ("Dusun", "Tolai", "Basiga", "Udusun"):
            self.assertTrue(refused(text), text)
        for text in ("Balashur", "Hotelun", "Zoshabul", "Vefalemul",
                     "Naddibal", "Bolirun", "Gulzebi", "Shortunal",
                     "Rodoberel", "Fonetef", "Olemeta"):
            self.assertFalse(refused(text), text)

    def test_roots_obey_what_holds_for_any_word(self):
        for seed in range(10):
            world = World(CONTENT.words, seed)
            for stock in CONTENT.words.stocks:
                tongue = world.tongue(stock)
                for sense in CONTENT.words.core + CONTENT.words.more:
                    self.assertFalse(CONTENT.words.unfit(tongue.word(sense)))

    def test_roots_of_a_stock_are_unlike_each_other(self):
        world = World(CONTENT.words, 3)
        for stock in CONTENT.words.stocks:
            tongue = world.tongue(stock)
            roots = [tongue.word(s)
                     for s in CONTENT.words.core + CONTENT.words.more]
            for a, b in itertools.combinations(roots, 2):
                self.assertFalse(close(a, b), (stock, a, b))
            self.assertFalse(any(echoes(r) for r in roots))


if __name__ == "__main__":
    unittest.main()
