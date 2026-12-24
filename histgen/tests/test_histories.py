"""The real content: what must hold for every city it can make.

One class goes through 200 seeds. The other has the shares that 200 are too
few to judge, and counts them over 1,000. After a change to the content, also
run by hand

    python3 -m histgen.tests.survey 1000
    python3 -m histgen.tests.survey --check 1000

which take some minutes each.
"""
import re
import unittest
from collections import Counter

from histgen.check import check
from histgen.chronicle import chronicle, is_told, seen
from histgen.generate import generate
from histgen.model import split_reason
from histgen.names import RULER, goes_untold, is_about_names, state_of
from histgen.tests import helpers, thing_marks, time_marks
from histgen.tests.survey import (
    CHAIN, Survey, by_city, descent_counts, facts_of, line_up, one_heart,
    side_by_side, thing_counts, told)
from histgen.tests.test_data import NAMING, PRIVATE, ROOTS

SEEDS = 200
MANY = 1000
# The parts, each for a process of its own. A seed of the first 200 takes three
# times as long as another.
PARTS = ((0, 115), (115, 293), (293, 647), (647, MANY))
SIZES = ["village", "town", "city", "great"]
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
    "only-wet", "bounds-of-each-plot", "names-called-there", "left-the-ground",
    "cheese-at-the-gate", "seen-from-every-village", "last-hearth-out",
    "marked-stop", "what-hands-knew", "grandfathers-plot", "fat-priests",
    "prayers-failed", "king-ran", "lenders-bread", "owed-at-the-same-door",
    "raiders-songs", "still-armed", "open-mouths", "near-their-own",
    "same-centre", "same-tombs", "same-quay", "own-courtyards-back",
    "in-sight-of-them", "king-came-to-them", "own-story-about-it",
    "short-of-stuff", "widest-for-miles", "waited-for-bread",
    "forty-men-to-take", "grandfathers-built-it", "way-their-parents-went",
    "slept-on-top", "washed-at-the-gate", "other-peoples-sons", "old-debts",
    "only-road-they-knew", "no-line-in-the-grass", "way-to-the-fish",
    "which-were-sweet", "asked-for-by-name", "grain-stays-at-home",
    "same-well", "kept-the-makers", "brought-some-with-him",
    "more-than-they-said", "out-and-in-again", "grandmothers-songs",
    "not-away-long-enough", "married-each-other", "selling-onions",
    "laughed-at-numbers", "shouted-from-the-gate", "no-one-to-interpret",
    "at-the-first-greeting", "only-its-curses", "read-what-was-owed",
    "understood-the-insults", "called-home", "still-going-to",
    "name-on-the-loot", "whose-walls", "same-need", "told-of-the-hunger",
    "second-try", "more-room-than-people", "small-families",
    "hunger-all-round", "daughters-elsewhere", "same-plots-again",
    "wall-too-short", "burst-bank", "old-ditches", "ground-enough",
    "not-while-they-lived", "raiders-leavings", "never-paid-to-write",
    "nobody-taught-the-young"]

# The sentences of data/never.txt that are gone or have other words now. One
# more here is a row that can no longer fail: see the head of that file.
GONE = {
    "shamed-the-losers", "handy-size", "took-it-for-a-trough",
    "washed-it-again",
    "already-eating-less", "ash-cooled", "ate-from-the-ditches",
    "bandits-only", "boys-on-the-wall", "buying-for-years",
    "came-for-dried-fish", "camped-in-a-ring", "careful-tolls",
    "carters-families", "carters-want-supper", "changed-at-the-gate",
    "cheap-iron", "could-not-feed-a-team", "counted-by-feel", "day-boats",
    "dearer-than-the-loot", "ditch-god", "donkeys-knew-the-way",
    "drains-and-cellars", "draw-the-thing", "few-children", "few-to-send",
    "fish-of-their-own", "greener-lines", "half-remembered", "hands-breadth",
    "helping-themselves", "high-letters", "hooks-first", "last-dry-ground",
    "last-years-toll", "leaning-walls", "many-on-the-river", "mark-on-a-wall",
    "mended-cart", "mended-twice", "mud-and-seed", "never-buried-at-all",
    "next-to-their-grass", "no-charcoal", "no-idea-what", "no-plough-in-it",
    "nobody-came-by", "nobody-could-tell-them", "nobody-knew-the-way",
    "nobody-near-enough", "nobody-slept-there-yet", "nobody-to-show-them",
    "not-worth-a-march", "nothing-let-in", "nothing-on-the-hills",
    "only-thistles", "outgrew-wall", "piece-in-a-chest", "pilgrims",
    "raiders-came-once-more", "rain-proof-name", "red-metal",
    "river-bed-of-flint", "room-for-anyone", "salt-bush", "sees-to-itself",
    "sledges-only", "smoke-from-there", "somewhere-for-grain",
    "spare-anything-sooner", "stamped-by-the-dozen", "stayed-for-the-next",
    "still-afraid-of-it", "still-on-stone", "three-day-house",
    "tin-on-every-cart", "under-the-stumps", "until-it-was-dry", "watch-fires",
    "where-they-began", "where-unloaded", "wintered-side-by-side"}


def _part(seeds):
    """What the tests below ask of these seeds: the counts of a Survey, and of
    each history its records, its faults and warnings, its chronicle and what
    is seen in it; all this for the first 200 seeds only. Last, for every seed,
    what descent_counts() and time_marks.counts() give. The Survey makes the
    histories its own way: they must be those that the generator makes."""
    content, (low, high) = helpers.real_content(), seeds
    before = Survey(content, [low - 1]).last if 0 < low < SEEDS else None
    whole, found = Survey(content, ()), []
    for seed in range(low, min(high, SEEDS)):
        # One by one, since the words of the last history are kept at hand.
        survey = Survey(content, [seed], keep=True, before=before)
        whole.add(survey.counts())
        before, history = survey.last, survey.kept[0]
        report = check(history, [], content)
        same = history == helpers.history(content, seed)
        found.append((history, report.open + report.warnings
                      + ([] if same else ["the generator makes another"]),
                      chronicle(history, content), seen(history, content)))
    return (whole.counts(), found, descent_counts(
        content, MANY, range(low, high), line_ups=False),
            time_marks.counts(content, range(low, high)))


def setUpModule():
    global FOUND
    FOUND = side_by_side(_part, PARTS)


class Histories(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.content = helpers.real_content()
        cls.survey, cls.histories = Survey(cls.content, ()), []
        cls.faults, cls.chronicles, cls.seen = [], [], []
        for counts, found, _, _ in FOUND:
            cls.survey.add(counts)
            for history, faults, told_, seen_ in found:
                cls.histories.append(history)
                cls.faults.append(faults)
                cls.chronicles.append(" ".join(told_.split()))
                cls.seen.append(" ".join(seen_.split()))
        cls.traits = [t for thing in cls.content.things.values()
                      for t in thing.traits]
        cls.cities = [{city: facts_of(records) for city, records
                       in by_city(history).items() if city}
                      for history in cls.histories]

    def clause(self, reason):
        id_ = reason.split(" ")[0]
        return (self.content.clauses.get(id_)
                or self.content.oddities.get(id_))[1]

    def text(self, reason):
        return self.clause(reason).text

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
                    if option.id == "coin":     # Time counts it in its age
                        low = 1
                if (trait.name, option.id) == ("learned", "from-abroad"):
                    # Wherever the city below had no signs, or other ones,
                    # they came from abroad: 60% of 1,000 seeds. Its own mark
                    # is how many cities with signs have a parent, below.
                    high = 65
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
        for history, text in zip(self.histories[:20], self.chronicles):
            count = Counter(told(history.records, state_of(
                history, self.content), self.content))
            for id_ in list(self.content.clauses) + list(
                    self.content.oddities):
                self.assertEqual(text.count(self.text(id_)), count[id_], id_)

    def test_things_come_from_older_cities(self):
        """Every find's origin lies in an older city, and the city before had
        it or made it, whole. A slab has writing on it."""
        for history in self.histories:
            facts = {r.key: r.value for r in history.records
                     if r.what == "fact"}
            for key, origin in facts.items():
                if key.endswith("/what") and origin == "slab":
                    writing = facts[key.replace("work/what", "writing")]
                    self.assertNotIn(writing, ("none", "counters"), key)
                if not key.endswith("/origin"):
                    continue
                city = int(key.split("/")[1])
                maker = int(origin.split("/")[1])
                self.assertLess(maker, city, key)
                before = [k for k, v in facts.items() if v == origin
                          and k.startswith("city/%d/find/" % (city - 1))]
                self.assertTrue(origin == "city/%d/work" % (city - 1)
                                or before, key)
                for other in before:
                    self.assertNotEqual(facts[other[:-len("origin")] + "use"],
                                        "broken", key)

    def test_a_slab_shows_the_same_words_wherever_it_can_be_read(self):
        """Whole in the city that made it and wherever it is set up or put to
        work; a part where it is walled in, hacked or broken; nothing where it
        is hidden."""
        deeds, shown = self.content.trait("king", "deed"), Counter()
        for history, text in zip(self.histories, self.seen):
            cities = dict(re.findall(r"City (\d+) (.*?)(?= City \d+ |$)",
                                     text))
            facts = {r.key: r.value for r in history.records
                     if r.what == "fact"}
            met = [(k.split("/")[1], k[:-len("/what")], "made")
                   for k in facts if k.endswith("work/what")]
            met += [(k.split("/")[1], facts[k[:-len("use")] + "origin"], v)
                    for k, v in facts.items() if k.endswith("/use")]
            for city, work, use in met:
                king = "city/%s/king/" % work.split("/")[1]
                if (facts[work + "/what"] != "slab"
                        or king + "name" not in facts):
                    continue
                name, deed = facts[king + "name"], deeds.option_for(
                    facts[king + "deed"])
                whole = '"%s", and under that, "%s"' % (name, deed.text)
                part = '"%s ... %s"' % (name, deed.part)
                here = cities[city]
                shown[use] += 1
                if use in ("made", "set-up", "put-to-work"):
                    self.assertIn(whole, here, (city, work))
                elif use == "hidden":
                    self.assertNotIn('"%s' % name, here, (city, work))
                else:
                    self.assertIn(part, here, (city, work))
                    self.assertNotIn(whole, here, (city, work))
                # Where nobody writes, nobody reads what is on an old slab.
                if use not in ("made", "hidden") and facts[
                        "city/%s/writing" % city] in ("none", "counters"):
                    shown["unread"] += 1
                    self.assertEqual(here.count(
                        "Nobody here can read a word of it."), 1, (city, work))
        self.assertGreater(min(shown.values()), 5, shown)

    def test_the_custom_leads_down_to_the_first_city(self):
        """The first reason of each city's custom names the city before, and
        in the first city its dead."""
        for history in self.histories:
            why = {r.key: r.why[0] for r in history.records
                   if r.trait == "custom"}
            for city in range(2, history.cities + 1):
                self.assertIn("city/%d/custom" % (city - 1), split_reason(
                    why["city/%d/custom" % city])[1])
            self.assertIn("city/1/death",
                          split_reason(why["city/1/custom"])[1])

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
        """Nor a name but the ruler's, a tongue, a date, what is loud or any
        placeholder but the fall."""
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
        for history, text in zip(self.histories, self.seen):
            names = [r.value for r in history.records if r.trait == "name"]
            quoted = [r.value for r in history.records
                      if r.key.endswith("/" + RULER)]
            self.assertEqual(len(names), 15 + len(quoted))
            for sentence in reasons + hidden:
                self.assertNotIn(sentence, text)
            words = [word.strip(".") for word in text.split()]
            self.assertEqual([name for name in words if name in names],
                             quoted)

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
        for seed, text in enumerate(self.seen):
            shown = text.split("City ")[1:]
            for city, facts in self.cities[seed].items():
                pair = facts["heart"], facts.get("prize")
                found.add(pair)
                self.assertEqual([p for p, line in due.items()
                                  if line in shown[city - 1]],
                                 [pair] if pair[1] else [], (seed, city))
        self.assertLessEqual({(heart, "grain") for heart in self.PLACES},
                             found)

    def test_what_is_the_same_underfoot(self):
        """A line that says so is there if, and only if, a city has what the
        city before it had."""
        lines = {(t.name, o.id): t.same_for(o.id) for t in self.traits
                 if t.type == "sym" for o in t.options if t.same_for(o.id)}
        self.assertEqual({name for name, _ in lines},
                         {"livelihood", "burial", "craft", "money"})
        self.assertNotIn(("burial", "water"), lines)
        found = Counter()
        for seed, text in enumerate(self.seen):
            shown = text.split("City ")[1:]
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

    def test_what_was_lost(self):
        """A line of a loss is shown if, and only if, something was lost for
        that reason; and a reason's own line is shown for its option's."""
        lines = {clause.lost for _, clause in self.content.clauses.values()
                 if clause.lost}
        found = Counter()
        for seed, text in enumerate(self.seen):
            shown = text.split("City ")[1:]
            cities = time_marks.cities_of(self.content, self.histories[seed])
            for n in range(1, 16):
                due = set()
                for name in time_marks.LOSABLE if n > 1 else ():
                    if time_marks.is_worse(self.content, cities, n, name):
                        due.add(self.clause(cities[n].why[name][0]).lost)
                self.assertEqual({line for line in lines
                                  if line in shown[n - 1]}, due, (seed, n))
                found.update(due)
                if time_marks.DEED in cities[n].why:
                    clause = self.clause(cities[n].why[time_marks.DEED][0])
                    if clause.seen:
                        found[clause.option] += 1
                        self.assertIn(clause.seen, shown[n - 1])
        self.assertGreater(found["gathered"], 100)
        self.assertGreater(len(found), 25)

    def test_200_histories_check_and_tell_their_reasons(self):
        placeholders = {t.name for t in self.traits if t.stub or t.free}
        self.assertEqual(len(self.histories), 200)
        for seed, history in enumerate(self.histories):
            state = state_of(history, self.content)
            told = self.chronicles[seed]
            self.assertEqual(self.faults[seed], [], seed)
            self.assertEqual(told.count(", layer "), 15)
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
                            or not goes_untold(state, record)) and (
                                is_told(record)):
                        self.assertIn(self.text(record.why[0]), told)
            self.assertEqual(stood, 15)

    def test_how_neighbours_were_understood_fits_the_old_city(self):
        """What is told of the old city's gate, and of how it knew strangers,
        is what that city says itself."""
        fits = {"laughed-at-numbers": lambda old: old["openness"] == "open",
                "shouted-from-the-gate":
                lambda old: old["openness"] == "closed",
                "no-one-to-interpret": lambda old: (
                    old["openness"] == "wary" and old["insider"] != "speech"),
                "at-the-first-greeting": lambda old: (
                    old["openness"] == "wary" and old["insider"] == "speech")}
        met = Counter()
        for seed, history in enumerate(self.histories):
            for record in history.records:
                if record.trait == "speech" and record.value == "cousin":
                    id_ = record.why[0].split(" ")[0]
                    if self.cities[seed][record.city]["settlers"] == (
                            "neighbours"):
                        met[id_] += 1
                        self.assertTrue(fits[id_](
                            self.cities[seed][record.city - 1]), (seed, id_))
        self.assertEqual(set(met), set(fits))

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
            ({"craft": "smiths"}, {"wealth": "poor"}),
            ({"craft": "smiths"}, {"metal": "stone"}),
            ({"prize": "metal"}, {"metal": "stone"}),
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
                      for shut in ("gate-mostly-shut", "no-seller-let-in")
                      for through in (
                          "unsold-cedar", "marked-stop",
                          "never-below-its-worth", "what-he-paid-last-year",
                          "owed-from-last-time", "pedlars-talk")]
        # An oddity, and what may not stand under it as usual or elsewhere.
        impossible += [
            ("no-footprints", "summer-camps"),
            ("reed-cutters-boats", "summer-camps"),
            ("ready-made", "summer-camps"),
            ("claim-to-a-field", "wet-ground"),
            ("no-ghost-over-furrow", "wet-ground"),
            ("empty-gate-boast", "what-he-paid-last-year"),
            ("washed-at-the-gate", "gate-mostly-shut"),
            ("whole-coffins", "clean-shafts"),
            ("dug-up-silver", "raiders-leavings"),
            ("no-cousins", "known-mothers"),
            ("other-peoples-sons", "sons-at-scales"),
            ("feast-every-day", "summer-camps"),
            ("behind-one-door", "pot-first")]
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
                                 and "what-he-paid-last-year" in clauses, seed)

    def test_names_are_not_reused(self):
        for history in self.histories[:20]:
            names = [r.value for r in history.records if r.trait == "name"]
            self.assertGreaterEqual(len(names), 15 + 10)
            self.assertEqual(len(set(names)), len(names))


class Shares(unittest.TestCase):
    """Shares of the real content that 200 histories are too few to judge."""

    @classmethod
    def setUpClass(cls):
        cls.count = Counter()
        for _, _, counts, _ in FOUND:
            cls.count.update(counts)

    def test_the_chain_of_roots_that_favour_each_other(self):
        """Four or five of them meet in at most 7.5% of cities."""
        self.assertEqual(len(CHAIN), 5)
        long = self.count["chain 4"] + self.count["chain 5"]
        self.assertGreater(long, 0)
        self.assertLessEqual(1000 * long, 75 * 15 * MANY)

    def test_no_reason_is_told_too_often(self):
        """Not over 2.5 times in a history on average, nor over 6 times in
        more than 1% of histories."""
        told = 0
        for name, number in self.count.items():
            if name.startswith("told "):
                told += 1
                self.assertLessEqual(10 * number, 25 * MANY, name)
            elif name.startswith("often "):
                self.assertLessEqual(100 * number, MANY, name)
        self.assertGreater(told, 300)

    def test_what_is_seen_first(self):
        """One heart, or one heart with the same streets and dead."""
        count = self.count
        self.assertLessEqual(100 * count["one heart"], 15 * MANY)
        self.assertGreaterEqual(10 * count["sights"], 135 * MANY)
        self.assertLessEqual(100 * count["same sight"], 3 * 14 * MANY)

    def share(self, some, of):
        """A percentage, and there must be something to take it of."""
        self.assertGreater(self.count[of], MANY)
        return 100 * self.count[some] / self.count[of]

    def test_what_settlers_keep(self):
        """Each kind keeps one thing that can be named, or nothing."""
        for name, who, low, high in (
                ("burial", "returned", 45, 100),
                ("burial", "newcomers", 0, 12),
                ("craft", "returned", 43, 100),
                ("craft", "conquerors", 40, 100),
                ("craft", "neighbours", 0, 22),
                ("craft", "newcomers", 0, 22),
                ("money", "neighbours", 33, 100)):
            key = "%s %s" % (name, who)
            if who != "conquerors":     # they are few
                self.assertGreater(self.count["both " + key], MANY)
            share = 100 * self.count["kept " + key] / self.count["both " + key]
            self.assertTrue(low <= share <= high, (key, share))
        self.assertGreaterEqual(
            self.share("kept money neighbours", "both money neighbours")
            - self.share("kept money newcomers", "both money newcomers"), 10)

    def test_neighbours_are_not_robbed_alike(self):
        self.assertLess(self.share("same prize", "late pairs"), 20)
        self.assertLess(self.share("same place and prize", "late pairs"), 7)
        self.assertLessEqual(self.share("same lesson", "late pairs"), 3)
        self.assertGreaterEqual(
            self.share("sealed stores, grain", "sealed stores"), 45)

    def test_a_plain_reader(self):
        """One who knows no weights finds the city below by the lines that say
        what is the same underfoot, where the old heart does not decide it."""
        self.assertGreaterEqual(self.share("plain lines", "plain open") / 6,
                                70)

    def test_oddities_seldom_come_twice_in_a_history(self):
        self.assertLessEqual(self.count["repeats"], MANY)


class Things(unittest.TestCase):
    """What cities left and found, and the custom, over 1,000 histories."""

    @classmethod
    def setUpClass(cls):
        count = Counter()
        for _, _, counts, _ in FOUND:
            count.update(counts)
        cls.count = thing_counts(count)
        cls.marks = thing_marks.figures(cls.count)[1]

    def share(self, some, of):
        self.assertGreater(self.count[of], MANY)
        return 100 * self.count[some] / self.count[of]

    def test_the_marks(self):
        marks = self.marks
        self.assertGreaterEqual(marks["following"], 80)
        self.assertGreaterEqual(marks["use"], 70)
        self.assertGreaterEqual(marks["the city's share"], 10)
        self.assertGreaterEqual(marks["last use"], 50)
        self.assertGreaterEqual(marks["below"], 80)
        self.assertLessEqual(marks["no reason"], 5)

    def test_shares(self):
        for kind in thing_marks.KINDS:
            self.assertTrue(7 <= self.share("made " + kind, "made") <= 25,
                            kind)
        self.assertEqual(self.count["slab without writing"], 0)
        for use in thing_marks.USES:
            self.assertTrue(2 <= self.share("use " + use, "finds") <= 32, use)
        self.assertTrue(10 * MANY <= self.count["with a find"] <= 12 * MANY)
        # "1.0 to 1.4 each": finds for each city after the first.
        self.assertTrue(100 <= self.share("finds", "later cities") <= 140)

    def test_the_custom(self):
        self.assertEqual(self.count["histories"], MANY)
        self.assertGreaterEqual(100 * self.count[
            "custom kept in enough cities"], 99 * MANY)
        for option in ("for-the-dead", "for-luck", "for-use", "manners",
                       "gone"):
            self.assertTrue(6 <= self.share(
                "meaning " + option, "later cities") <= 45, option)

    def test_signs_and_their_parents(self):
        self.assertTrue(60 <= self.share("signs with a parent", "signs") <= 80)
        self.assertEqual(self.count["parent with later signs"], 0)


class Time(unittest.TestCase):
    """The years of 1,000 histories, and what goes with them."""

    @classmethod
    def setUpClass(cls):
        cls.content = helpers.real_content()
        cls.count = Counter()
        for _, _, _, counts in FOUND:
            cls.count.update(counts)

    def assertShare(self, name, of, low, high):
        share = 100 * self.count[name] / self.count[of]
        self.assertTrue(low <= share <= high, (name, share))

    def test_no_pair_that_denies_itself(self):
        rows, content = time_marks.never(), self.content
        # The ids alone, without what says that they are of a find.
        ids = [{item.split(":")[-1].lstrip("!") for item in row
                if "=" not in item} for row in rows]
        self.assertEqual({id_ for some in ids for id_ in some
                          if id_ not in content.clauses
                          and id_ not in content.oddities}, GONE)
        self.assertEqual(sum(time_marks.can_fail(content, row)
                             for row in rows),
                         sum(not GONE & some for some in ids))
        self.assertEqual([name for name in self.count
                          if name.startswith("never ")], [])

    def test_who_comes_after_how_long(self):
        fits = {"returned": ["some-years", "a-generation"],
                "neighbours": ["some-years", "a-generation"],
                "newcomers": ["ages"], "conquerors": ["no-time"]}
        met = [tuple(name.split(" ")[1:]) for name in self.count
               if name.startswith("settlers ")]
        self.assertEqual(sorted(met), sorted(
            (who, empty) for who in fits for empty in fits[who]))

    def test_the_calendar(self):
        falls = time_marks.last_falls(self.count)
        self.assertEqual(len(falls), MANY)
        self.assertLessEqual(falls[-1], -50)
        self.assertLessEqual(10 * self.count["late"], MANY)
        for option in ("short", "middling", "long"):
            self.assertShare("stood " + option, "cities", 25, 42)

    def test_ages(self):
        """Within 3 points of what was meant; and not many layers whose number
        gives the age away. What is wanted is 85% of histories; 2 points are
        let go for chance, as one layer lies at 85 itself."""
        for age, share in (("coin", 11), ("letters", 11), ("iron", 11),
                           ("horses", 20), ("bronze", 24), ("signs", 14),
                           ("early", 9)):
            self.assertShare("age " + age, "cities", share - 3, share + 3)
        plain = [layer for layer, _, number
                 in time_marks.ages_by_layer(self.count)[1:14]
                 if 100 * number > 87 * MANY]
        self.assertLessEqual(len(plain), 2)

    def test_nothing_comes_before_its_age(self):
        self.assertEqual([name for name in self.count
                          if name.startswith("too early")], [])
        self.assertEqual(self.count["oldest can be read"], 0)

    def test_a_loss_can_be_seen_and_so_can_its_cause(self):
        """Wherever a city has less than the one below it had, the reason has
        a line of its own that shows it."""
        for name in time_marks.LOSABLE:
            self.assertGreater(self.count["lost " + name], 100)
        self.assertEqual([name for name in self.count
                          if name.startswith("lost without")], [])

    def test_metal_writing_and_chase(self):
        for name, low, high in (
                ("metal stone", 5, 55), ("metal copper", 5, 55),
                ("metal bronze", 5, 55), ("metal iron", 5, 55),
                ("writing counters", 4, 10), ("writing ink", 5, 13),
                ("writing none", 30, 40), ("chase foot", 12, 45),
                ("chase asses", 12, 45), ("chase chariots", 12, 45),
                ("chase riders", 12, 45)):
            self.assertShare(name, "there " + name.split(" ")[0], low, high)

    def test_what_is_older_can_be_told(self):
        """Mostly; but now and then something was lost again."""
        self.assertShare("ordered right", "ordered", 85, 100)
        self.assertShare("backwards", "settled", 8, 20)

    def test_rulers(self):
        """About half of what they are remembered for warns of the city below,
        and in few histories do three have the same reason."""
        self.assertShare("looks back", "rulers", 40, 60)
        self.assertShare("one reason of three", "histories", 0, 15)
        for option in self.content.trait("king", "deed").options:
            self.assertShare("deed " + option.id, "rulers", 1, 20)
        self.assertTrue(12 * MANY <= self.count["rulers"] <= 14 * MANY)

    def test_coin(self):
        self.assertShare("coin somewhere", "histories", 85, 100)
        self.assertShare("coin in the newest", "histories", 65, 100)
        self.assertShare("coin as money", "age coin", 70, 100)
        self.assertShare("coin as prize", "age coin", 10, 30)


if __name__ == "__main__":
    unittest.main()
