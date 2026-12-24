"""The real content: what its declarations must hold.

What must hold for the histories made with it is in test_histories.py.
"""
import copy
import unittest
from collections import Counter

from histgen import rawfile, years
from histgen.content import Trait
from histgen.generate import generate
from histgen.model import is_number
from histgen.tests import helpers, walk

ROOTS = ["water", "livelihood", "ruler", "openness", "death", "writing",
         "wealth", "arms"]
DERIVED = ["settlers", "empty", "size", "loud", "heart", "old-heart",
           "turned-to", "lesson", "metal", "signs", "learned", "chase",
           "burial", "walls", "guards", "archive", "craft", "streets",
           "insider", "shades", "steps", "court", "wares", "boats", "dole",
           "flock", "turns", "tomb-rule", "prize", "money"]
# The same of a city's name and of its tongue, which test_names.py looks into.
NAMING = ["named-for", "epithet", "speech", "stock"]
ODD = ["heart", "old-heart", "burial", "guards", "streets", "insider",
       "shades", "money"]
# The one question that is asked only about each heart.
PRIVATE = {"tower": "steps", "palace": "court", "market": "wares",
           "landing": "boats", "granary": "dole", "fold": "flock",
           "well": "turns", "tombs": "tomb-rule"}
# What one other fact often decides alone, as it is meant to: newcomers always
# bring a tongue of their own, and only they come after ages. In most ages
# there is one best metal, one way to write on clay, and nothing or one thing
# that a man can drive. Signs are mostly learned as they were in the city
# before, the villages always carry the custom on, and what the custom means
# often follows from who came.
SETTLED_BY_ONE = ("speech", "empty", "metal", "signs", "chase", "learned",
                  "custom", "meaning")
# What the roots never come to, so that nothing need follow from it. (That they
# never do is a test in test_histories.py: nothing comes before its age.)
# A thing that was broken is not met again.
CANNOT_BE = [{"age": "early", "writing": writing}
             for writing in ("clay", "stone", "ink")] + [
                 {"find>use": "broken"}]
FALLS = ["flood", "fire", "famine", "invasion", "plague"]


class RealContent(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.content = helpers.real_content()
        cls.traits = [t for thing in cls.content.things.values()
                      for t in thing.traits]
        cls.derived = [t for t in cls.traits
                       if not (t.free or t.fixed)]

    def test_roots_come_first_in_the_design_order(self):
        roots = [t for t in self.traits if t.root]
        self.assertEqual([t.name for t in roots], ROOTS)
        for trait in roots:
            self.assertTrue(3 <= len(trait.options) <= 5, trait.name)

    def test_derived_facts(self):
        names = [t.name for t in self.derived if not t.stub]
        self.assertEqual(names, DERIVED + NAMING[:2] + ["stood"]
                         + ["custom", "meaning"] + NAMING[2:]
                         + ["deed", "use"])
        for trait in self.derived:
            for option in trait.options:
                self.assertTrue(any(c.option == option.id and c.weight > 0
                                    for c in trait.clauses),
                                "%s: %s" % (trait.name, option.id))

    def test_archive_needs_writing_and_more_than_a_village(self):
        for size, writing, there in (("town", "clay", True),
                                     ("town", "none", False),
                                     ("village", "clay", False)):
            # Writing comes as soon as it can, and the first city falls late.
            history = generate(9, self.content, 2, {
                "world/signs": "-3360",
                "city/2/size": size, "city/2/writing": writing})
            self.assertEqual("city/2/archive" in [
                r.key for r in history.records], there, (size, writing))

    def test_falls(self):
        self.assertEqual([o.id for o in self.content.trait(
            "fall", "kind").options], FALLS)

    def test_worse_metal_than_the_age_has_needs_a_reason(self):
        """An age alone gives only the best that it has, or the first copper
        and the flint beside it."""
        best = {"early": 1, "signs": 1, "bronze": 2, "horses": 2, "iron": 3,
                "letters": 3, "coin": 3}
        metal = self.content.trait("city", "metal")
        order = [option.id for option in metal.options]
        self.assertEqual(order, ["stone", "copper", "bronze", "iron"])
        worse = 0
        for clause in metal.clauses:
            asked = {c.path.text: c.literal for c in clause.conditions}
            place = order.index(clause.option)
            self.assertLessEqual(place, best[asked["age"]], clause.id)
            if place < best[asked["age"]]:
                worse += 1
                self.assertGreater(len(asked), 1, clause.id)
            if clause.id in ("iron-was-worse", "trusted-bronze"):
                self.assertEqual(asked["prev>metal"], "iron")   # with '!='
        self.assertGreaterEqual(worse, 10)

    def test_placeholders_are_marked(self):
        marked = {t.name for t in self.traits if t.stub}
        self.assertEqual(marked, {"domain", "kind"})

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
            if trait.kind == "world":
                continue    # when bronze came is no city's business
            for option in trait.options:
                if trait is not self.content.loud:
                    # What is cut into a thing is told as part of the thing.
                    self.assertTrue(option.text
                                    or trait.fixed and option.called,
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
        self.assertEqual([t.name for t in self.content.odd], ODD)
        for trait in self.content.odd:
            self.assertGreaterEqual(len(trait.oddities), 3, trait.name)
        # Those about daily life have four, and some rest on derived facts.
        resting = 0
        for name in ("streets", "insider", "shades"):
            oddities = self.content.trait("city", name).oddities
            self.assertGreaterEqual(len(oddities), 4, name)
            resting += sum(any(
                p.start != "prev" and p.trait.name in DERIVED
                for p in walk.paths_of(o.conditions)) for o in oddities)
        self.assertGreaterEqual(resting, 2)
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
            if (len(oddity.conditions) > 1
                    or oddity.conditions[0].path.trait.name != "openness"):
                continue    # one that comes on top of those
            less = copy.copy(trait)
            less.oddities = [o for o in trait.oddities if o is not oddity]
            self.assertFalse(walk.is_anchor(self.content, less), oddity.id)

    def tally(self, trait):
        """walk.tally(), or the same by hand where that cannot be used."""
        if not any(c.sure for c in trait.clauses):
            return walk.tally(self.content, trait, CANNOT_BE)
        found = walk.Tally(0, 0, 0, None, {c.id for c in trait.clauses})
        for values, draw in walk.draws(self.content, trait):
            found.combinations += 1
            if draw is None:
                found.none, found.example = found.none + 1, values
                continue
            found.always &= {f.clause.id for row in draw.rows
                             for f in row.fired}
            found.single += sum(1 for r in draw.rows if r.weight > 0) == 1
        return found

    def test_walk(self):
        """Something can happen in every combination, mostly more than one
        thing, and no reason is always true."""
        for trait in self.derived:
            if trait.name == "stock":
                continue    # it reads on through a reference: test_names.py
            found = self.tally(trait)
            self.assertEqual(found.none, 0, (trait.name, found.example))
            self.assertGreater(found.combinations, 1, trait.name)
            if trait.name not in SETTLED_BY_ONE:
                self.assertLess(5 * found.single, found.combinations,
                                trait.name)
            self.assertEqual(found.always, set(), trait.name)

    def test_walk_with_every_objection_loud(self):
        """The same when all that speaks against an option counts three times
        and nothing that speaks for one does."""
        walked = []
        for trait in self.derived:
            if (all(c.weight > 0 for c in trait.clauses)
                    or trait.name == "stock"):
                continue    # that is the walk above
            walked.append(trait.name)
            found = self.tally(walk.made_loud(self.content, trait))
            self.assertEqual(found.none, 0, (trait.name, found.example))
        self.assertEqual(walked, [
            "lesson", "burial", "walls", "guards", "craft", "streets",
            "boats", "prize", "money", "speech", "deed", "kind", "use"])

    def test_every_root_has_something_left(self):
        for trait in self.traits:
            if trait.root:
                found = self.tally(trait)
                self.assertEqual(found.none, 0, (trait.name, found.example))

    def test_minor_facts(self):
        """The rest are main facts, and need three ways to be noticed."""
        self.assertEqual([t.name for t in self.traits if t.minor],
                         ["first-year"] + list(years.AGES)
                         + ["loud", "turned-to", "learned", "archive"]
                         + list(PRIVATE.values())
                         + ["epithet", "law", "law2", "name"])

    def test_what_is_seen_fits_all_that_it_can_meet(self):
        """Words that some reason or another line for the same city denies."""
        def option(trait, id_):
            return self.content.trait("city", trait).option_for(id_)

        for line, word in (
                # goods that the best corner of the market holds
                (option("heart", "market").inside, "middle"),
                # a sealed store, shut for years, whose grain nobody sows
                (option("prize", "grain").seen, "seed"),
                # cities so large that people have to ask the way
                (option("streets", "emptied").seen, "wall")):
            self.assertTrue(line)
            self.assertNotIn(word, line)

    def test_what_became_of_the_old_heart_says_what_it_speaks_of(self):
        for option in self.content.trait("city", "old-heart").options:
            self.assertTrue(option.seen.startswith(
                "That is the old city's heart"), option.id)

    def text(self, reason):
        id_ = reason.split(" ")[0]
        return (self.content.clauses.get(id_)
                or self.content.oddities.get(id_))[1].text

    def test_claims_that_other_reasons_contradict(self):
        """These reasons stand beside others for the same fact, so they must
        not say again what the others deny."""
        for clause, word, other in (
                # that nobody was left to ask, beside a reason that says so
                ("months-behind-them", "nobody", "nobody-to-ask"),
                # no food, beside nets that came up full or a full granary
                ("somebody-richer", "feed", "years-of-nets"),
                # the nearest ground, beside graves a long walk off
                ("paid-by-hole", "first soft ground", "clean-shafts"),
                # guarded gates, beside gates that nobody kept
                ("easy-gate", "gate", "barked-at-everyone"),
                # timber and stone from far away, beside plenty of both
                ("gate-mostly-shut", "timber", "hooked-logs"),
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
                # out in the dark, beside a curfew
                ("hauled-up", "night", "abroad-at-night"),
                # those who were out, where the streets were packed instead
                ("whoever-holds-a-sickle", "was out", "looked-at-the-seals"),
                # a crowd at the well, beside an hour there for each family
                ("full-jar-is-heavy", "queue", "few-enough-families"),
                # no other way to remember, beside those who forget nothing
                ("which-was-which", "only", "known-by-heart"),
                # nobody at home at night, beside those who lie awake there
                ("whose-dead-they-were", "home", "seldom-disappointed"),
                # what was usual, told as done where it was not
                ("grandfathers-street", "marked out", "dry-as-an-oven"),
                ("moved-up", "came apart", "dry-as-an-oven"),
                # a gate for the dead, whose tombs are in the middle
                ("gate-of-the-dead", "left by", "from-its-own-door"),
                # savings, beside those who had none
                ("more-than-they-said", "more", "eaten-tonight"),
                # the same words twice
                ("smith-in-every-lane", "very grown man", "own-spear"),
                # no new bronze, beside a smith in every lane
                ("bent-hooks", "New", "smith-in-every-lane"),
                ("gate-mostly-shut", "stone", "block-on-sledge")):
            self.assertTrue(self.text(other))
            self.assertNotIn(word, self.text(clause))

    def test_numbers_are_spelled_one_way(self):
        for record in generate(1, self.content).records:
            place = self.content.locate(record.key)
            if isinstance(place.trait, Trait) and place.trait.type == "int":
                self.assertTrue(is_number(record.value), record.key)

    def test_short_histories_are_the_start_of_long_ones(self):
        for seed in range(20):
            long = helpers.lines(helpers.history(self.content, seed))
            short = helpers.lines(generate(seed, self.content, 6))
            self.assertEqual(short, long[:len(short)])
            self.assertTrue(long[len(short)].startswith('{"key":"city/7"'))

    def test_a_new_trait_changes_nothing_else(self):
        folder = helpers.Folder(self, copy_of=helpers.REAL)
        text = folder.read("30-derived.txt")
        folder.write("30-derived.txt", text + (
            "\ntrait:dummy:city:sym\nminor:yes\nseen:look:Only a test.\n"
            "seen:play:Padding.\n"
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
            self.assertEqual(rest, helpers.lines(
                helpers.history(self.content, seed)))


if __name__ == "__main__":
    unittest.main()
