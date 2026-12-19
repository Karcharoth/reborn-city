"""The real content: what must hold for every city it can make.

This goes through 200 seeds. After a change to the content, also run by hand

    python3 -m histgen.tests.survey 1000
    python3 -m histgen.tests.survey --check 1000

which take over a minute each.
"""
import copy
import unittest
from collections import Counter

from histgen import rawfile
from histgen.check import check
from histgen.chronicle import chronicle
from histgen.content import Trait
from histgen.generate import generate
from histgen.model import is_number
from histgen.tests import helpers, walk
from histgen.tests.survey import Survey

ROOTS = ["water", "livelihood", "ruler", "openness", "death", "writing",
         "wealth", "arms"]
DERIVED = ["burial", "money", "walls", "guards", "archive"]
FALLS = ["flood", "fire", "famine", "invasion", "plague"]


class RealContent(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.content = helpers.real_content()
        cls.survey = Survey(cls.content, range(200), keep=True)
        cls.histories = cls.survey.kept
        cls.traits = [t for thing in cls.content.things.values()
                      for t in thing.traits]
        cls.derived = [t for t in cls.traits
                       if not (t.root or t.chance or t.fixed)]

    def test_roots_come_first_in_the_design_order(self):
        roots = [t for t in self.traits if t.root]
        self.assertEqual([t.name for t in roots], ROOTS)
        for trait in roots:
            self.assertTrue(3 <= len(trait.options) <= 5, trait.name)

    def test_derived_facts(self):
        names = [t.name for t in self.derived if not t.stub]
        self.assertEqual(names, ["loud"] + DERIVED)
        for trait in self.derived:
            for option in trait.options:
                self.assertTrue(any(c.option == option.id and c.weight > 0
                                    for c in trait.clauses),
                                "%s: %s" % (trait.name, option.id))

    def test_archive_needs_writing(self):
        history = generate(3, self.content, 2, {"city/1/writing": "none",
                                                "city/2/writing": "clay"})
        keys = [r.key for r in history.records]
        self.assertNotIn("city/1/archive", keys)
        self.assertIn("city/2/archive", keys)

    def test_falls(self):
        self.assertEqual([o.id for o in self.content.trait(
            "fall", "kind").options], FALLS)

    def test_placeholders_are_marked(self):
        marked = {t.name for t in self.traits if t.stub}
        self.assertEqual(marked, {"name", "late", "founded", "domain",
                                  "stood", "kind", "fell"})

    def test_every_root_matters_to_others(self):
        for name in ROOTS:
            users = [clause.id for owner, clause
                     in self.content.clauses.values()
                     if owner.name != name and any(
                         p.trait and p.trait.name == name
                         for p in walk.paths_of(clause.conditions))]
            self.assertGreaterEqual(len(users), 3, name)

    def test_every_option_has_a_sentence(self):
        for trait in self.traits:
            if trait.name in ("name", "late"):
                continue    # these are told in the heading
            for option in trait.options:
                if trait is not self.content.loud:
                    self.assertTrue(option.text,
                                    "%s %s" % (trait.name, option.id))
                if trait.may_be_odd:
                    self.assertTrue(trait.usual_for(option.id),
                                    "%s %s" % (trait.name, option.id))

    def test_loud_roots(self):
        loud = self.content.loud
        self.assertEqual([o.id for o in loud.options], ROOTS + ["none"])
        count = Counter(c.option for c in loud.clauses)
        for name in ROOTS:
            self.assertGreaterEqual(count[name], 2, name)
        self.assertGreaterEqual(count["none"], 1)
        for clause in loud.clauses:
            read = [c.path.trait.name for c in clause.conditions]
            if clause.option == "none":
                self.assertIn("loud", read)
                self.assertGreater(len(read), 1)
            else:
                self.assertIn(clause.option, read)

    def test_oddities(self):
        self.assertEqual([t.name for t in self.content.odd],
                         ["burial", "money", "guards"])
        self.assertGreaterEqual(len(self.content.oddities), 10)
        before = [o for _, o in self.content.oddities.values() if any(
            p.start == "prev" for p in walk.paths_of(o.conditions))]
        self.assertGreaterEqual(len(before), 3)

    def test_an_anchor(self):
        """One trait has two oddities for different options wherever one looks,
        so that no city can be without an anomaly."""
        anchors = [t.name for t in self.content.odd
                   if walk.is_anchor(self.content, t)]
        self.assertEqual(anchors, ["money"])
        # The test must see a gap: take away any one that the anchor needs.
        trait = self.content.trait("city", "money")
        for oddity in trait.oddities:
            if oddity.conditions[0].path.start == "prev":
                continue
            less = copy.copy(trait)
            less.oddities = [o for o in trait.oddities if o is not oddity]
            self.assertFalse(walk.is_anchor(self.content, less), oddity.id)

    def test_walk(self):
        """Something can happen in every combination, and no reason is always
        true."""
        for trait in self.derived:
            combinations = 0
            always = {c.id for c in trait.clauses}
            for values, draw in walk.draws(self.content, trait):
                combinations += 1
                self.assertIsNotNone(draw, (trait.name, values))
                always &= {f.clause.id for row in draw.rows
                           for f in row.fired}
                live = [r for r in draw.rows if r.weight > 0]
                self.assertGreaterEqual(len(live), 2,
                                        "%s: %s" % (trait.name, values))
            self.assertGreater(combinations, 1, trait.name)
            self.assertEqual(always, set(), trait.name)

    def test_walk_with_every_objection_loud(self):
        """The same when all that speaks against an option counts three times
        and nothing that speaks for one does."""
        walked = []
        for trait in self.derived:
            if all(c.weight > 0 for c in trait.clauses):
                continue    # that is the walk above
            walked.append(trait.name)
            for values, draw in walk.draws(self.content,
                                           walk.made_loud(self.content,
                                                          trait)):
                self.assertIsNotNone(draw, (trait.name, values))
        self.assertEqual(walked, ["kind"])

    def test_the_survey_makes_what_the_generator_makes(self):
        for seed in (0, 57, 199):
            self.assertEqual(self.histories[seed],
                             generate(seed, self.content))

    def test_shares_over_200_seeds(self):
        survey = self.survey
        self.assertEqual(survey.cities, 3000)
        for trait in self.traits:
            if trait.fixed or trait.chance:
                continue
            for option in trait.options:
                share = survey.percent(trait.name, option.id)
                low, high = 0, 60
                if trait.root:
                    low = 3
                elif trait.name == "kind":
                    low, high = 5, 45
                self.assertTrue(low <= share <= high, "%s %s: %.1f%%"
                                % (trait.name, option.id, share))
        # Loud roots and anomalies.
        for name in ROOTS:
            self.assertGreaterEqual(20 * survey.loud[name], survey.cities,
                                    name)
        self.assertLessEqual(100 * max(survey.pairs.values()),
                             15 * survey.cities)
        self.assertLess(100 * survey.same_loud, 15 * 14 * 200)
        self.assertEqual(sum(survey.oddities.values()), survey.cities)
        self.assertLessEqual(100 * max(survey.oddities.values()),
                             20 * survey.cities)
        self.assertLessEqual(100 * max(survey.odd_traits.values()),
                             50 * survey.cities)
        self.assertEqual(set(survey.oddities), set(self.content.oddities))
        single = sum(survey.single.values())
        self.assertLess(4 * single, sum(survey.draws.values()))

    def test_200_histories_check_and_tell_their_reasons(self):
        placeholders = {t.name for t in self.traits if t.stub or t.root}
        for seed, history in enumerate(self.histories):
            report = check(history, [], self.content)
            self.assertEqual(report.open + report.warnings, [], seed)
            text = chronicle(history, self.content)
            self.assertEqual(text.count(", layer "), 15)
            told = " ".join(text.split())
            stood = 0
            odd = [r for r in history.records if r.how == "anomaly"]
            self.assertEqual([r.city for r in odd], list(range(1, 16)))
            for record in odd:
                self.assertTrue(record.against)
                self.assertNotEqual(record.value, record.expected)
                for reason in record.against[:1] + record.why:
                    self.assertIn(self.text(reason), told)
            for record in history.records:
                if record.what == "thing" or record.how == "fixed":
                    continue
                if record.trait == "stood":
                    stood += 1
                    self.assertTrue(record.why, record.key)
                if (record.trait not in placeholders
                        and record.how != "anomaly"):
                    self.assertEqual(record.how, "derived", record.key)
                    if record.value != "none":
                        self.assertIn(self.text(record.why[0]), told)
            self.assertEqual(stood, 15)

    def text(self, reason):
        id_ = reason.split(" ")[0]
        return (self.content.clauses.get(id_)
                or self.content.oddities.get(id_))[1].text

    def test_dates(self):
        """City n starts between 0 and 60 years into a slot of 220."""
        history = generate(8, self.content)
        facts = {r.key: r.value for r in history.records}
        for city in range(1, 16):
            of = "city/%d/" % city
            late = int(facts[of + "late"])
            self.assertTrue(0 <= late <= 60)
            founded = int(facts[of + "founded"])
            self.assertEqual(founded, -3500 + 220 * (city - 1) + late)
            self.assertEqual(int(facts[of + "fell"]),
                             founded + int(facts[of + "stood"]))

    def test_facts_that_would_contradict_each_other(self):
        """Pairs that reading has found, and which must not come back."""
        impossible = [
            ({"openness": "closed"}, {"guards": "nobody"}),
            ({"openness": "wary", "ruler": "palace"}, {"guards": "nobody"}),
            ({"death": "feared"}, {"burial": "floor"}),
            ({"writing": "stone"}, {"archive": "house-jars"}),
            ({"writing": "clay"}, {"archive": "standing-stones"})]
        for seed, history in enumerate(self.histories):
            cities = {}
            for r in history.records:
                if r.of == "city/%d" % r.city:
                    cities.setdefault(r.city, {})[r.trait] = r.value
            for facts in cities.values():
                for first, second in impossible:
                    both = dict(first, **second)
                    self.assertFalse(all(facts.get(k) == v
                                         for k, v in both.items()),
                                     (seed, both))

    def test_reasons_that_would_contradict_each_other(self):
        """The same for pairs of reasons: no city may give both."""
        impossible = [(shut, through)
                      for shut in ("nothing-let-in", "nobody-knew-the-way")
                      for through in ("unsold-cedar", "marked-stop",
                                      "careful-tolls", "last-years-toll",
                                      "owed-from-last-time", "pedlars-talk")]
        # An oddity, and what may not stand under it as usual or elsewhere.
        impossible += [
            ("no-footprints", "summer-camps"),
            ("reed-cutters-boats", "summer-camps"),
            ("other-side-of-a-lid", "summer-camps"),
            ("ready-made", "summer-camps"),
            ("claim-to-a-field", "wet-ground"),
            ("no-ghost-over-furrow", "wet-ground"),
            ("empty-gate-boast", "last-years-toll"),
            ("washed-at-the-gate", "nothing-let-in"),
            ("whole-coffins", "clean-shafts"),
            ("dug-up-silver", "raiders-leavings"),
            ("no-cousins", "known-mothers"),
            ("other-peoples-sons", "sons-at-scales")]
        for first, second in impossible:
            self.assertTrue(self.text(first) and self.text(second))
        for seed, history in enumerate(self.histories):
            given = {}
            for r in history.records:
                if r.trait == "guards" and r.value == "nobody":
                    # Nobody sits at a gate that nobody keeps.
                    given.setdefault(r.city, []).append("no-guards")
                for reason in r.why + r.against:
                    given.setdefault(r.city, []).append(reason.split(" ")[0])
            for clauses in given.values():
                for first, second in impossible:
                    self.assertFalse(first in clauses and second in clauses,
                                     (seed, first, second))
                self.assertFalse("no-guards" in clauses
                                 and "last-years-toll" in clauses, seed)

    def test_claims_that_other_reasons_contradict(self):
        """These reasons stand beside others for the same fact, so they must
        not say again what the others deny."""
        for clause, word, other in (
                # no food, beside nets that came up full or a full granary
                ("not-worth-a-march", "feed", "years-of-nets"),
                # the nearest ground, beside graves a long walk off
                ("paid-by-hole", "first soft ground", "clean-shafts"),
                # guarded gates, beside gates that nobody kept
                ("easy-gate", "gate", "barking-dogs"),
                # timber and stone from far away, beside plenty of both
                ("nothing-let-in", "timber", "hooked-logs"),
                # a mound with nothing in it, beside sound coffins from it
                ("raiders-leavings", "little but", "whole-coffins"),
                # goods kept in, in a city that lives by sending them out
                ("only-counted", "walk out", "two-month-road"),
                # a fear of false scales, beside a weight that anyone could use
                ("only-counted", "scales", "weight-by-gate"),
                # a day on which people look, beside those who always do
                ("ready-made", "one day", "counted-bracelets"),
                ("ready-made", "neighbour", "let-again"),
                # no silver, in a city that may pay in it
                ("fed-from-offerings", "silver", "pair-of-scales"),
                # the raiders' hills, where the gatekeepers come from
                ("raiders-songs", "hills", "yearly-contract"),
                # what was usual, told as done where it was not
                ("round-the-neck", "hung", "every-seal-known"),
                ("kings-kitchen", "gave labourers a", "every-seal-known"),
                ("clerks-lumps", "owed", "only-counted"),
                ("crooked-path", "went out", "no-footprints"),
                ("kings-bread", "slept", "empty-gate-boast"),
                ("new-moon-lots", "gate was", "nobodys-sons"),
                # work that ends with a horn, beside threshing by lamplight
                ("temple-horn", "home", "chaff-and-lamps"),
                ("nothing-let-in", "stone", "block-on-sledge")):
            self.assertTrue(self.text(other))
            self.assertNotIn(word, self.text(clause))

    def test_names_are_not_reused(self):
        for seed in range(20):
            names = [r.value for r in generate(seed, self.content).records
                     if r.trait == "name"]
            self.assertEqual(len(set(names)), 15)

    def test_numbers_are_spelled_one_way(self):
        for record in generate(1, self.content).records:
            place = self.content.locate(record.key)
            if isinstance(place.trait, Trait) and place.trait.type == "int":
                self.assertTrue(is_number(record.value), record.key)

    def test_short_histories_are_the_start_of_long_ones(self):
        for seed in range(20):
            long = helpers.lines(generate(seed, self.content))
            short = helpers.lines(generate(seed, self.content, 6))
            self.assertEqual(short, long[:len(short)])
            self.assertTrue(long[len(short)].startswith('{"key":"city/7"'))

    def test_a_new_trait_changes_nothing_else(self):
        folder = helpers.Folder(self, copy_of=helpers.REAL)
        text = folder.read("30-derived.txt")
        folder.write("30-derived.txt", text + (
            "\ntrait:dummy:city:sym\nseen:look:Only a test.\n"
            "option:one:2\noption:two:2\n"
            "clause:dummy-one:one:4\nif:water:!=:wells\n"
            "text:This sentence is here only so that the test can run.\n"
            "clause:dummy-two:two:4\nif:ruler:!=:temple\n"
            "text:This one is here for the very same reason as that.\n"
            "clause:dummy-three:one:4\nif:water:=:wells\n"
            "text:A third is needed so that no city is left out.\n"))
        content = folder.load()
        for seed in range(20):
            more = [r for r in generate(seed, content).records]
            rest = [rawfile.write_record(r) for r in more
                    if r.trait != "dummy"]
            self.assertEqual(len(more) - len(rest), 15)
            self.assertEqual(rest, helpers.lines(generate(seed, self.content)))


if __name__ == "__main__":
    unittest.main()
