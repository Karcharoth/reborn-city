"""The tongues of the cities and the names made in them.

What is expected here comes from the rules for tongues and names, or was worked
out by hand from the words of seed 0 in tests/data/words-seed-0.txt.
"""
import contextlib
import copy
import io
import itertools
import re
import unittest
from collections import Counter

from histgen import names, rawfile
from histgen.__main__ import main
from histgen.check import check
from histgen.choose import Asking, State, weigh
from histgen.generate import generate
from histgen.model import HistoryError, Record
from histgen.names import (ALIKE, World, candidates, carry_name, coin_name,
                           gloss, line, state_of, tongue_of, unlike)
from histgen.tests import helpers
from histgen.words import (change, close, echoes, heavy, split, spell,
                           vowel, well_formed)

SEEDS = 60


def setUpModule():
    global CONTENT, STATES
    CONTENT = helpers.real_content()
    STATES = [state_of(generate(seed, CONTENT), CONTENT)
              for seed in range(SEEDS)]


def facts(state, city):
    """What a city's records say of its tongue and its name."""
    own = "city/%d/" % city
    return {key[len(own):]: record.value
            for key, record in state.by_key.items() if key.startswith(own)}


def neighbours():
    """(state, city, its facts, those of the one before) of every city that
    has one before it."""
    for state in STATES:
        cities = [facts(state, n) for n in range(1, 16)]
        for n in range(2, 16):
            yield state, n, cities[n - 1], cities[n - 2]


def english():
    """Every word of the sentences, for a tongue may have 'let' too."""
    found = set()
    for name in sorted(helpers.os.listdir(helpers.REAL)):
        if name.endswith(".txt") and name not in ("words.txt", "blocked.txt"):
            with open(helpers.os.path.join(helpers.REAL, name)) as f:
                found.update(re.findall("[a-z]+", f.read().lower()))
    return found


def own_laws(city):
    return tuple(city[law] for law in ("tongue/law", "tongue/law2")
                 if law in city)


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
    def test_what_may_change_next(self):
        """Each change offered alters 12 to 70% of the core words, is new, is
        not undone, and leaves enough sounds; and no other does all that."""
        shifts = CONTENT.words.shifts
        offered = 0
        for state in STATES[:25]:
            for n in range(1, 16):
                tongue = tongue_of(state, "city/%d/tongue" % n)
                core = [tongue.word(s) for s in CONTENT.words.core]
                heard = {x for word in core for x in word}
                vowels = {x for x in heard if vowel(x)}
                good = []
                for id_, shift in shifts.items():
                    a, b = shift[:2]
                    hit = sum(change(w, shift) != w for w in core)
                    merges = b in heard and (
                        len(vowels) <= 3 if vowel(b)
                        else len(heard - vowels) <= 8)
                    undoes = any(shifts[x][0] == b and shifts[x][1] == a
                                 for x in tongue.laws)
                    if (12 * len(core) <= 100 * hit <= 70 * len(core)
                            and id_ not in tongue.laws and not merges
                            and not undoes):
                        good.append(id_)
                offered += len(good)
                self.assertEqual(tongue.possible(), good or tongue.possible())
                self.assertTrue(tongue.possible())
        self.assertGreater(offered, 25 * 15 * 3)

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
                self.assertFalse(CONTENT.words.unfit(name), text)
                self.assertFalse(CONTENT.words.real(name), text)
                if state.value("city/%d/named-for" % n) != "kept":
                    self.assertGreaterEqual(len(text), 5)
                    self.assertFalse(heavy(name) or echoes(name), text)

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

    def test_the_meaning_in_english(self):
        state = copy.copy(STATES[0])
        n = [n for n in range(1, 16) if len(gloss(state, n)) == 2
             and names.says_epithet(state, n)][0]
        head, epithet = gloss(state, n)
        self.assertEqual(names.meaning(state, n), epithet + " " + head)


class Blocked(unittest.TestCase):
    def test_the_four_lists(self):
        table = CONTENT.words

        def refused(text):
            word = split(text)
            return table.unfit(word) or table.real(word)

        # A real name; one letter from it; one inside another.
        for text in ("Marduk", "Mardukh", "Mardak", "Belmarduk", "Uruk",
                     # At the start of a longer name, but not further in.
                     "Ashuritu", "Urukkal", "Nabuzer",
                     # A slur anywhere; a word as a whole name.
                     "Benigger", "Hotel", "Banana"):
            self.assertTrue(refused(text), text)
        for text in ("Balashur", "Hotelun", "Zoshabol", "Vefalemul"):
            self.assertFalse(refused(text), text)

    def test_roots_obey_the_last_two(self):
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
        state = STATES[0]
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
        self.assertNotIn("b", hills.letters)
        self.assertNotIn("d", hills.letters)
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


class Shown(unittest.TestCase):
    """What a person sees, for two stories that are set by hand."""

    # One people wearing its name smooth. Layers 6 to 1 are cities 10 to 15.
    SMOOTH = [(10, "newcomers", "foreign", None, "Zushabul"),
              (11, "returned", "same", ("u-to-o",), "Zoshabol"),
              (12, "neighbours", "cousin", ("z-to-s", "k-to-kh"), "Soshabol"),
              (13, "neighbours", "cousin", ("sh-to-s", "a-to-o"), "Sosobol"),
              (14, "neighbours", "cousin", ("s-to-h", "i-to-e"), "Duramaker"),
              (15, "neighbours", "cousin", ("s-to-sh", "a-to-o"),
               "Duramokir")]
    # A tongue under a tongue. Layers 12 to 8 are cities 4 to 8.
    UNDER = [(4, "neighbours", "country", ("a-to-o", "z-to-s"), "Birdum"),
             (5, "neighbours", "cousin", ("m-to-w", "a-to-e"), "Sherdum"),
             (6, "newcomers", "foreign", ("sh-to-s", "p-to-f"), "Hetesirat"),
             (7, "conquerors", "foreign", None, "Zethrisanz"),
             (8, "neighbours", "country", ("u-to-o", "z-to-s"),
              "Seterisenes")]
    MORE = {
        2: {"city/10/tongue/stock": "river", "city/10/livelihood": "barley",
            "city/10/named-for": "livelihood", "city/10/epithet": "new",
            "city/13/fall/kind": "fire", "city/14/fall/kind": "fire",
            "city/14/heart": "market", "city/14/named-for": "heart",
            "city/14/epithet": "silver", "city/15/heart": "market",
            "city/15/named-for": "heart", "city/15/epithet": "silver"},
        0: {"city/4/water": "river", "city/4/named-for": "water",
            "city/4/epithet": "none", "city/5/water": "marsh",
            "city/5/named-for": "water",
            "city/6/tongue/stock": "hills", "city/6/livelihood": "barley",
            "city/6/named-for": "livelihood", "city/6/epithet": "new",
            "city/6/fall/kind": "invasion", "city/7/water": "canal",
            "city/7/tongue/stock": "sands", "city/7/named-for": "water"}}

    @classmethod
    def setUpClass(cls):
        cls.told = {}
        for seed, story in ((2, cls.SMOOTH), (0, cls.UNDER)):
            values = dict(cls.MORE[seed])
            for n, settlers, speech, laws, name in story:
                own = "city/%d/" % n
                values.update({own + "settlers": settlers,
                               own + "tongue/speech": speech,
                               own + "name": name})
                if own + "named-for" not in values:
                    values[own + "named-for"] = "kept"
                if laws:
                    values[own + "tongue/law"] = laws[0]
                if laws and len(laws) > 1:
                    values[own + "tongue/law2"] = laws[1]
            cls.told[seed] = values

    def run_main(self, *args):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = main(list(args))
        self.assertEqual((code, err.getvalue()), (0, ""), args)
        return out.getvalue()

    def file(self, seed):
        folder = helpers.Folder(self)
        path = folder.file("h.json")
        sets = [part for key, value in self.told[seed].items()
                for part in ("--set", "%s=%s" % (key, value))]
        self.run_main("gen", str(seed), "--out", path, *sets)
        self.assertEqual(self.run_main("check", path), "")
        return path

    def test_one_people_wearing_its_name_smooth(self):
        path = self.file(2)
        expected = ['Zushabul ("new grain"), layer 6',
                    "Zoshabol (once Zushabul), layer 5",
                    "Soshabol (once Zoshabol), layer 4",
                    "Sosobol (once Soshabol), layer 3",
                    'Duramaker ("silver scales"), layer 2',
                    'Duramokir ("silver scales"), layer 1']
        text = self.run_main("chronicle", path)
        listed = self.run_main("names", path)
        for heading in expected:
            self.assertIn("\n" + heading + ". Founded ", text)
            self.assertIn("\n" + heading + "\n", listed)
        soshabol = " ".join(text.split("Soshabol (once")[1].split())
        self.assertIn("They spoke a cousin of the old city's tongue. ",
                      soshabol)
        self.assertIn(" z became s. k became kh. It kept the old city's "
                      "name, as they now said it. ", soshabol)
        why = self.run_main("why", path, "city/12/name", "--depth", "1")
        for part in ("Zoshabol", "z became s.", "k became kh.",
                     "city/12/named-for = kept"):
            self.assertIn(part, why)
        self.assertIn("Kin: Zoshabol.\nChanges: z-to-s, k-to-kh.\n", listed)
        # What layer 6 is read by: the words for grain and new, joined.
        block = listed.split('Zushabul ("new grain")')[1].split("\n\n")[0]
        self.assertIn("grain zush,", " ".join(block.split()))

    def test_a_tongue_under_a_tongue(self):
        path = self.file(0)
        expected = ['Birdum ("river"), layer 12',
                    'Sherdum ("great marsh"), layer 11',
                    'Hetesirat ("new barley"), layer 10',
                    'Zethrisanz ("canal"), layer 9',
                    "Seterisenes (once Zethrisanz), layer 8"]
        text = self.run_main("chronicle", path)
        listed = self.run_main("names", path)
        for heading in expected:
            self.assertIn("\n" + heading + ". Founded ", text)
            self.assertIn("\n" + heading + "\n", listed)
        last = " ".join(text.split("Seterisenes (once")[1].split())
        why = " ".join(self.run_main("why", path, "city/8/name", "--depth",
                                     "1").split())
        for shown in (last, why):
            self.assertIn("They had no th, and said t.", shown)
            self.assertIn("They had no a, and said e.", shown)
        self.assertIn("They spoke the tongue of the villages round about, "
                      "which the old city had never made its own.", last)
        self.assertIn("Tongue: river, country. Kin: Sherdum.", listed)

    def test_why_shows_the_facts_and_no_word(self):
        state = STATES[1]
        history = generate(1, CONTENT)
        folder = helpers.Folder(self)
        path = folder.file("h.json")
        self.run_main("gen", "1", "--out", path)
        self.assertEqual(rawfile.load(path).records, history.records)
        for n in range(1, 16):
            text = self.run_main("why", path, "city/%d/name" % n, "--odds")
            shown = {word.strip('".,()').lower() for word in text.split()}
            tongue = tongue_of(state, "city/%d/tongue" % n)
            shown -= english() | {state.value("city/%d/name" % m).lower()
                                  for m in range(1, 16)}
            for sense in CONTENT.words.core:
                self.assertNotIn("".join(tongue.word(sense)), shown)
            self.assertIn("city/%d/named-for = " % n, text)
            if gloss(state, n):
                self.assertIn('It meant "%s".' % names.meaning(state, n),
                              text)
                self.assertIn("city/%d/epithet = " % n, text)
            else:
                self.assertIn("city/%d/name = " % (n - 1), text)

    def test_what_names_prints(self):
        path = self.file(2)
        listed = self.run_main("names", path).split("\n\n")
        blind = self.run_main("names", path, "--blind").split("\n")
        self.assertEqual((len(listed), len(blind)), (15, 16))
        for city, line_ in zip(listed, blind):
            city = " ".join(city.split())
            some = line_.split(", ")
            self.assertTrue(city.startswith(some[0] + " ("), some[0])
            self.assertTrue(all(well_formed(name) for name in some), some)
            self.assertLessEqual(10, len(some))
            self.assertLessEqual(len(some), 13)
            for name in some[1:]:
                self.assertIn(name, city)
            words = city.split("Words: ")[1].split(".")[0].split(", ")
            self.assertEqual([word.split()[0] for word in words],
                             CONTENT.words.core[:24])
        every = [name for line_ in blind for name in line_.split(", ")]
        self.assertEqual(len(set(every)), len(every))

    def test_an_ordinary_name_and_one_set_by_hand_are_told_alike(self):
        """Whatever a name is, the same is said of the facts behind it, and
        no word of the tongue is shown by 'why' or the chronicle."""
        for seed in range(6):
            # A name set by hand means what the first one offered does.
            offered = candidates(state_of(generate(seed, CONTENT, 1),
                                          CONTENT), 1)
            plain = generate(seed, CONTENT, forced={
                "city/1/name": spell(offered[0][0])})
            by_hand = generate(seed, CONTENT, forced={"city/1/name": "Omrel"})
            self.assertEqual(by_hand.set, [])
            self.assertEqual(check(by_hand, [], CONTENT).open, [])
            texts = []
            for history in (plain, by_hand):
                state = state_of(history, CONTENT)
                name = state.value("city/1/name")
                folder = helpers.Folder(self)
                path = folder.file("h.json")
                with open(path, "wb") as f:
                    f.write(rawfile.write(history))
                shown = [self.run_main(*command) for command in (
                    ["why", path, "city/1/name", "--odds"],
                    ["why", path, "city/1"],
                    ["chronicle", path], ["names", path])]
                shown[2] = shown[2].split("\n\n\n")[0]
                shown[3] = shown[3].split("\n\n")[0].split("\nMen:")[0]
                tongue = tongue_of(state, "city/1/tongue")
                heard = " ".join(shown[:3]).replace(name, "").lower()
                heard = heard.replace('"', " ").replace(",", " ")
                for sense in CONTENT.words.core + CONTENT.words.more:
                    self.assertNotIn("".join(tongue.word(sense)),
                                     set(heard.split()) - english())
                texts.append([" ".join(s.replace(name, "NAME").split())
                              for s in shown])
            self.assertEqual(*texts)

    def test_the_chronicle_says_nothing_false_of_an_epithet(self):
        """One that would not go into the name is not said to be in it."""
        left_out = 0
        for state in STATES[:20]:
            history = generate(state.seed, CONTENT)
            shown = self.chronicle_of(history)
            for n in range(1, 16):
                city = facts(state, n)
                if city.get("epithet", "none") == "none":
                    continue
                inside = city["epithet"] in gloss(state, n)[1:]
                left_out += not inside
                self.assertEqual("The name called it %s." % city["epithet"]
                                 in shown[n - 1], inside)
                self.assertEqual("People called it %s, though its name did "
                                 "not say so." % city["epithet"]
                                 in shown[n - 1], not inside)
        self.assertGreater(left_out, 0)

    @staticmethod
    def chronicle_of(history):
        from histgen.chronicle import chronicle
        return [" ".join(text.split()) for text in chronicle(
            history, CONTENT).split("\n\n\n")]

    def test_a_name_set_where_the_old_one_was_kept(self):
        """Then nobody says that this is what became of the old one."""
        n, state = next((n, state) for state, n, city, _ in neighbours()
                        if city["named-for"] == "kept")
        history = generate(state.seed, CONTENT, forced={
            "city/%d/name" % n: "Omrel", "city/%d/named-for" % n: "kept"})
        self.assertEqual(check(history, [], CONTENT).open, [])
        text = self.chronicle_of(history)[n - 1]
        self.assertTrue(text.startswith("Omrel, layer %d." % (16 - n)))
        self.assertNotIn("It kept the old city's name", text)

    def test_other_content_has_no_names_to_list(self):
        folder = helpers.Folder(self)
        path = folder.file("h.json")
        history = helpers.two_cities()
        with open(path, "wb") as f:
            f.write(rawfile.write(history))
        data = helpers.os.path.join(helpers.DATA, "two-cities")
        err = io.StringIO()
        with contextlib.redirect_stderr(err):
            self.assertEqual(main(["names", path, "--data", data]), 2)
        self.assertIn("no tongues", err.getvalue())


if __name__ == "__main__":
    unittest.main()
