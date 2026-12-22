"""Loud roots and the anomaly: the worked example, and every rule about them.

The records and texts of the example were worked out apart from this code."""
import contextlib
import copy
import io
import os
import unittest

from histgen import rawfile
from histgen.__main__ import main
from histgen.check import check, draw_for, record_faults
from histgen.chronicle import chronicle
from histgen.generate import generate
from histgen.model import HistoryError
from histgen.tests import helpers
from histgen.tests.test_choose import HEAD, Making, clause
from histgen.tests.test_content import Loading
from histgen.tests.test_examples import words
from histgen.why import why

ESHKALUM = """
Eshkalum, layer 2. Founded 3031 BC, fell 2908 BC.

The temple ruled it. The temple's horn got the city out of bed and sent it
home again. The canals had to be dug out every spring, and the temple kept the
list of who owed days. Its people feared their dead. At dusk every household
stopped work to set a lamp on the sill against its own grandfathers. It drew
its water from canals. It lived on barley. It did not want strangers. It wrote
on clay. It was neither rich nor poor. Its soldiers were few. It buried its
dead in clay coffins with sealed lids. People thought the dead walked home,
and that a lid stamped with the family's own seal would turn them back. It
paid in barley. The temple paid its people in rations, so every house already
owned a measuring jar. It was built of mudbrick. Dredging left a bank of wet
clay at every door, free to whoever would mould it. It kept its tablets in the
temple storerooms. The ration lists were made up there, and a list that left
the building could be altered. Temple porters should have kept its gates. The
priests never let a key out of the house. Hired hillmen kept its gates. In a
city shut to strangers every porter was somebody's cousin, and the hillmen had
nobody there to steal for. Its god had charge of the dead. What people feared
most, they fed before they fed themselves. It outlasted the memory of its
founders. A granary with one keeper carried it through years when heirs would
have fought. It starved. The canal water left its salt in the fields, and each
harvest came up thinner.
"""

TUBARRA = """
Tubarra, layer 1. Founded 2827 BC, fell 2753 BC.

It lived by its flocks. Weddings, debts and wars all waited until lambing was
over. Barley would not come up through the old city's salt, but salt-bush did,
and sheep will eat salt-bush. It drew its water from wells. The old canals
only brought more salt, so the settlers dug. The heads of the old families
ruled it. A well waters so many head and no more, and the old men did the
counting. It welcomed strangers. Drovers came from every valley to sell, and a
town that turned them away would have been left to eat its own wool. It
honoured its dead. It wrote nothing down. Old men who knew every ewe by sight
had no use for marks on clay. It was neither rich nor poor. Its soldiers were
many and good. Boys who had kept wolves off with a sling could keep off men.
It paid in wool by weight. A fleece was the one thing every family had at
shearing. It was built from the bricks of dead houses. The mound under it was
a hill of bricks already made. Each household manned the wall in turn. A
family that sent no slinger lost its say about the wells. Its dead should have
lain out in the fields. Most people died out at the summer camps, and nobody
carried a body four days home. It buried its dead in clay coffins with sealed
lids. The wells went down through the old city's graves, and a whole coffin
was too good to put back. Its god had charge of boundaries. Every quarrel was
over where one flock's grass stopped, and people needed someone to swear by.
It did not last three generations. The flocks ate the near grass first, and
each summer the young men camped further off. It burned. Every loft was packed
with greasy wool, waiting for the price to rise.
"""

WHY_BURIAL = """\
city/4/burial = coffin  (the anomaly of Tubarra)
  Usual: field.
  Most people died out at the summer camps, and nobody carried a body four
  days home. (Counted three times: livelihood was loud here.)
    city/4/livelihood = herds  (11 in 22)
      Barley would not come up through the old city's salt, but salt-bush did,
      and sheep will eat salt-bush.
        city/3/fall/kind = famine, in Eshkalum  (10 in 18)
  But:
  The wells went down through the old city's graves, and a whole coffin was
  too good to put back.
    city/3/burial = coffin, in Eshkalum  (26 in 36)
      People thought the dead walked home, and that a lid stamped with the
      family's own seal would turn them back. (Counted three times: death was
      loud here.)
        city/3/death = feared, in Eshkalum  (chance, 4 in 11)
    city/4/water = wells  (13 in 25)
      The old canals only brought more salt, so the settlers dug.
        city/3/water = canal, in Eshkalum  (chance, 5 in 15)
        city/3/fall/kind = famine, in Eshkalum  (10 in 18) (above)
"""


def record(history, key):
    return [r for r in history.records if r.key == key][0]


class Example(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.content = helpers.odd_content()
        cls.history = helpers.odd_cities(cls.content)

    def test_records(self):
        self.assertEqual(helpers.lines(self.history),
                         helpers.expected_lines("odd-cities"))

    def test_passes_its_own_check(self):
        report = check(self.history, [], self.content)
        self.assertEqual((report.open, report.sealed, report.warnings),
                         ([], [], []))

    def test_chronicle(self):
        cities = chronicle(self.history, self.content).split("\n\n\n")
        self.assertEqual(words(cities[2]), words(ESHKALUM))
        self.assertEqual(words(cities[3]), words(TUBARRA))

    def test_none_is_not_told(self):
        """Nor is its reason, which only 'why' gives."""
        text = self.content.clauses["one-worry"][1].text
        self.assertNotIn(text, words(chronicle(self.history, self.content)))
        self.assertIn(text, words(why(self.history, self.content,
                                      "city/4/loud/2")))

    def test_why(self):
        self.assertEqual(why(self.history, self.content, "city/4/burial", 2),
                         WHY_BURIAL)

    def odds(self, key):
        text = why(self.history, self.content, key, depth=0, odds=True)
        return {line.split()[0]: line.split(None, 2)[1:]
                for line in text.splitlines() if line.startswith("  ")}

    def test_odds_are_tripled(self):
        """The table of city 4, with the weights of each draw."""
        for key, expected in (
                ("loud/1", {"water": "7", "livelihood": "9", "arms": "7"}),
                ("loud/2", {"water": "7", "arms": "7", "none": "7"}),
                ("money", {"silver": "8", "wool": "25"}),
                ("walls", {"mudbrick": "12", "old-brick": "9"}),
                ("guards", {"hired": "7", "levy": "11"}),
                ("god/1/domain", {"the-dead": "8", "boundaries": "26"}),
                ("stood", {"short": "21", "middling": "10"}),
                ("fall/kind", {"fire": "26", "invasion": "4",
                               "plague": "8"})):
            rows = self.odds("city/4/" + key)
            self.assertEqual({k: v[0] for k, v in rows.items()
                              if v[0] != "0"}, expected, key)
        self.assertIn("wool-lofts +24",
                      self.odds("city/4/fall/kind")["fire"][1])
        self.assertIn("good-slings -4",
                      self.odds("city/4/fall/kind")["invasion"][1])

    def test_odds_of_an_anomaly(self):
        rows = self.odds("city/4/burial")
        self.assertEqual(rows["old-lids"][0], "6")
        self.assertEqual((rows["floor"][0], rows["field"][0]), ("12", "22"))

    def test_why_says_what_was_counted_three_times(self):
        text = words(why(self.history, self.content, "city/3/money"))
        self.assertIn("measuring jar. (Counted three times: ruler was loud "
                      "here.)", text)
        self.assertIn("every debtor had. city/3/livelihood", text)
        # Roots are decided before anything is loud.
        text = why(self.history, self.content, "city/3/ruler", 1)
        self.assertNotIn("Counted", text)

    def test_content_without_them_still_runs(self):
        """No anomaly is asked for where no trait may be odd."""
        content = helpers.two_content()
        self.assertEqual((content.loud, content.odd), (None, []))
        self.assertEqual(check(helpers.two_cities(content), [],
                               content).open, [])


LOUD = """\
trait:loud:city:sym
repeats:2:2
minor:yes
seen:look:Songs.
seen:play:Padding.
option:water:1
option:arms:1
option:none:1
"""
WALLS = HEAD[HEAD.index("trait:walls"):]
ROOTS = HEAD[:HEAD.index("trait:walls")]
WAKE = (clause("l1", "water", 8, "water:=:canal")
        + clause("l2", "arms", 8, "arms:=:weak")
        + clause("l3", "none", 8, "arms:=:weak", "loud/1:!=:none"))


class Loudness(Making):
    def walls(self, loud, *clauses):
        values = {"city/1/loud/1": loud[0], "city/1/loud/2": loud[1]}
        return self.outcome(self.make(
            [], dict(values, **{"city/1/walls": "brick"}),
            head=ROOTS + LOUD + WAKE + WALLS + "".join(clauses)
        )["city/1/walls"])

    def test_two_loud_keys_still_make_it_three(self):
        both = clause("a", "brick", 4, "water:=:canal", "arms:=:weak")
        for loud, won in ((("water", "none"), 3 + 12),
                          (("water", "arms"), 3 + 12)):
            self.assertEqual(self.walls(loud, both)[1], won)

    def test_only_reasons_that_rest_on_it(self):
        clauses = (clause("a", "brick", 4, "water:=:canal"),
                   clause("b", "stone", 5, "arms:=:weak"))
        self.assertEqual(self.walls(("water", "none"), *clauses)[1:3],
                         (15, 15 + 7))
        self.assertEqual(self.walls(("arms", "none"), *clauses)[1:3],
                         (7, 7 + 17))

    def test_reasons_against_count_three_times_too(self):
        clauses = (clause("a", "brick", 9, "water:=:canal"),
                   clause("b", "brick", -2, "arms:=:weak"))
        self.assertEqual(self.walls(("arms", "none"), *clauses)[1],
                         3 + 9 - 6)

    def test_sure_is_never_tripled(self):
        self.assertEqual(self.walls(("water", "arms"), clause(
            "a", "brick", "sure", "water:=:canal"))[1], 103)

    def test_the_loud_roots_of_another_city_do_not_count(self):
        values = {"city/%d/%s" % (c, k): v for c in (1, 2) for k, v in (
            ("water", "canal"), ("arms", "weak"), ("walls", "brick"))}
        values.update({"city/1/loud/1": "water", "city/1/loud/2": "none",
                       "city/2/loud/1": "arms", "city/2/loud/2": "none"})
        made = self.make([], values, 2, head=ROOTS + LOUD + WAKE + WALLS + (
            clause("a", "brick", 4, "water:=:canal")
            + clause("b", "brick", 5, "prev>water:=:canal")))
        self.assertEqual([made["city/%d/walls" % c].won for c in (1, 2)],
                         [3 + 12, 3 + 4 + 5])


class Refused(Loading):
    """What the loader says of 'loud', 'may-be-odd', 'usual' and 'oddity'."""
    GOOD = (ROOTS + LOUD + WAKE + WALLS.replace(
        "seen:look:Bricks.", "may-be-odd:yes\nseen:look:Bricks.")
        + clause("a", "brick", 4, "water:=:canal")
        + "usual:brick\ntext:It should have been brick.\n"
        + clause("o", "stone", 6, "arms:=:weak").replace("clause:", "oddity:"))

    def swap(self, old, new, message):
        self.assertEqual(self.GOOD.count(old), 1, old)
        self.refuse(self.GOOD.replace(old, new), message)

    def test_good(self):
        content = self.load(self.GOOD)
        self.assertEqual([t.name for t in content.odd], ["walls"])
        self.load(self.GOOD.replace(LOUD + WAKE, ""))

    def test_loud(self):
        self.swap("option:none:1", "option:none:1\noption:walls:1",
                  "'walls' is not a root")
        self.refuse(ROOTS + LOUD.replace("repeats:2:2\n", "") + clause(
            "l1", "water", 8, "water:=:canal"), "repeated")
        self.refuse(ROOTS + WALLS + clause("a", "brick", 4, "water:=:canal")
                    + LOUD + WAKE, "right after the last root")

    def test_what_may_be_odd(self):
        self.swap("may-be-odd:yes", "may-be-odd:no", "only be 'yes'")
        self.swap("may-be-odd:yes\n", "", "not marked 'may-be-odd'")
        self.swap("may-be-odd:yes", "may-be-odd:yes\nwhen:arms:=:weak",
                  "the last that may be odd, so it cannot have a 'when'")
        self.swap("may-be-odd:yes", "may-be-odd:yes\nrepeats:2:2",
                  "cannot be odd")
        self.swap("option:strong:5", "option:strong:5\nmay-be-odd:yes",
                  "cannot be odd")
        at = self.GOOD.index("oddity:")
        self.refuse(self.GOOD[:at], "has no oddity")
        self.refuse(self.GOOD + "thing:god:city\nfixed:yes\n"
                    "trait:mood:god:sym\nmay-be-odd:yes\nminor:yes\n"
                    "seen:look:Faces.\nseen:play:Padding.\n"
                    "option:calm:1\noption:cross:1\n"
                    + clause("m", "calm", 4, "water:=:canal"), "cannot be odd")

    GATE = ("trait:gate:city:sym\nminor:yes\nseen:look:Posts.\n"
            "seen:play:Padding.\noption:wide:1\n"
            + clause("g", "wide", 4, "water:=:canal"))

    def test_it_reads_whatever_is_decided_by_then(self):
        for old in ("if:water:=:canal\ntext:The sentence called a ",
                    "if:arms:=:weak\ntext:The sentence called o "):
            self.assertEqual(self.GOOD.count(old), 1)
            rest = old[old.index("\n"):]
            text = self.GOOD.replace(old, "if:gate:=:wide" + rest)
            self.load(text.replace("trait:walls", self.GATE + "trait:walls"))
            self.refuse(text + self.GATE, "'gate' is decided later")
            self.load(self.GOOD.replace(old, "if:loud/1:=:arms" + rest))

    def test_only_the_last_must_be_there_in_every_city(self):
        """The one before it may have a 'when'."""
        odd = self.GATE.replace("minor:yes", "minor:yes\nmay-be-odd:yes\n"
                                "when:arms:=:weak") + clause(
            "p", "wide", 4, "arms:=:weak").replace("clause:", "oddity:")
        content = self.load(self.GOOD.replace("trait:walls",
                                              odd + "trait:walls"))
        self.assertEqual([t.name for t in content.odd], ["gate", "walls"])
        self.refuse(self.GOOD + odd, "'gate' is the last that may be odd")

    def test_oddity(self):
        line = "oddity:o:stone:6"
        self.swap(line, "oddity:a:stone:6", "given twice")
        self.swap(line, "oddity:o:mud:6", "no option 'mud'")
        self.swap(line, "oddity:o:*:6", "no option '*'")
        self.swap(line, "oddity:o:stone:0", "out of range")
        self.swap(line, "oddity:o:stone:sure", "not a number")
        self.swap("The sentence called o has quite enough words here.",
                  "Too short to say.", "at least 8 words")
        self.swap("The sentence called o has", "The sentence called a has",
                  "used twice")
        at = self.GOOD.index("if:arms:=:weak\ntext:The sentence called o")
        self.refuse(self.GOOD[:at] + self.GOOD[at:].split("\n", 1)[1],
                    "has no condition")
        self.refuse(self.GOOD[:at] + "if:arms:=:weak\n", "has no text")

    def test_usual(self):
        self.swap("usual:brick", "usual:mud", "no option 'mud'")
        self.swap("usual:brick", "usual:brick\ntext:Once.\nusual:brick",
                  "given twice")
        self.swap("\ntext:It should have been brick.", "", "has no text")

    def test_hashes(self):
        """'usual:' counts as a rule, and its sentence as a sentence."""
        good = self.load(self.GOOD)
        other = self.load(self.GOOD.replace("have been brick", "be brick"))
        self.assertEqual(good.rules, other.rules)
        self.assertNotEqual(good.texts, other.texts)
        lines = "usual:brick\ntext:It should have been brick.\n"
        other = self.load(self.GOOD.replace(lines, ""))
        self.assertNotEqual(good.rules, other.rules)


class Choosing(unittest.TestCase):
    """Which oddities are in the draw, on content with three of them."""
    TEXT = (ROOTS + LOUD + WAKE + WALLS.replace(
        "seen:look:Bricks.", "may-be-odd:yes\nseen:look:Bricks.")
        + clause("a", "brick", 4, "water:=:canal")
        + clause("b", "stone", 5, "arms:=:weak")
        + "usual:brick\ntext:Brick was usual.\n"
        + (clause("o1", "reed", 6, "arms:=:weak")
           + clause("o2", "brick", 2, "arms:=:weak")
           + clause("o3", "stone", 4, "arms:=:weak")).replace(
               "clause:", "oddity:"))
    ROOT_VALUES = {"city/1/water": "canal", "city/1/arms": "weak"}

    def make(self, values, seed=1, text=None):
        folder = helpers.Folder(self)
        folder.write("a.txt", text or self.TEXT)
        content = folder.load()
        history = generate(seed, content, 1, dict(self.ROOT_VALUES, **values))
        history.set = ["%s=%s" % item for item in
                       dict(self.ROOT_VALUES, **values).items()]
        self.assertEqual(check(history, [], content).open, [])
        return record(history, "city/1/walls")

    def test_the_usual_value_is_the_heaviest(self):
        # Loud water: brick 3 + 12, stone 2 + 5. So o2 is out: 6 + 4.
        for id_, value, won in (("o1", "reed", 6), ("o3", "stone", 4)):
            odd = self.make({"city/1/loud/1": "water", "city/1/loud/2": "none",
                             "city/1#anomaly": id_})
            self.assertEqual((odd.value, odd.how, odd.won, odd.total,
                              odd.expected, odd.why, odd.against), (
                value, "anomaly", won, 10, "brick", [id_ + " city/1/arms"],
                ["a city/1/water"]))
        with self.assertRaisesRegex(HistoryError, "cannot be 'o2'"):
            self.make({"city/1/loud/1": "water", "city/1/loud/2": "none",
                       "city/1#anomaly": "o2"})

    def test_ties_go_to_the_first(self):
        """Without loudness both weigh 7, and brick comes first."""
        text = self.TEXT.replace(LOUD + WAKE, "")
        self.assertEqual(self.make({}, 1, text).expected, "brick")

    def test_shares(self):
        """6 in 10 and 4 in 10, over 1,000 seeds."""
        count = 0
        for seed in range(1000):
            if seed == 0:
                folder = helpers.Folder(self)
                folder.write("a.txt", self.TEXT)
                content = folder.load()
            values = dict(self.ROOT_VALUES, **{"city/1/loud/1": "water",
                                               "city/1/loud/2": "none"})
            count += record(generate(seed, content, 1, values),
                            "city/1/walls").value == "reed"
        self.assertTrue(540 <= count <= 660, count)   # four deviations

    def test_nothing_odd_stops_it(self):
        text = self.TEXT.replace("if:arms:=:weak\ntext:The sentence called o",
                                 "if:arms:=:strong\ntext:The sentence called "
                                 "o")
        with self.assertRaisesRegex(HistoryError, "nothing can be odd in "
                                    "city/1$"):
            self.make({}, 1, text)


class Token(unittest.TestCase):
    """A city's one anomaly goes down the traits that may be odd."""

    @staticmethod
    def trait(name, when="", ids="12", root="water:=:canal"):
        """brick is usual; two oddities, for the other two options."""
        text = ("trait:%s:city:sym\nmay-be-odd:yes\n%sminor:yes\n"
                "seen:look:Bricks.\nseen:play:Padding.\noption:brick:2\n"
                "option:stone:1\noption:reed:1\n" % (name, when))
        text += clause(name + "-a", "brick", 8, root)
        for number, option in zip(ids, ("stone", "reed")):
            text += clause(name + "-" + number, option, 5, root).replace(
                "clause:", "oddity:")
        return text

    def content(self, *traits):
        folder = helpers.Folder(self)
        names = "".join("option:%s:1\n" % name for name in "ABCDE")
        folder.write("a.txt", ROOTS.replace("option:Elsewhere:1\n", names)
                     + "".join(traits))
        return folder.load()

    def make(self, content, seed, cities=1, **values):
        forced = {"city/%d/water" % c: "canal" for c in range(1, cities + 1)}
        forced.update((k.replace("_", "/").replace("/anomaly", "#anomaly"), v)
                      for k, v in values.items())
        history = generate(seed, content, cities, forced)
        history.set = ["%s=%s" % item for item in forced.items()]
        self.assertEqual(check(history, [], content).open, [])
        return history

    @staticmethod
    def odd(history):
        return [(r.city, r.trait, r.why[0].split(" ")[0])
                for r in history.records if r.how == "anomaly"]

    def test_the_chance_at_each_trait(self):
        """3 in 6, 3 in 5 and 3 in 4 of what is left, then all of it."""
        names = ["ta", "tb", "tc", "td", "te"]
        content = self.content(*[self.trait(n) for n in names])
        count = {n: 0 for n in names}
        for seed in range(2000):
            (_, name, _), = self.odd(self.make(content, seed))
            count[name] += 1
        # Of 2,000: 1/2, 1/2 * 3/5, 1/5 * 3/4, 1/20. Four deviations.
        for name, share, off in (("ta", 1000, 90), ("tb", 600, 82),
                                 ("tc", 300, 64), ("td", 100, 39)):
            self.assertTrue(abs(count[name] - share) <= off, count)
        self.assertEqual(count["te"], 0)

    def test_a_trait_that_is_missing_or_has_none_is_passed_over(self):
        content = self.content(
            self.trait("ta", when="when:arms:=:weak\n"),
            self.trait("tb"), self.trait("tc"))
        for seed in range(30):
            odd = self.odd(self.make(content, seed, city_1_arms="strong"))
            self.assertEqual(odd[0][1], "tb")
            self.assertEqual(len(odd), 1)
        content = self.content(self.trait("ta").replace(
            "oddity:ta-1:stone:5\nif:water:=:canal",
            "oddity:ta-1:stone:5\nif:water:=:wells").replace(
            "oddity:ta-2:reed:5\nif:water:=:canal",
            "oddity:ta-2:reed:5\nif:water:=:wells"), self.trait("tb"))
        self.assertEqual(self.odd(self.make(content, 1))[0][1], "tb")

    def test_an_oddity_comes_once_until_the_last_trait_runs_out(self):
        content = self.content(self.trait("ta"), self.trait("tb"))
        for seed in range(20):
            history = self.make(content, seed, 6)
            odd = self.odd(history)
            # ta is the last but one, so it is certain while it has any left.
            self.assertEqual([o[1] for o in odd], ["ta"] * 2 + ["tb"] * 4)
            self.assertEqual(sorted(o[2] for o in odd[:4]),
                             ["ta-1", "ta-2", "tb-1", "tb-2"])
            records = {r.key: r for r in history.records}
            self.assertEqual([records["city/%d/%s" % o[:2]].total
                              for o in odd], [10, 5, 10, 5, 10, 10])

    def test_the_record_stands_in_its_own_place(self):
        content = self.content(self.trait("ta"), self.trait("tb"))
        keys = [r.key for r in self.make(content, 3).records]
        self.assertEqual(keys[-2:], ["city/1/ta", "city/1/tb"])

    def test_later_facts_follow_from_the_odd_value(self):
        later = (self.trait("tb").replace("may-be-odd:yes\n", "").split(
            "oddity:")[0] + clause("z", "reed", "sure", "ta:!=:brick"))
        content = self.content(self.trait("ta"), later)
        records = {r.key: r for r in self.make(content, 3).records}
        self.assertEqual(records["city/1/tb"].why[0], "z city/1/ta")

    def test_a_forced_oddity_waits_for_its_trait(self):
        content = self.content(*[self.trait(n) for n in ("ta", "tb", "tc")])
        for seed in range(20):
            for id_ in ("ta-1", "tb-2", "tc-1"):
                self.assertEqual(self.odd(self.make(
                    content, seed, city_1_anomaly=id_)), [(1, id_[:2], id_)])

    def test_a_forced_oddity_that_is_not_available(self):
        content = self.content(
            self.trait("ta", when="when:arms:=:weak\n"), self.trait("tb"))
        for changes in (
                {"city_1_anomaly": "ta-1", "city_1_arms": "strong"},
                {"city_1_anomaly": "ta-1", "city_1_arms": "weak",
                 "city_1_ta": "brick"},
                {"city_1_anomaly": "tb-1", "city_1_tb": "brick"},
                {"city_1_anomaly": "ta-1", "city_1_arms": "weak",
                 "city_2_anomaly": "ta-1", "city_2_arms": "weak"}):
            with self.assertRaisesRegex(HistoryError, "cannot be 't[ab]-1'"):
                self.make(content, 1, 2, **changes)

    def test_setting_the_last_trait_matters_only_if_the_token_gets_there(self):
        content = self.content(self.trait("ta"), self.trait("tb"))
        self.assertEqual(self.odd(self.make(content, 1, city_1_tb="brick"))[
            0][1], "ta")
        with self.assertRaisesRegex(HistoryError, "nothing can be odd in "
                                    "city/1, with ta and tb set by hand$"):
            self.make(content, 1, city_1_ta="brick", city_1_tb="brick")

    def test_check_accepts_either_outcome_before_the_last(self):
        """But not an oddity that was used already, or one too many."""
        content = self.content(*[self.trait(n) for n in ("ta", "tb", "tc")])
        for id_ in ("ta-1", "tb-1", "tc-1"):
            history = self.make(content, 1, city_1_anomaly=id_)
            history.set = []
            self.assertEqual(check(history, [], content).open, [])
        history = self.make(content, 1, 2, city_1_anomaly="ta-1",
                            city_2_anomaly="ta-2")
        history.set = []
        again = record(history, "city/2/ta")
        again.value, again.total = "stone", 10
        again.why = ["ta-1 city/2/water"]
        self.assertIn(("city/2/ta", "its oddity had no chance"),
                      check(history, [], content).open)


class Damage(unittest.TestCase):
    KEY = "city/4/burial"
    CHANGES = [
        ("key", "city/4/money"), ("key", "city/4/nonsense"), ("city", 3),
        ("what", "thing"), ("of", "city/3"), ("trait", "guards"),
        ("value", "floor"), ("value", "field"), ("value", "nonsense"),
        ("how", "derived"), ("how", "roll"), ("how", "fixed"), ("won", 5),
        ("won", 7), ("total", 7), ("total", 5),
        ("why", []), ("why", ["no-cousins city/4/ruler city/4/openness"]),
        ("why", ["near-hearth city/4/death"]),
        ("why", ["nonsense city/3/burial city/4/water"]),
        ("why", ["old-lids city/4/water city/3/burial"]),
        ("why", ["old-lids city/3/burial"]),
        ("why", ["old-lids city/3/burial city/4/water"] * 2),
        ("expected", ""), ("expected", "floor"), ("expected", "coffin"),
        ("expected", "nonsense"),
        ("against", []), ("against", ["near-hearth city/4/death"]),
        ("against", ["summer-camps city/4/livelihood"] * 2),
        ("against", ["summer-camps city/3/livelihood"]),
        ("against", ["old-lids city/3/burial city/4/water"]),
        ("sealed", 1)]

    def setUp(self):
        self.content = helpers.odd_content()
        self.history = helpers.odd_cities(self.content)

    def test_every_field(self):
        for name, value in self.CHANGES:
            history = copy.deepcopy(self.history)
            self.assertNotEqual(getattr(record(history, self.KEY), name),
                                value)
            setattr(record(history, self.KEY), name, value)
            report = check(history, [], self.content)
            self.assertTrue(report.open or report.sealed, (name, value))

    def test_one_in_each_city(self):
        # An ordinary burial, right in itself but for the missing anomaly.
        plain = record(self.history, self.KEY)
        plain.value, plain.how, plain.won, plain.total = ("field", "derived",
                                                          22, 34)
        plain.why, plain.expected, plain.against = plain.against, "", []
        self.assertEqual(record_faults(plain, self.content, {
            r.key: r for r in self.history.records}), [])
        faults = check(self.history, [], self.content).open
        self.assertIn(("city/4", "it has 0 anomalies and not one"), faults)

    def test_two_in_one_city(self):
        second = record(self.history, "city/3/burial")
        second.how, second.expected = "anomaly", "floor"
        second.why = ["old-lids city/2/burial city/3/water"]
        second.against = ["near-hearth city/3/death"]
        self.assertIn(("city/3", "it has 2 anomalies and not one"),
                      check(self.history, [], self.content).open)

    def test_a_trait_that_may_not_be_odd(self):
        walls = record(self.history, "city/4/walls")
        walls.how, walls.expected = "anomaly", "mudbrick"
        walls.against = ["well-spoil city/4/water"]
        self.assertIn(("city/4/walls", "this cannot be an anomaly"),
                      check(self.history, [], self.content).open)


class SetByHand(unittest.TestCase):
    def setUp(self):
        self.folder = helpers.Folder(self)
        self.file = self.folder.file("h.json")

    def gen(self, *entries, seed="7", data=None):
        args = ["gen", seed, "--out", self.file, "--cities", "4"]
        for entry in entries:
            args += ["--set", entry]
        return self.run_main(*args, *(["--data", data] if data else []))

    def run_main(self, *args):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = main(list(args))
        return code, out.getvalue(), err.getvalue()

    def records(self):
        return {r.key: r for r in rawfile.load(self.file).records}

    def odd_of(self, city):
        return [r for r in self.records().values()
                if r.city == city and r.how == "anomaly"]

    def test_a_trait_that_is_set_is_an_ordinary_fact(self):
        """Set what was odd to what was usual, over 20 seeds: the anomaly goes
        on to a later trait. From the last there is nowhere to go."""
        order = [t.name for t in helpers.real_content().odd]
        ends = {True: 0, False: 0}
        for seed in range(20):
            self.assertEqual(self.gen(seed=str(seed))[0], 0)
            odd = self.odd_of(2)[0]
            last = odd.trait == order[-1]
            ends[last] += 1
            entry = "%s=%s" % (odd.key, odd.expected)
            code, _, err = self.gen(entry, seed=str(seed))
            self.assertEqual(code, 2 if last else 0)
            if last:
                self.assertIn("nothing can be odd in city/2, with %s set by "
                              "hand" % odd.trait, err)
                continue
            found = self.records()[odd.key]
            self.assertEqual((found.value, found.how, found.why),
                             (odd.expected, "derived", odd.against))
            now = self.odd_of(2)
            self.assertEqual(len(now), 1)
            self.assertGreater(order.index(now[0].trait),
                               order.index(odd.trait))
            self.assertEqual(self.run_main("check", self.file), (0, "", ""))
        self.assertGreater(min(ends.values()), 1)

    def test_refused_if_nothing_can_be_odd(self):
        """Every trait that may be odd is set to what its clauses gave."""
        order = [t.name for t in helpers.real_content().odd]
        anchor = {}
        for seed in range(20):
            self.gen(seed=str(seed))
            odd = self.odd_of(2)[0]
            if odd.trait == order[-1]:
                records = self.records()
                anchor[seed] = [records["city/2/" + n] for n in order
                                if "city/2/" + n in records]
        for seed, records in anchor.items():
            entries = ["%s=%s" % (r.key, r.expected or r.value)
                       for r in records]
            code, out, err = self.gen(*entries, seed=str(seed))
            self.assertEqual((code, out), (2, ""))
            self.assertIn("nothing can be odd in city/2, with %s set by hand"
                          % " and ".join(r.trait for r in records), err)
        self.assertTrue(anchor)

    def test_forcing_an_oddity(self):
        """In the example's content only certain cities are possible, so all
        else is set, as in the example."""
        data = os.path.join(helpers.DATA, "odd-cities")
        values = helpers.chosen_values("odd-cities")
        self.assertEqual(values["city/4#anomaly"], "old-lids")
        entries = ["%s=%s" % item for item in values.items()]
        self.assertEqual(self.gen(*entries, data=data)[0], 0)
        self.assertEqual(self.run_main("check", self.file, "--data", data),
                         (0, "", ""))
        self.assertEqual(self.odd_of(4)[0].value, "coffin")
        text = self.run_main("why", self.file, "city/4/burial", "--data",
                             data, "--depth", "0")[1]
        self.assertEqual(text, "city/4/burial = coffin  (the anomaly of "
                         "Tubarra) (set by hand)\n")

        def refused(message, **changes):
            changed = dict(values, **{k.replace("_", "/"): v for k, v
                                      in changes.items()})
            changed = {k.replace("/anomaly", "#anomaly"): v
                       for k, v in changed.items()}
            code, out, err = self.gen(*["%s=%s" % item for item
                                        in changed.items()], data=data)
            self.assertEqual((code, out), (2, ""))
            self.assertIn(message, err)
        # Not available there.
        refused("cannot be 'no-cousins'", city_4_anomaly="no-cousins")
        refused("cannot be 'nonsense'", city_4_anomaly="nonsense")

    def test_an_oddity_whose_trait_is_set_too(self):
        self.assertEqual(self.gen()[0], 0)
        odd = self.odd_of(2)[0]
        id_ = odd.why[0].split(" ")[0]
        self.assertEqual(self.gen("city/2#anomaly=" + id_)[0], 0)
        self.assertEqual(self.odd_of(2)[0].value, odd.value)
        code, _, err = self.gen("city/2#anomaly=" + id_,
                                "%s=%s" % (odd.key, odd.expected))
        self.assertEqual(code, 2)
        self.assertIn("city/2#anomaly cannot be '%s'" % id_, err)

    def test_loud_roots(self):
        good = ("city/1/water=marsh", "city/1/death=feared",
                "city/1/loud/1=death", "city/1/loud/2=water")
        self.assertEqual(self.gen(*good)[0], 0)
        self.assertEqual(self.run_main("check", self.file), (0, "", ""))
        found = self.records()
        self.assertEqual((found["city/1/loud/1"].value,
                          found["city/1/loud/2"].value), ("death", "water"))
        for bad in ("city/1/loud/1=none", "city/1/loud/1=walls",
                    "city/1/loud/2=death", "city/1/loud/3=water"):
            code, out, err = self.gen(*good[:3], bad) if (
                "loud/1" not in bad) else self.gen(bad)
            self.assertEqual((code, out), (2, ""), bad)
            self.assertTrue(err.startswith("error: "), bad)

    def test_the_header_may_not_claim_another_oddity(self):
        content = helpers.odd_content()
        history = helpers.odd_cities(content)
        history.set = ["city/4#anomaly=old-lids"]
        self.assertEqual(check(history, [], content).open, [])
        for wrong in ("city/4#anomaly=no-cousins", "city/4#anomaly=",
                      "city/5#anomaly=old-lids", "city/4/burial=coffin"):
            history.set = [wrong]
            self.assertTrue(check(history, [], content).open, wrong)


if __name__ == "__main__":
    unittest.main()
