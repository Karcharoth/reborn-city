"""The real content: what must hold for every city it can make.

This goes through 200 seeds, and test_many.py through 1,000. After a change to
the content, also run by hand

    python3 -m histgen.tests.survey 1000
    python3 -m histgen.tests.survey --check 1000

which take some minutes each.
"""
import copy
import unittest
from collections import Counter

from histgen import rawfile
from histgen.check import check
from histgen.chronicle import chronicle, seen
from histgen.content import Trait
from histgen.generate import generate
from histgen.model import is_number
from histgen.names import goes_untold, is_about_names, state_of
from histgen.tests import helpers, walk
from histgen.tests.survey import (
    Survey, by_city, facts_of, line_up, one_heart, ranges, side_by_side, told)

ROOTS = ["water", "livelihood", "ruler", "openness", "death", "writing",
         "wealth", "arms"]
DERIVED = ["settlers", "size", "loud", "heart", "old-heart", "turned-to",
           "lesson", "burial", "walls", "guards", "archive", "craft",
           "streets", "insider", "shades", "steps", "court", "wares",
           "boats", "dole", "flock", "turns", "tomb-rule", "prize",
           "money"]
# The same of a city's name and of its tongue, which test_names.py looks into.
NAMING = ["named-for", "epithet", "speech", "stock"]
ODD = ["heart", "old-heart", "burial", "guards", "streets", "insider",
       "shades", "money"]
# The one question that is asked only about each heart.
PRIVATE = {"tower": "steps", "palace": "court", "market": "wares",
           "landing": "boats", "granary": "dole", "fold": "flock",
           "well": "turns", "tombs": "tomb-rule"}
SIZES = ["village", "town", "city", "great"]
FALLS = ["flood", "fire", "famine", "invasion", "plague"]
# What is done because of each fall. The first of each pair also makes the same
# fall less likely.
LESSONS = {"flood": ["platforms", "roof-boats"],
           "fire": ["corner-jars", "cold-hearths"],
           "famine": ["sealed-store", "counted-mouths"],
           "invasion": ["inner-wall", "left-spears"],
           "plague": ["washing-gate", "daubed-doors"]}
# Every sentence that claims to remember the old city, so that newcomers, who
# never knew it, may not tell it. What lies in the ground is there for anyone.
MEMORIES = [
    "only-wet", "ash-cooled", "names-called-there", "left-the-ground",
    "buying-for-years", "smoke-from-there", "last-hearth-out", "marked-stop",
    "what-hands-knew", "grandfathers-plot", "fat-priests", "prayers-failed",
    "king-ran", "lenders-bread", "owed-at-the-same-door", "raiders-songs",
    "still-armed", "open-mouths", "near-their-own", "same-centre",
    "same-tombs", "same-quay", "same-hall", "in-sight-of-them",
    "king-came-to-them",
    "piece-in-a-chest", "helping-themselves", "half-remembered",
    "waited-for-bread", "forty-men-to-take", "grandfathers-built-it",
    "way-their-parents-went", "slept-on-top", "washed-at-the-gate",
    "other-peoples-sons", "old-debts", "donkeys-knew-the-way",
    "wintered-side-by-side", "came-for-dried-fish", "which-were-sweet",
    "asked-for-by-name", "grain-stays-at-home", "same-well",
    "kept-the-makers", "brought-some-with-him", "more-than-they-said",
    "out-and-in-again", "grandmothers-songs", "married-each-other",
    "selling-onions", "laughed-at-numbers", "said-nearly-right",
    "only-its-curses", "read-what-was-owed", "understood-the-insults",
    "called-home", "still-going-to", "name-on-the-loot",
    "under-the-stumps"]


def _checked(seeds):
    """(faults and warnings, chronicle) of each of these seeds."""
    content, found = helpers.real_content(), []
    for seed in range(*seeds):
        history = generate(seed, content)
        report = check(history, [], content)
        found.append((report.open + report.warnings,
                      chronicle(history, content)))
    return found


class RealContent(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.content = helpers.real_content()
        cls.survey = Survey(cls.content, range(200), keep=True)
        cls.histories = cls.survey.kept
        cls.traits = [t for thing in cls.content.things.values()
                      for t in thing.traits]
        cls.cities = [{city: facts_of(records) for city, records
                       in by_city(history).items() if city}
                      for history in cls.histories]
        cls.derived = [t for t in cls.traits
                       if not (t.free or t.fixed)]

    def test_roots_come_first_in_the_design_order(self):
        roots = [t for t in self.traits if t.root]
        self.assertEqual([t.name for t in roots], ROOTS)
        for trait in roots:
            self.assertTrue(3 <= len(trait.options) <= 5, trait.name)

    def test_derived_facts(self):
        names = [t.name for t in self.derived if not t.stub]
        self.assertEqual(names, DERIVED + NAMING)
        for trait in self.derived:
            for option in trait.options:
                self.assertTrue(any(c.option == option.id and c.weight > 0
                                    for c in trait.clauses),
                                "%s: %s" % (trait.name, option.id))

    def test_archive_needs_writing_and_more_than_a_village(self):
        for size, writing, there in (("town", "clay", True),
                                     ("town", "none", False),
                                     ("village", "clay", False)):
            history = generate(3, self.content, 2, {
                "city/2/size": size, "city/2/writing": writing})
            self.assertEqual("city/2/archive" in [
                r.key for r in history.records], there, (size, writing))

    def test_falls(self):
        self.assertEqual([o.id for o in self.content.trait(
            "fall", "kind").options], FALLS)

    def test_placeholders_are_marked(self):
        marked = {t.name for t in self.traits if t.stub}
        self.assertEqual(marked, {"late", "founded", "domain", "stood",
                                  "kind", "fell"})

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
            if trait.name == "late":
                continue    # this is told in the heading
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
            if oddity.conditions[0].path.trait.name != "openness":
                continue    # one that comes on top of those
            less = copy.copy(trait)
            less.oddities = [o for o in trait.oddities if o is not oddity]
            self.assertFalse(walk.is_anchor(self.content, less), oddity.id)

    def tally(self, trait):
        """walk.tally(), or the same by hand where that cannot be used."""
        if not (trait.repeats or any(c.sure for c in trait.clauses)):
            return walk.tally(self.content, trait)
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
            if trait.name != "speech":
                # Newcomers always bring a tongue of their own, and those who
                # came back always speak the old one: that is meant.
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
        self.assertEqual(walked, ["burial", "walls", "guards", "craft",
                                  "streets", "boats", "prize", "kind"])

    def test_every_root_has_something_left(self):
        for trait in self.traits:
            if trait.root:
                found = walk.tally(self.content, trait)
                self.assertEqual(found.none, 0, (trait.name, found.example))

    def test_minor_facts(self):
        """The rest are main facts, and need three ways to be noticed."""
        self.assertEqual([t.name for t in self.traits if t.minor],
                         ["loud", "turned-to", "archive"]
                         + list(PRIVATE.values())
                         + ["epithet", "law", "law2"])

    def test_the_survey_makes_what_the_generator_makes(self):
        for seed in (0, 57, 199):
            self.assertEqual(self.histories[seed],
                             generate(seed, self.content))

    def test_shares_over_200_seeds(self):
        survey = self.survey
        self.assertEqual(survey.cities, 3000)
        for trait in self.traits:
            if trait.fixed or trait.chance or trait.coined:
                continue
            for option in trait.options:
                share = survey.percent(trait.name, option.id)
                low, high = 0, 60
                if trait.name in ("craft", "streets", "insider", "shades"):
                    low, high = 5, 45
                if trait.name == "prize":
                    low, high = 5, 30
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
                             10 * survey.cities)
        self.assertLessEqual(100 * max(survey.odd_traits.values()),
                             30 * survey.cities)
        self.assertEqual(set(survey.oddities), set(self.content.oddities))
        single = sum(survey.single.values())
        self.assertLess(4 * single, sum(survey.draws.values()))

    def test_the_line_up(self):
        """Three candidates that are one city can only be guessed at; three
        real ones can be told apart by what was built on them."""
        cities = [by_city(history) for history in self.histories[:40]]
        won, tried = line_up(self.content, [cities[0]] * 3)
        self.assertEqual(tried, 3 * 6)
        self.assertEqual(won, 6 * 6)        # counted in sixths
        won, tried = line_up(self.content, cities)
        self.assertGreater(2 * won, 6 * tried)

    def test_reasons_told(self):
        """The survey counts those that the chronicle tells."""
        for history in self.histories[:20]:
            text = " ".join(chronicle(history, self.content).split())
            count = Counter(told(history.records, state_of(
                history, self.content)))
            for id_ in list(self.content.clauses) + list(
                    self.content.oddities):
                self.assertEqual(text.count(self.text(id_)), count[id_], id_)

    def test_one_heart(self):
        cities = [[{"heart": h} for h in hearts] for hearts in (
            "aaaaaabcd", "aaaaabbbb", "abababababab")]
        self.assertEqual(one_heart(cities), 2)
        self.assertEqual(one_heart(cities, 5), 3)

    def test_who_settled(self):
        """Conquerors come only after a sack, and not for a village."""
        count = Counter()
        for cities in self.cities:
            self.assertNotIn("settlers", cities[1])
            for n in range(2, 16):
                who, before = cities[n]["settlers"], cities[n - 1]
                count[who] += 1
                if who == "conquerors":
                    self.assertEqual(before["kind"], "invasion")
                    self.assertNotEqual(before["size"], "village")
        total = sum(count.values())
        for who, low in (("returned", 5), ("neighbours", 5),
                         ("newcomers", 5), ("conquerors", 4)):
            self.assertTrue(low * total <= 100 * count[who] <= 45 * total,
                            (who, count[who], total))

    def test_newcomers_remember_nothing(self):
        for id_ in MEMORIES:
            self.assertTrue(self.text(id_))
        for id_ in [c.id for c in self.content.trait("city",
                                                     "lesson").clauses]:
            self.assertNotIn(id_, MEMORIES)     # there is no such trait here
        told = Counter()
        for history in self.histories:
            facts = {r.key: r.value for r in history.records}
            for r in history.records:
                new = facts.get("city/%d/settlers" % r.city) == "newcomers"
                if new:
                    self.assertNotEqual(r.trait, "lesson")
                for reason in r.why + r.against:
                    id_ = reason.split(" ")[0]
                    if id_ in MEMORIES:
                        told[id_] += 1
                        self.assertFalse(new, (history.seed, r.key, id_))
        self.assertEqual(set(told), set(MEMORIES))

    def test_sizes(self):
        steps = {None: ["village"], "village": ["village", "town"],
                 "town": ["town", "city"], "city": SIZES[1:],
                 "great": SIZES[1:]}
        count = Counter()
        for cities in self.cities:
            for n in range(1, 16):
                size = cities[n]["size"]
                self.assertIn(size, steps[cities[n - 1]["size"]
                                          if n > 1 else None])
                if n > 3:
                    count[size] += 1
        for size in SIZES[1:]:
            self.assertTrue(12 * 2400 <= 100 * count[size] <= 50 * 2400,
                            (size, count[size]))

    def test_hearts(self):
        count, alike, kept = Counter(), 0, Counter()
        for cities in self.cities:
            for n in range(1, 16):
                heart = cities[n]["heart"]
                count[heart] += 1
                if n > 1 and heart == cities[n - 1]["heart"]:
                    alike += 1
                    kept[cities[n]["old-heart"]] += 1
        for option in self.content.trait("city", "heart").options:
            self.assertTrue(5 * 3000 <= 100 * count[option.id] <= 25 * 3000,
                            (option.id, count[option.id]))
        self.assertLess(100 * alike, 25 * 2800)
        self.assertGreaterEqual(100 * kept["kept"], 40 * alike)

    def test_old_hearts(self):
        """Nothing is turned into what it was already."""
        same = {"fold": "pen", "market": "stalls", "granary": "threshing",
                "tombs": "graves"}
        for cities in self.cities:
            self.assertNotIn("old-heart", cities[1])
            for n in range(2, 16):
                self.assertEqual(cities[n]["old-heart"] == "turned",
                                 "turned-to" in cities[n])
                self.assertNotEqual(same.get(cities[n - 1]["heart"]),
                                    cities[n].get("turned-to", ""))

    def test_lessons(self):
        """They fit the last fall, and those that work are worth having."""
        again = Counter()
        for cities in self.cities:
            self.assertNotIn("lesson", cities[1])
            for n in range(2, 16):
                last, city = cities[n - 1]["kind"], cities[n]
                self.assertEqual(city["settlers"] == "newcomers",
                                 "lesson" not in city)
                if "lesson" in city:
                    self.assertIn(city["lesson"], LESSONS[last])
                who = ("new" if "lesson" not in city else
                       city["lesson"] == LESSONS[last][0])
                again[who] += 1
                again[who, "same"] += city["kind"] == last
        # new / its cities >= 1.8 * working / its cities
        self.assertGreaterEqual(
            10 * again["new", "same"] * again[True],
            18 * again[True, "same"] * again["new"])

    def test_which_questions_a_city_answers(self):
        for cities in self.cities:
            for facts in cities.values():
                more = facts["size"] != "village"
                self.assertEqual("craft" in facts, more)
                self.assertEqual("streets" in facts, more)
                self.assertEqual("prize" in facts, more)
                self.assertEqual("burial" in facts, facts["heart"] != "tombs")
                self.assertEqual("insider" in facts,
                                 facts["openness"] != "open")
                self.assertIn("shades", facts)
                self.assertEqual([n for n in PRIVATE.values() if n in facts],
                                 [PRIVATE[facts["heart"]]])

    def test_oddities_seldom_come_twice_in_a_history(self):
        repeats = 0
        for history in self.histories:
            odd = [r.why[0].split(" ")[0] for r in history.records
                   if r.how == "anomaly"]
            repeats += len(odd) - len(set(odd))
        self.assertLessEqual(repeats, 200)

    def test_what_can_be_seen_gives_no_reason(self):
        """Nor a name, a tongue, a date, what is loud or any placeholder but
        the fall."""
        reasons = [c.text for _, c in list(self.content.clauses.values())
                   + list(self.content.oddities.values())]
        reasons += [u.text for t in self.content.odd for u in t.usual]
        hidden = [o.text for kind, name in (
            ("city", "stood"), ("god", "domain"), ("tongue", "speech"),
            ("tongue", "stock"), ("tongue", "law"), ("city", "named-for"),
            ("city", "epithet"))
            for o in self.content.trait(kind, name).options]
        hidden += [line for t in self.traits if t.name in NAMING + [
            "law", "law2", "name"] for _, line in t.seen]
        for history in self.histories:
            text = " ".join(seen(history, self.content).split())
            names = [r.value for r in history.records if r.trait == "name"]
            self.assertEqual(len(names), 15)
            for sentence in reasons + hidden + names:
                self.assertNotIn(sentence, text)

    # A word for each kind of heart that a line has to use to name the place.
    PLACES = {"tower": "tower", "palace": "palace", "market": "market",
              "landing": "quay", "granary": "granary", "fold": "pens",
              "well": "well", "tombs": "tombs"}

    def test_the_line_of_the_prize_says_where_it_lies(self):
        """In one sentence with the prize, and it names no other heart."""
        hearts = self.content.trait("city", "heart").options
        prizes = self.content.trait("city", "prize").options
        self.assertEqual([h.id for h in hearts], list(self.PLACES))
        due = {}
        for heart in hearts:
            self.assertRegex(heart.inside, "^[A-Z].*[a-z],$")
            words = heart.inside.strip(",").split(" ")
            self.assertEqual([h for h, word in self.PLACES.items()
                              if word in words or word + "'s" in words],
                             [heart.id])
            for prize in prizes:
                self.assertRegex(prize.seen, r"^[a-z][^.]*\.$")
                self.assertNotIn(" there ", prize.seen)
                due[heart.id, prize.id] = heart.inside + " " + prize.seen
        found = set()
        for seed, history in enumerate(self.histories):
            shown = " ".join(seen(history, self.content).split()).split(
                "City ")[1:]
            for city, facts in self.cities[seed].items():
                pair = facts["heart"], facts.get("prize")
                found.add(pair)
                self.assertEqual([p for p, line in due.items()
                                  if line in shown[city - 1]],
                                 [pair] if pair[1] else [], (seed, city))
        self.assertLessEqual({(heart, "grain") for heart in self.PLACES},
                             found)

    def test_what_is_seen_fits_all_that_it_can_meet(self):
        """Words that some reason or another line for the same city denies."""
        def option(trait, id_):
            return self.content.trait("city", trait).option_for(id_)

        for line, word in (
                # goods that the best corner of the market holds
                (option("heart", "market").inside, "middle"),
                # a sealed store, shut for years, whose grain nobody sows
                (option("prize", "grain").seen, "seed"),
                # bits, bells and buckles
                (option("prize", "bronze").seen, "blade"),
                # cities so large that people have to ask the way
                (option("streets", "emptied").seen, "wall")):
            self.assertTrue(line)
            self.assertNotIn(word, line)

    def test_what_became_of_the_old_heart_says_what_it_speaks_of(self):
        for option in self.content.trait("city", "old-heart").options:
            self.assertTrue(option.seen.startswith(
                "That is the old city's heart"), option.id)

    def test_what_is_the_same_underfoot(self):
        """A line that says so is there if, and only if, a city has what the
        city before it had."""
        lines = {(t.name, o.id): t.same_for(o.id) for t in self.traits
                 if t.type == "sym" for o in t.options if t.same_for(o.id)}
        self.assertEqual({name for name, _ in lines},
                         {"livelihood", "burial", "craft", "money"})
        self.assertNotIn(("burial", "water"), lines)
        found = Counter()
        for seed, history in enumerate(self.histories):
            shown = " ".join(seen(history, self.content).split()).split(
                "City ")[1:]
            self.assertEqual(len(shown), 15)
            for city, facts in self.cities[seed].items():
                before = self.cities[seed].get(city - 1, {})
                due = {lines[item] for item in facts.items() if item in lines
                       and before.get(item[0]) == item[1]}
                found.update(due)
                for line in set(lines.values()):
                    self.assertEqual(shown[city - 1].count(line),
                                     line in due, (seed, city, line))
        self.assertEqual(set(found), set(lines.values()))

    def test_200_histories_check_and_tell_their_reasons(self):
        placeholders = {t.name for t in self.traits if t.stub or t.free}
        seeds = len(self.histories)
        found = [each for part in side_by_side(_checked, ranges(seeds, 4))
                 for each in part]
        self.assertEqual(len(found), 200)
        for seed, history in enumerate(self.histories):
            state = state_of(history, self.content)
            faults, text = found[seed]
            self.assertEqual(faults, [], seed)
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
                    if (record.trait != "loud" or record.value != "none") and (
                            not is_about_names(record)
                            or not goes_untold(state, record)):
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
            ({"writing": "clay"}, {"archive": "standing-stones"}),
            ({"water": "wells"}, {"livelihood": "fishing"}),
            ({"water": "wells"}, {"burial": "water"}),
            ({"water": "wells"}, {"heart": "landing"}),
            ({"water": "wells"}, {"kind": "flood"}),
            ({"death": "ignored"}, {"heart": "tombs"}),
            ({"lesson": "left-spears"}, {"guards": "nobody"}),
            ({"lesson": "washing-gate"}, {"guards": "nobody"}),
            ({"size": "village"}, {"ruler": "palace"}),
            ({"size": "village"}, {"ruler": "merchants"}),
            ({"size": "village"}, {"wealth": "rich"}),
            ({"size": "village"}, {"heart": "tower"}),
            ({"size": "village"}, {"heart": "palace"}),
            ({"size": "village"}, {"heart": "market"}),
            ({"size": "village"}, {"heart": "tombs"}),
            ({"craft": "boats"}, {"water": "wells"}),
            ({"craft": "boats"}, {"boats": "hide-floats"}),
            ({"craft": "bronze"}, {"wealth": "poor"}),
            ({"streets": "curfew"}, {"guards": "nobody"}),
            ({"streets": "all-hours"}, {"lesson": "cold-hearths"}),
            ({"streets": "emptied"}, {"heart": "market"}),
            ({"shades": "drowned"}, {"water": "wells"}),
            ({"heart": "well"}, {"water": "river"}),
            ({"heart": "well"}, {"water": "canal"}),
            ({"heart": "well"}, {"water": "marsh"}),
            ({"walls": "stone"}, {"water": "marsh"}),
            ({"walls": "reed"}, {"size": "great"}),
            ({"prize": "silver"}, {"wealth": "poor"})]
        for livelihood in ("barley", "herds", "fishing"):
            impossible.append(({"livelihood": livelihood, "wealth": "poor",
                                "openness": "closed"}, {"craft": "dyes"}))
        for ruler in ("temple", "elders", "merchants"):
            for fact in ({"heart": "palace"}, {"guards": "spearmen"}):
                impossible.append(({"ruler": ruler}, fact))
        for seed in range(200):
            for facts in self.cities[seed].values():
                for first, second in impossible:
                    both = dict(first, **second)
                    self.assertFalse(all(facts.get(k) == v
                                         for k, v in both.items()),
                                     (seed, both))

    def test_what_only_an_anomaly_may_give(self):
        """Facts that need a reason of their own: a town where a crowd hides
        people without a market, and figures of dead who get little thought."""
        found = Counter()
        for seed, history in enumerate(self.histories):
            for city, records in by_city(history).items():
                facts = facts_of(records)
                for name, there in (
                        ("streets", facts.get("size") == "town"
                         and facts["heart"] != "market"
                         and facts["streets"] == "packed"),
                        ("shades", facts.get("death") == "ignored"
                         and facts["shades"] == "images")):
                    if there:
                        found[name] += 1
                        self.assertEqual(
                            [r.how for r in records if r.trait == name],
                            ["anomaly"], (seed, city))
        self.assertEqual(len(found), 2)

    def test_a_lesson_that_failed_is_seldom_tried_again(self):
        """If the old city had one and still fell to that very thing, the next
        one mostly takes the other of the pair."""
        failed = again = 0
        for cities in self.cities:
            for n in range(3, 16):
                before, city = cities[n - 1], cities[n]
                if ("lesson" in city and before.get("lesson")
                        in LESSONS[before["kind"]]):
                    failed += 1
                    again += city["lesson"] == before["lesson"]
        self.assertGreater(failed, 100)
        self.assertLess(3 * again, failed)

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
            ("ready-made", "summer-camps"),
            ("claim-to-a-field", "wet-ground"),
            ("no-ghost-over-furrow", "wet-ground"),
            ("empty-gate-boast", "last-years-toll"),
            ("washed-at-the-gate", "nothing-let-in"),
            ("whole-coffins", "clean-shafts"),
            ("dug-up-silver", "raiders-leavings"),
            ("no-cousins", "known-mothers"),
            ("other-peoples-sons", "sons-at-scales"),
            ("feast-every-day", "summer-camps"),
            ("behind-one-door", "hooks-first")]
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
            self.assertEqual(rest, helpers.lines(generate(seed, self.content)))


if __name__ == "__main__":
    unittest.main()
