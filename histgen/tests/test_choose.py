"""choose() and what it rests on: weights, reasons, streams, forced values."""
import unittest
from collections import Counter

from histgen import content as content_module
from histgen.choose import Draw, Row, State, Streams, choose
from histgen.generate import SOURCES, Sources, generate
from histgen.model import HistoryError
from histgen.names import is_about_names
from histgen.rawfile import write_record
from histgen.things import FIND
from histgen.tests import helpers
from histgen.tests.test_content import BASE

# One city whose roots are forced, and one derived trait to look at.
HEAD = BASE + """\
trait:arms:city:sym
root:yes
minor:yes
seen:look:Spears.
seen:play:Padding.
option:weak:5
option:strong:5
trait:walls:city:sym
minor:yes
seen:look:Bricks.
seen:play:Padding.
option:brick:3
option:stone:2
option:reed:4
"""


def clause(id_, option, weight, *conditions):
    return ("clause:%s:%s:%s\n" % (id_, option, weight)
            + "".join("if:%s\n" % c for c in conditions)
            + "text:The sentence called %s has quite enough words here.\n"
            % id_)


class Making(unittest.TestCase):
    def make(self, clauses, values=None, cities=1, outside=None, sources=None,
             head=HEAD):
        folder = helpers.Folder(self)
        folder.write("a.txt", head + "".join(clauses))
        forced = {"city/1/water": "canal", "city/1/arms": "weak"}
        forced.update(values or {})
        history = generate(1, folder.load(outside), cities, forced, sources)
        return {r.key: r for r in history.records}

    def outcome(self, record):
        return record.value, record.won, record.total, record.how, record.why


class Weights(Making):
    def test_base_plus_clauses(self):
        walls = self.make([
            clause("a", "brick", 4, "water:=:canal"),
            clause("b", "brick", -2, "arms:=:weak"),
            clause("c", "stone", 6, "water:=:canal"),
            clause("d", "stone", 6, "water:=:wells"),
        ], {"city/1/walls": "brick"})["city/1/walls"]
        # brick 3+4-2, stone 2+6, and reed is out: nothing speaks for it.
        self.assertEqual(self.outcome(walls),
                         ("brick", 5, 13, "derived", ["a city/1/water"]))

    def test_floor_is_zero(self):
        walls = self.make([
            clause("a", "brick", 4, "water:=:canal"),
            clause("b", "brick", -9, "arms:=:weak"),
            clause("c", "stone", 6, "water:=:canal"),
        ])["city/1/walls"]
        self.assertEqual(self.outcome(walls),
                         ("stone", 8, 8, "derived", ["c city/1/water"]))

    def test_four_heaviest_reasons_with_ties_in_file_order(self):
        walls = self.make([
            clause("a", "brick", 4, "water:=:canal"),
            clause("b", "brick", 5, "arms:=:weak"),
            clause("c", "brick", 4, "arms:=:weak", "water:=:canal"),
            clause("d", "brick", 7, "water:!=:wells"),
            clause("e", "brick", 4, "arms:!=:strong"),
        ])["city/1/walls"]
        self.assertEqual(walls.why, [
            "d city/1/water", "b city/1/arms", "a city/1/water",
            "c city/1/arms city/1/water"])
        self.assertEqual(walls.won, 3 + 24)

    def test_sure(self):
        walls = self.make([
            clause("a", "brick", "sure", "water:=:canal"),
            clause("b", "stone", 50, "water:=:canal"),
            clause("c", "brick", 20, "arms:=:weak"),
        ])["city/1/walls"]
        self.assertEqual(self.outcome(walls), (
            "brick", 123, 123, "derived",
            ["a city/1/water", "c city/1/arms"]))

    def test_sure_of_two_things(self):
        with self.assertRaisesRegex(HistoryError, "sure of different"):
            self.make([clause("a", "brick", "sure", "water:=:canal"),
                       clause("b", "stone", "sure", "water:=:canal")])

    def test_nothing_left_names_trait_and_city(self):
        with self.assertRaisesRegex(HistoryError, "walls of city/1"):
            self.make([clause("a", "brick", 4, "water:=:wells")])

    def test_roots_are_derived_when_reasons_prevail(self):
        head = BASE + clause("a", "canal", 10, "prev>water:=:canal")
        record = self.make([], {"city/2/water": "canal"}, 2, None, None,
                           head + HEAD[len(BASE):] + clause(
                               "z", "brick", 4, "water:=:canal")
                           )["city/2/water"]
        # 10 of the winner's 15 are reasons.
        self.assertEqual(self.outcome(record), (
            "canal", 15, 20, "derived", ["a city/1/water"]))

    def test_a_roll_may_still_list_what_helped(self):
        head = BASE.replace("option:canal:5", "option:canal:9").replace(
            "option:wells:5", "option:wells:99")
        head += clause("a", "canal", 6, "prev>water:=:canal")
        record = self.make([], {"city/2/water": "canal"}, 2, None, None,
                           head + HEAD[len(BASE):] + clause(
                               "z", "brick", 4, "water:=:canal")
                           )["city/2/water"]
        self.assertEqual(self.outcome(record), (
            "canal", 15, 114, "roll", ["a city/1/water"]))


class Conditions(Making):
    def why(self, *conditions, cities=1, option="brick", values=None):
        forced = {"city/%d/%s" % (c, k): v for c in range(1, cities + 1)
                  for k, v in (("water", "canal"), ("arms", "weak"))}
        forced.update(values or {})
        records = self.make([
            clause("rest", "reed", 8, "water:=:canal"),
            clause("a", option, "sure", *conditions)], forced, cities)
        record = records["city/%d/walls" % cities]
        return record.why[0] if record.why[0].startswith("a ") else None

    def test_equal_and_unequal(self):
        self.assertEqual(self.why("water:=:canal"), "a city/1/water")
        self.assertIsNone(self.why("water:=:wells"))
        self.assertEqual(self.why("water:!=:wells"), "a city/1/water")
        self.assertIsNone(self.why("water:!=:canal"))

    def test_a_missing_fact_makes_every_test_false(self):
        for op in ("=", "!="):
            self.assertIsNone(self.why("prev>water:%s:canal" % op))
            self.assertIsNone(self.why("water:%s:@prev>water" % op))

    def test_prev_absent_is_the_first_city(self):
        self.assertEqual(self.why("prev:absent"), "a city/1")
        self.assertIsNone(self.why("prev:absent", cities=2))

    def test_prev_present_is_any_later_city(self):
        self.assertEqual(self.why("prev:present", cities=2), "a city/1")
        self.assertIsNone(self.why("prev:present"))

    def test_absent_and_present_are_opposites(self):
        """Both name the thing that was asked, not what it has or lacks."""
        gate = ("trait:gate:city:sym\nwhen:water:=:wells\nminor:yes\n"
                "seen:look:Posts.\nseen:play:Padding.\noption:wide:1\n"
                + clause("g", "wide", 4, "water:=:wells"))
        head = HEAD[:HEAD.index("trait:walls")] + gate + HEAD[
            HEAD.index("trait:walls"):]
        for water, holds in (("wells", "present"), ("canal", "absent")):
            walls = self.make([
                clause("there", "brick", "sure", "gate:present"),
                clause("missing", "stone", "sure", "gate:absent")],
                {"city/1/water": water}, head=head)["city/1/walls"]
            self.assertEqual(walls.why, [
                {"present": "there", "absent": "missing"}[holds] + " city/1"])

    def test_when_with_present(self):
        head = HEAD.replace("trait:walls:city:sym\n",
                            "trait:walls:city:sym\nwhen:prev:present\n"
                            ).replace("option:Elsewhere:1\n",
                                      "option:Elsewhere:1\noption:Third:1\n")
        records = self.make([clause("a", "brick", 4, "prev:present")],
                            cities=3, head=head)
        self.assertEqual([k for k in records if k.endswith("/walls")],
                         ["city/2/walls", "city/3/walls"])

    def test_two_facts(self):
        self.assertEqual(self.why("water:=:@prev>water", cities=2),
                         "a city/2/water city/1/water")
        self.assertIsNone(self.why("water:!=:@prev>water", cities=2))

    def test_keys_in_line_order_without_repeats(self):
        self.assertEqual(
            self.why("arms:=:weak", "water:=:canal", "arms:!=:strong"),
            "a city/1/arms city/1/water")

    def test_option_from_a_fact(self):
        # City 1 is built of reed; the clause for city 2 takes that over.
        self.assertEqual(self.why("water:=:canal", cities=2,
                                  option="@prev>walls",
                                  values={"city/1/walls": "reed"}),
                         "a city/1/walls city/2/water")


NUMBERS = HEAD + clause("z", "brick", 4, "water:=:canal") + """\
trait:age:city:int
stub:yes
chance:yes
seen:look:Floors.
option:young:1
range:-5:-1
option:old:1
range:0:7
trait:gate:city:sym
minor:yes
seen:look:Posts.
seen:play:Padding.
option:wide:1
option:narrow:1
"""


class Numbers(Making):
    def gate(self, condition, age):
        record = self.make([clause("rest", "narrow", 8, "water:=:canal"),
                            clause("a", "wide", "sure", condition)],
                           {"city/1/age": age}, head=NUMBERS)["city/1/gate"]
        return record.value == "wide"

    def test_comparisons(self):
        for condition, age, holds in (
                ("age:<=:3", "3", True), ("age:<=:3", "4", False),
                ("age:>=:-2", "-2", True), ("age:>=:-2", "-3", False),
                ("age:=:7", "7", True), ("age:!=:7", "7", False),
                ("age:=:young", "-1", True), ("age:=:young", "0", False),
                ("age:!=:young", "0", True), ("age:!=:young", "-5", False)):
            self.assertEqual(self.gate(condition, age), holds,
                             (condition, age))

    def test_the_number_is_stored_with_the_odds_of_its_band(self):
        age = self.make([clause("a", "wide", 4, "water:=:canal")],
                        {"city/1/age": "-3"}, head=NUMBERS)["city/1/age"]
        self.assertEqual(self.outcome(age), ("-3", 1, 2, "roll", []))

    def test_numbers_outside_every_band_are_refused(self):
        for bad in ("8", "-6", "young", "07", "--1", "x"):
            with self.assertRaisesRegex(HistoryError, "cannot be"):
                self.make([clause("a", "wide", 4, "water:=:canal")],
                          {"city/1/age": bad}, head=NUMBERS)

    def test_draws_fill_each_band_and_no_more(self):
        """10,000 draws of the years a city stood."""
        content = content_module.load(helpers.REAL)
        stood = content.trait("city", "stood")
        bands = stood.options
        draw = Draw([Row(band, 1, []) for band in bands], True)
        counts = Counter()
        for seed in range(10000):
            value, row = choose(Streams(seed), "city/1/stood", stood, draw)
            self.assertTrue(row.option.low <= int(value) <= row.option.high)
            counts[int(value)] += 1
        for band in bands:
            self.assertGreater(counts[band.low], 0)
            self.assertGreater(counts[band.high], 0)
        self.assertEqual(sorted(counts), list(range(60, 301)))


class RealDraws(unittest.TestCase):
    def test_generated_numbers_stay_in_the_band_that_won(self):
        content = content_module.load(helpers.REAL)
        stood = content.trait("city", "stood")
        first = content.trait("world", "first-year")
        seen = Counter()
        for seed in range(700):
            for r in generate(seed, content, 1).records:
                if r.key == "city/1/stood":
                    band = stood.option_for(r.value)
                    seen[band.id] += 1
                    self.assertEqual(
                        content.clauses[r.why[0].split()[0]][1].option,
                        band.id)
                elif r.key == "world/first-year":
                    seen["first", int(r.value)] += 1
        self.assertEqual({k[1] for k in seen if k[0] == "first"},
                         set(range(-3520, -3459)))
        self.assertEqual({"short", "middling", "long"} - set(seen), set())
        self.assertIsNone(first.option_for("-3459"))


GODS = HEAD + clause("z", "brick", 4, "water:=:canal") + """\
thing:god:city
no:6
""" + clause("g", "yes", 9, "water:=:canal") + """\
trait:domain:god:sym
root:yes
minor:yes
seen:look:Carvings.
seen:play:Padding.
option:salt:1
option:grain:1
trait:mood:god:sym
root:yes
minor:yes
seen:look:Faces.
seen:play:Padding.
option:calm:1
option:cross:1
"""


class AnyThing(Making):
    """'*' for a thing is the same thing on every line."""

    SOURCES = Sources(slots={"god": lambda state, parent: [
        (1, {}), (2, {}), (4, {})]}, options=SOURCES.options)

    def oath(self, gods, *conditions):
        values = {}
        for number in (1, 2, 4):
            key = "city/1/god/%d" % number
            values[key] = "yes" if number in gods else "no"
            if number in gods:
                values[key + "/domain"], values[key + "/mood"] = gods[number]
        text = GODS + """\
thing:oath:city
single:yes
no:1
""" + clause("o", "yes", 9, *conditions)
        # The oath can be forced only if its clause holds.
        values["city/1/oath"] = "yes"
        records = self.make([], values, sources=self.SOURCES,
                            head=text)
        return records["city/1/oath"].why

    def test_lowest_number_that_satisfies_every_line(self):
        conditions = ("god/*>domain:=:salt", "god/*>mood:=:cross")
        # The first god fits one line and the second the other: not enough.
        with self.assertRaisesRegex(HistoryError, "oath cannot be 'yes'"):
            self.oath({1: ("salt", "calm"), 2: ("grain", "cross")},
                       *conditions)
        gods = {1: ("salt", "calm"), 2: ("salt", "cross"),
                4: ("salt", "cross")}
        why = self.oath(gods, *conditions)
        self.assertEqual(why, ["o city/1/god/2/domain city/1/god/2/mood"])

    def test_numbers_may_have_gaps(self):
        why = self.oath({4: ("salt", "calm")}, "god/*>domain:=:salt")
        self.assertEqual(why, ["o city/1/god/4/domain"])


class Repeated(unittest.TestCase):
    """A god's three 'keeps' never share a value."""

    def test_values_differ(self):
        content = helpers.later_content()
        for seed in range(30):
            history = generate(seed, content, [4, 7], {
                "city/4/livelihood": "herds", "city/4/god/1": "yes",
                "city/4/god/1/domain": "boundaries", "city/7/god/2": "no",
                "city/4/reuse/1": "no", "city/7/reuse/1": "no",
                "city/4/fall/kind": "fire", "city/7/fall/kind": "fire",
                "city/7/god/5": "no"}, helpers.LATER_SOURCES)
            kept = {}
            for record in history.records:
                if record.trait == "keeps":
                    kept.setdefault(record.of, []).append(record.value)
            self.assertTrue(kept)
            for values in kept.values():
                self.assertEqual(len(values), 3)
                self.assertEqual(len(set(values)), 3)


class StreamsAndForcing(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.content = content_module.load(helpers.REAL)

    def test_a_stream_opens_once(self):
        streams = Streams(1)
        streams.open("city/1/water")
        streams.open("city/1/water#again")
        with self.assertRaisesRegex(HistoryError, "opened twice"):
            streams.open("city/1/water")

    def not_found(self, history):
        """The keys of things that might have been found and were not."""
        state = State(self.content, 0)
        for record in history.records:
            state.add(record)
        return [key for city in range(2, history.cities + 1)
                for key in ["city/%d/%s/%d" % (city, FIND, n) for n, _
                            in SOURCES.slots[FIND](state, "city/%d" % city)]
                if key not in state.by_key]

    def test_forcing_replaces_only_the_draw(self):
        """Apart from tongues and names: the words are another seed's."""
        def others(history):
            return [write_record(r) for r in history.records
                    if not is_about_names(r)]

        for seed in range(20):
            free = generate(seed, self.content)
            chosen = {r.key: r.value if r.what == "fact" else "yes"
                      for r in free.records
                      if r.how != "fixed" and not is_about_names(r)}
            odd = [r for r in free.records if r.how == "anomaly"]
            self.assertEqual(len(odd), 15)
            for r in odd:
                del chosen[r.key]
                chosen[r.of + "#anomaly"] = r.why[0].split(" ")[0]
            chosen.update({key: "no" for key in self.not_found(free)})
            again = generate(seed + 1000, self.content, forced=chosen)
            self.assertEqual(others(again), others(free))
            self.assertGreater(len(others(free)), 15 * 20)

    def test_refused(self):
        for key, value, message in (
                ("city/1/founded", "-3500", "not a choice"),
                ("city/1", "yes", "not a choice"),
                ("city/1/god/1", "no", "not a choice"),
                ("city/16/water", "river", "nothing called"),
                ("city/1/colour", "red", "nothing called"),
                ("x/city/1/water", "river", "nothing called"),
                ("city/1/water", "lake", "cannot be 'lake'"),
                ("city/1/walls", "old-brick", "cannot be 'old-brick'")):
            with self.assertRaisesRegex(HistoryError, message):
                generate(1, self.content, forced={key: value})

    def test_a_fact_that_is_not_there_cannot_be_set(self):
        with self.assertRaisesRegex(HistoryError, "nothing called"):
            generate(1, self.content, forced={
                "city/1/writing": "none", "city/1/archive": "house-jars"})

    def test_things_take_yes_and_no(self):
        history = helpers.later_history()
        keys = [r.key for r in history.records]
        self.assertIn("city/7/reuse/1", keys)
        self.assertNotIn("city/4/reuse/1", keys)
        with self.assertRaisesRegex(HistoryError, "cannot be 'maybe'"):
            helpers.later_history(**{"city/4/god/1": "maybe"})


if __name__ == "__main__":
    unittest.main()
