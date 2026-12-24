"""Figures over many histories. Run it from the repo root to print them:

    python3 -m histgen.tests.survey [seeds] [--jobs N]

The second column of figures is for the same seeds with no root loud. Then
come figures about descent: whether each city grew out of the one before it.
They have two marks, which are judged over 1,000 seeds:

    line-up     at least 60%. A reader who knows every weight, and sees every
                fact of a city but no reason, is shown three cities that had
                the same fall and picks the one below. Guessing gives 33%.
    first sight at least 13.5 different combinations of heart, streets and
                shades in the 15 cities of a history, and at most 3% of
                neighbours alike in all three.

A plain reader knows no weights. Of the candidates that the old heart leaves
open, this one takes the city that the most lines about what is the same
underfoot fit, which should be right in at least 70% of cases, or the city
with the most facts in common.

Next comes how often each reason is told in one history: none should average
over 2.5, or come over 6 times in more than 1% of histories. Then come the
names: marks.py says what they are judged by. Last come the years and what goes
with them, for which see time_marks.py.

To print only the figures from descent on:

    python3 -m histgen.tests.survey --descent [seeds] [--data DIR]

To put every history through the file and the checker instead (the tests do
this for 200 seeds only):

    python3 -m histgen.tests.survey --check [seeds] [--jobs N]

--jobs splits the seeds among so many processes. The same can be done by hand,
or on several machines. Each part counts some of the seeds of one survey, and
together they give exactly what one run would:

    python3 -m histgen.tests.survey 1000 --range 0:500 --out a.json
    python3 -m histgen.tests.survey 1000 --range 500:1000 --out b.json
    python3 -m histgen.tests.survey --merge a.json b.json
"""
import argparse
import gc
import json
import multiprocessing
import os
import sys
import tempfile
from collections import Counter
from math import log

from histgen import content as content_module
from histgen import chronicle, names, rawfile, things
from histgen.check import check
from histgen.generate import SOURCES, Walk, generate
from histgen.choose import (State, Streams, choose, choose_oddity,
                            chosen_record, odd_record)
from histgen.content import LOUD, QUIET
from histgen.model import CODE, MAX_CITIES, History, split_reason
from histgen.rulers import KING
from histgen.tests import helpers, marks, thing_marks, time_marks


class Survey:
    """Counts over the cities of a range of seeds.

    values      trait -> Counter of options (bands, for numbers)
    draws       derived trait -> how many decisions
    single      derived trait -> how many had one option in the draw
    neighbours  pairs of neighbouring cities -> facts shared, facts compared
    strangers   the same for cities at the same depth from different seeds
    loud        root -> in how many cities it is loud
    pairs       the loud roots of a city, in name order -> how many cities
    same_loud   neighbouring cities with the same loud roots
    oddities    oddity -> how often it was the anomaly
    odd_traits  trait -> the same

    kept        the histories themselves, if keep is True

    last        what history() gave for the last seed

    Loud roots are not counted among the derived facts; an odd fact is.
    before is the 'last' of the seed before these, if they are not the first.
    """
    COUNTERS = ("draws", "single", "clauses", "loud", "pairs", "oddities",
                "odd_traits")
    NUMBERS = ("cities", "same_loud", "histories")
    SHARES = ("neighbours", "strangers")

    def __init__(self, content, seeds, keep=False, before=None):
        self.content = content
        self.cities = 0
        self.values = {}
        self.draws = Counter()
        self.single = Counter()
        self.clauses = Counter()
        self.neighbours = [0, 0]
        self.strangers = [0, 0]
        self.loud = Counter()
        self.pairs = Counter()
        self.same_loud = 0
        self.oddities = Counter()
        self.odd_traits = Counter()
        self.histories = 0
        self.keep = keep
        self.kept = []
        for seed in seeds:
            now = self.history(seed)
            for city in range(1, MAX_CITIES + 1):
                if city > 1:
                    self.share(self.neighbours, now[city - 1], now[city])
                if before:
                    self.share(self.strangers, before[city], now[city])
            before = now
        self.last = before

    def counts(self):
        """Everything counted, in a form that json can write."""
        counts = {name: dict(getattr(self, name)) for name in self.COUNTERS}
        counts.update((name, getattr(self, name))
                      for name in self.NUMBERS + self.SHARES)
        counts["values"] = {k: dict(v) for k, v in self.values.items()}
        return counts

    def add(self, counts):
        """Add what the counts() of another range of seeds gave."""
        for name in self.COUNTERS:
            getattr(self, name).update(counts[name])
        for name in self.NUMBERS:
            setattr(self, name, getattr(self, name) + counts[name])
        for name in self.SHARES:
            setattr(self, name, [a + b for a, b in zip(
                getattr(self, name), counts[name])])
        for trait, values in counts["values"].items():
            self.values.setdefault(trait, Counter()).update(values)

    def history(self, seed):
        """Generate one, and give city -> {derived trait: option}."""
        streams = Streams(seed)
        derived = {}
        loud = {city: [] for city in range(1, MAX_CITIES + 1)}

        def decide(asking, trait, draw, fixed):
            if fixed is not None:
                return fixed
            value, row = choose(streams, asking.key, trait, draw)
            if trait is None:
                return (chosen_record(asking, trait, draw, value, row)
                        if value == "yes" else None)
            record = chosen_record(asking, trait, draw, value, row)
            self.clauses.update(r.split(" ")[0] for r in record.why)
            name = trait.name
            if trait.type != "text":
                self.values.setdefault(name, Counter())[row.option.id] += 1
            if trait is self.content.loud:
                if value != QUIET:
                    loud[asking.city].append(value)
                return record
            # What a tongue or a name comes to follows from who settled.
            if not (trait.free or names.is_about_names(record)):
                self.draws[name] += 1
                live = sum(1 for r in draw.rows if r.weight > 0)
                self.single[name] += live == 1
                derived.setdefault(asking.city, {})[name] = row.option.id
            return record

        def decide_odd(own, trait, odds, left):
            odd = choose_oddity(streams, own, trait, odds, left)
            if odd is None:
                return None
            record = odd_record(odds, odd)
            self.clauses.update(r.split(" ")[0]
                                for r in record.why + record.against)
            self.oddities[odd.oddity.id] += 1
            self.odd_traits[record.trait] += 1
            self.values.setdefault(record.trait,
                                   Counter())[record.value] += 1
            derived.setdefault(record.city, {})[record.trait] = record.value
            return record

        walk = Walk(self.content, SOURCES, seed, decide, decide_odd)
        walk.run(range(1, MAX_CITIES + 1))
        if self.keep:
            self.kept.append(History(
                CODE, self.content.rules, self.content.texts, seed, [],
                MAX_CITIES, walk.state.records))
        self.cities += MAX_CITIES
        self.histories += 1
        before = None
        for pair in loud.values():
            pair.sort()
            self.loud.update(pair)
            self.pairs[" ".join(pair)] += 1
            self.same_loud += pair == before
            before = pair
        return derived

    @staticmethod
    def share(total, one, other):
        """Count the derived facts two cities have the same value for."""
        both = [name for name in one if name in other]
        total[0] += sum(1 for name in both if one[name] == other[name])
        total[1] += len(both)

    def percent(self, trait, option):
        counts = self.values[trait]
        return 100.0 * counts[option] / sum(counts.values())


def check_seeds(content, seeds):
    """Write, load, check and write again. Gives how many had any fault."""
    faulty = 0
    with tempfile.TemporaryDirectory() as folder:
        path = os.path.join(folder, "h.json")
        for seed in seeds:
            data = rawfile.write(generate(seed, content))
            with open(path, "wb") as f:
                f.write(data)
            history, form = rawfile.load_all(path)
            report = check(history, form, content)
            if (report.open or report.sealed or report.warnings
                    or rawfile.write(history) != data):
                faulty += 1
    return faulty


def _first(counts):
    """(name, count) pairs, largest first; equals by name, so that the order
    in which they were counted makes no difference."""
    return sorted(counts.items(), key=lambda item: (-item[1], item[0]))


def _column(content, survey):
    """(name, figure) pairs, in the same order for any content."""
    draws, single = sum(survey.draws.values()), sum(survey.single.values())
    yield "one option only", "%.2f%%" % (100.0 * single / draws)
    for name in ("neighbours", "strangers"):
        shared, compared = getattr(survey, name)
        yield "%s share" % name, "%.1f%%" % (100.0 * shared / compared)
    for kind in [t for thing in content.things.values()
                 for t in thing.traits]:
        trait = kind.name
        if trait in ("name", LOUD) or kind.fixed:
            continue
        most = _first(survey.values[trait])[0][0]
        yield trait + ", commonest", "%.1f%% %s" % (
            survey.percent(trait, most), most)
        for option in kind.options:
            yield "  %s" % option.id, "%.1f%%" % survey.percent(
                trait, option.id)
    total = sum(survey.oddities.values())
    for what, counts, names in (
            ("trait", survey.odd_traits, [t.name for t in content.odd]),
            ("oddity", survey.oddities, content.oddities)):
        yield "anomalies, by " + what, str(total)
        for name in sorted(names):
            yield "  " + name, "%.1f%%" % (100.0 * counts[name] / total)
    clauses = [c for c in list(content.clauses) + list(content.oddities)
               if c not in survey.clauses]
    yield "never a reason", " ".join(clauses) or "none"
    if content.loud:
        for name, count in _first(survey.loud):
            yield "loud " + name, "%.1f%%" % (100.0 * count / survey.cities)
        pair, count = _first(survey.pairs)[0]
        yield "commonest loud roots", "%.1f%% %s" % (
            100.0 * count / survey.cities, pair)
        yield "neighbours loud alike", "%.1f%%" % (
            100.0 * survey.same_loud / (survey.cities - survey.histories))


def _side_by_side(one, other):
    """Lines with two columns of figures. A name that is indented belongs to
    the last one that is not, and the figures are paired by both."""
    def named(column):
        rows, head = {}, ""
        for name, figure in column:
            head = head if name.startswith(" ") else name
            rows[head, name] = figure
        return rows

    first, second = named(one), named(other)
    for (head, name), figure in first.items():
        beside = second.get((head, name), "")
        if name == "never a reason":        # lists, too long for a column
            yield "%-24s %s" % (name, figure)
            yield "%-24s %s" % ("  with no root loud", beside)
        else:
            yield "%-24s %-22s %s" % (name, figure, beside)


# Descent

# Facts that are about the city before by definition.
OF_DESCENT = ("settlers", "size", "old-heart", "turned-to", "lesson")
# What is worked out, or stands in for something better, or names other facts.
# The tongue and the name follow from who settled, so they would make cities
# seem to grow out of one another without being any better.
# What is carried up from the city below: the custom, which the villages keep
# whoever comes, and where the signs were learned. Either would tell the city
# below by itself.
CARRIED = ("custom", "meaning", "learned")
NOT_COUNTED = ("empty", "founded", "age", "stood", "fell", "domain", LOUD,
               "speech", "stock", "country", "kin", "law", "law2",
               "signs-from") + names.OF_THE_NAME + CARRIED
# Roots that all favour one another.
CHAIN = {"water": "canal", "ruler": "temple", "openness": "closed",
         "death": "feared", "writing": "clay"}
# The lessons that make the last fall less likely to come again.
WORKING = ("corner-jars", "platforms", "sealed-store", "inner-wall",
           "washing-gate")


def by_city(history):
    """city -> its records, for each city of a history."""
    cities = {}
    for record in history.records:
        cities.setdefault(record.city, []).append(record)
    return cities


# Things of a city whose facts are not the city's own: their names would hide
# its own (a ruler has a name), and what was found goes with the city below.
OTHERS = (KING, things.WORK, things.FIND)


def facts_of(records):
    """trait -> value for the facts of a city, its god and its fall."""
    return {r.trait: r.value for r in records if r.what == "fact"
            and not set(r.of.split("/")[2::2]) & set(OTHERS)}


def _counted(facts):
    return {k: v for k, v in facts.items() if k not in NOT_COUNTED}


class _Nameless(Walk):
    """A walk that makes no tongue, no names and no ruler, since those rest on
    every city before and not only on the last."""

    def block(self, thing, parent, city, traits):
        if thing.name not in (names.TONGUE, KING):
            super().block(thing, parent, city, traits)

    def trait(self, trait, own, city, bound):
        if trait.kind != "city" or trait.name not in names.OF_THE_NAME:
            super().trait(trait, own, city, bound)


class _Uncarried(_Nameless):
    """The same without things and the custom, for the line-up: what was
    carried up from the city below would tell it by itself."""

    def block(self, thing, parent, city, traits):
        if thing.name not in OTHERS:
            super().block(thing, parent, city, traits)

    def trait(self, trait, own, city, bound):
        if trait.kind != "city" or trait.name not in CARRIED:
            super().trait(trait, own, city, bound)


def _odds_over(content, world, below, records):
    """What the chance of each choice of a city would have been, had it been
    built over another one, in the same years: trait -> chance.

    below holds the records of that other city, and world those of the world of
    this one. An anomaly is left out, since
    what is chance about it is not a matter of the city below.
    """
    city = records[0].city
    replay = {r.key: r for r in records}
    chances = {}

    def decide(asking, trait, draw, fixed):
        record = replay.get(asking.key)
        if fixed is None and trait is not None and record is not None:
            row = draw.row(record.value, trait)
            chances[asking.key] = (row.weight if row else 0) / draw.total()
        return record or fixed

    def decide_odd(own, trait, odds, left):
        record = replay.get(own + "/" + trait.name)
        return record if record and record.how == "anomaly" else None

    walk = _Uncarried(content, SOURCES, 0, decide, decide_odd)
    for record in world:
        walk.state.add(record)
        walk.names[record.key] = {}
    for record in below:
        walk.state.add(record)
        if record.what == "thing":
            walk.names[record.key] = {}
            thing = content.things[record.trait]
            for name in [t.name for t in thing.traits] + thing.children:
                walk.state.settled.add((record.key, name))
    walk.city(city)
    own = "city/%d/" % city
    return [chance for key, chance in chances.items() if key != own + "empty"]


def _with_the_same_fall(cities, i, city):
    """The city below one of history i, as facts, and then those at the same
    depth in the next histories that fell to the same thing, up to three."""
    below = [facts_of(cities[i][city - 1])]
    for j in range(1, len(cities)):
        other = facts_of(cities[(i + j) % len(cities)][city - 1])
        if other["kind"] == below[0]["kind"]:
            below.append(other)
        if len(below) == 3:
            break
    return below


def plain_line_up(content, cities, some):
    """Counter for a reader who knows no weights, over cities 4 to 14: how
    many line-ups there are, and in how many the old heart leaves more than
    one candidate. Of those, in sixths, how often the city below is found by
    the lines that say what is the same; by the facts in common; by guessing.
    """
    traits = [t for t in content.things["city"].traits
              if t.same or any(o.same for o in t.options)]
    count = Counter()

    def pick(name, below, score):
        best = max(map(score, below))
        top = [score(facts) == best for facts in below]
        count["plain " + name] += 6 * top[0] // sum(top)

    for i in some:
        for city in range(4, MAX_CITIES):
            facts = facts_of(cities[i][city])
            below = _with_the_same_fall(cities, i, city)
            if len(below) < 3:
                continue
            count["plain all"] += 1
            below = [b for b in below if b.get("heart")
                     == below[0].get("heart")]
            if len(below) == 1:
                continue
            count["plain open"] += 1
            lines = [t.name for t in traits
                     if t.same_for(facts.get(t.name, ""))
                     and facts[t.name] == below[0].get(t.name)]
            shown = {k: v for k, v in _counted(facts).items() if k == "size"
                     or k not in OF_DESCENT + ("kind",)}
            count["plain some line"] += bool(lines)
            pick("lines", below, lambda b: sum(
                b.get(k) == facts[k] for k in lines))
            pick("facts", below, lambda b: sum(
                b.get(k) == v for k, v in shown.items()))
            pick("guess", below, lambda b: 0)
    return count


def line_up(content, cities, some=None):
    """(won, tried): how often a reader who knows every weight picks the city
    below out of three that had the same fall. A tie is won in part, so this
    counts in sixths: six are won if the reader is sure and right.

    cities is a list of what by_city() gives. The other two stand at the same
    depth in the next histories. some: only the line-ups of these histories.
    """
    won, tried = 0, 0
    for i in range(len(cities)) if some is None else some:
        own = cities[i]
        for city in range(3, MAX_CITIES - 1, 2):
            fall = facts_of(own[city - 1])["kind"]
            candidates = [own[city - 1]]
            for j in range(1, len(cities)):
                other = cities[(i + j) % len(cities)][city - 1]
                if facts_of(other)["kind"] == fall:
                    candidates.append(other)
                if len(candidates) == 3:
                    break
            if len(candidates) < 3:
                continue
            scores = [sum(log(max(chance, 0.001)) for chance
                          in _odds_over(content, own[0], below, own[city]))
                      for below in candidates]
            best = [s > max(scores) - 1e-9 for s in scores]
            won += 6 * best[0] // sum(best)
            tried += 1
    return won, tried


def one_heart(histories, times=6):
    """In how many histories one heart comes so often. Each history is a list
    of what facts_of() gives."""
    return sum(1 for cities in histories if max(Counter(
        facts.get("heart") for facts in cities).values()) >= times
        and "heart" in cities[0])


def _alike(one, other):
    every = len(set(one) | set(other))
    return sum(1 for k in one if other.get(k) == one[k]) / every


def _first_reasons(cities):
    """How often the first reason of a fact rests on the city before, for the
    facts that are not about it by definition."""
    count = Counter()
    for city in range(2, MAX_CITIES + 1):
        before = facts_of(cities[city - 1])
        for r in cities[city]:
            if (r.what != "fact" or r.trait in OF_DESCENT + NOT_COUNTED
                    or not r.why or r.how == "roll"):
                continue
            keys = [key.split("/", 2) for key in split_reason(r.why[0])[1]]
            if any(int(k[1]) == city - 1 for k in keys):
                same = before.get(r.trait) == r.value
                count["kept" if same else "changed"] += 1
            elif any(len(k) > 2 and k[2] in OF_DESCENT and k[2] != "size"
                     for k in keys):
                count["through"] += 1
    return count


def _without_names(content, seed):
    """by_city() of a history that has all but its tongues, names and rulers,
    which take much of the time. Nothing else depends on them."""
    streams = Streams(seed)

    def decide(asking, trait, draw, fixed):
        if fixed is not None:
            return fixed
        value, row = choose(streams, asking.key, trait, draw)
        if trait is None and value == "no":
            return None
        return chosen_record(asking, trait, draw, value, row)

    def decide_odd(own, trait, odds, left):
        odd = choose_oddity(streams, own, trait, odds, left)
        return odd and odd_record(odds, odd)

    walk = _Nameless(content, SOURCES, seed, decide, decide_odd)
    walk.run(range(1, MAX_CITIES + 1))
    return by_city(walk.state)


class _Histories:
    """by_city() of the histories of the first seeds, made when asked for.
    Those that are not among 'some' are only there to be compared with, and
    have no names."""

    def __init__(self, content, seeds, some):
        self.content, self.seeds, self.some = content, seeds, some
        self.made = {}

    def __len__(self):
        return self.seeds

    def __getitem__(self, seed):
        if seed not in self.made:
            self.made[seed] = (
                by_city(helpers.history(self.content, seed))
                if seed in self.some else _without_names(self.content, seed))
        return self.made[seed]


def told(records, state=None, content=None):
    """The reasons that the chronicle tells among these records, in order.
    Without a State of the history, those for its tongues and names are left
    out. Without content, so are those of finds."""
    ids = []
    for r in records:
        if not chronicle.is_told(r):
            continue
        if r.what == "thing" and r.trait == things.FIND:
            if content is not None and chronicle.tells_how_found(content, r):
                ids.append(r.why[0])
            continue
        if names.is_about_names(r) and (
                state is None or names.goes_untold(state, r)):
            continue
        if r.how == "anomaly":
            ids += [r.against[0], r.why[0]]
        elif r.how == "derived" and not (r.trait == LOUD
                                         and r.value == QUIET):
            ids.append(r.why[0])
    return [split_reason(reason)[0] for reason in ids]


# What somebody walking in meets first.
FIRST_SIGHT = ("heart", "streets", "shades")
OFTEN = 6               # a reason told more often than this wears out
# What each kind of settler may keep, besides the heart.
KEPT = ("burial", "craft", "money")
SETTLERS = ("returned", "neighbours", "newcomers", "conquerors")


def descent_counts(content, seeds, some, line_ups=True):
    """Counter for the histories 'some' out of the first seeds. Every figure
    is worked out from these whole numbers, so parts can be added up. The
    line-ups take most of the time, and may be left out."""
    whole = _Histories(content, seeds, some)
    count = Counter()
    if line_ups:
        count["won"], count["tried"] = line_up(content, whole, some)
    for seed in some:
        cities = whole[seed]
        values = [facts_of(cities[n]) for n in range(1, MAX_CITIES + 1)]
        state = State(content, seed)
        for record in (r for records in cities.values() for r in records):
            state.add(record)
        _count_history(count, cities, values, state)
    count.update(plain_line_up(content, whole, some))
    if content.things.get(things.FIND) is not None:
        count.update({"things " + name: number for name, number
                      in thing_marks.counts(content, whole, seeds,
                                            some).items()})
    return count


def _count_history(count, cities, values, state):
    pairs = list(zip(values, values[1:]))
    count["histories"] += 1
    count["pairs"] += len(pairs)
    count["one heart"] += one_heart([values])
    sights = [tuple(facts.get(name) for name in FIRST_SIGHT)
              for facts in values]
    count["sights"] += len(set(sights))
    count["same sight"] += sum(a == b for a, b in zip(sights, sights[1:]))
    counted = [_counted(facts) for facts in values]
    for i, facts in enumerate(counted[1:], 1):
        count["alike"] += max(_alike(facts, other) for j, other
                              in enumerate(counted) if j != i) >= 0.6
        for other in counted[1:i]:
            count["questions"] += len(set(facts) ^ set(other))
            count["compared"] += 1
    for name, number in _first_reasons(cities).items():
        count["first " + name] += number
    for n, facts in enumerate(values, 1):
        count["cities"] += 1
        fit = [facts[k] == v for k, v in CHAIN.items()]
        count["chain %d" % sum(fit)] += 1
        for name, fits in zip(CHAIN, fit):
            count["chain " + name] += fits
        for name in facts:
            count["exists " + name] += 1
        count["size %d %s" % (n, facts.get("size"))] += 1
    for a, b in pairs:
        if "settlers" not in b:
            continue
        who = ("newcomers" if b["settlers"] == "newcomers" else
               "a working lesson" if b["lesson"] in WORKING else "others")
        count["after " + who] += 1
        count["again after " + who] += a["kind"] == b["kind"]
        if a["heart"] == b["heart"]:
            count["same heart"] += 1
            count["same heart kept"] += b["old-heart"] == "kept"
    for a, b in pairs[1:]:      # cities 3 to 15 and what lies below each
        for name in KEPT:
            if name in a and name in b and "settlers" in b:
                key = "%s %s" % (name, b["settlers"])
                count["both " + key] += 1
                count["kept " + key] += a[name] == b[name]
    for a, b in pairs[3:]:      # cities 4 to 15
        count["late pairs"] += 1
        prize = "prize" in a and a["prize"] == b.get("prize")
        count["same prize"] += prize
        count["same place and prize"] += prize and a["heart"] == b["heart"]
        count["same lesson"] += ("lesson" in a
                                 and a["lesson"] == b.get("lesson"))
    for facts in values:
        if facts.get("lesson") == "sealed-store" and "prize" in facts:
            count["sealed stores"] += 1
            count["sealed stores, grain"] += facts["prize"] == "grain"
    odd = [split_reason(r.why[0])[0] for records in cities.values()
           for r in records if r.how == "anomaly"]
    count["repeats"] += len(odd) - len(set(odd))
    for id_, times in Counter(told(state.records, state,
                                   state.content)).items():
        count["told " + id_] += times
        count["often " + id_] += times > OFTEN
        count["times %s %d" % (id_, times)] += 1


def _descent(content, count):
    """(name, figure) pairs about descent."""
    def share(some, of):
        return "%.1f%%" % (100.0 * some / of) if of else "-"

    seeds, pairs, every = count["histories"], count["pairs"], count["cities"]
    yield "line-up", share(count["won"], 6 * count["tried"])
    hearts = count["exists heart"]
    yield "same heart six times", (share(count["one heart"], seeds)
                                   if hearts else "no heart")
    if hearts:
        yield "  as the neighbour", share(count["same heart"], pairs)
    if all(count["exists " + name] for name in FIRST_SIGHT):
        yield "first sights in a history", "%.2f" % (count["sights"] / seeds)
        yield "  as the neighbour", share(count["same sight"], pairs)
    yield "60% like another", share(count["alike"], pairs)
    yield "facts one of two has", "%.2f" % (
        count["questions"] / count["compared"])
    yield "first reasons in the city before", ""
    for name in ("kept", "changed", "through"):
        yield "  " + name, "%.2f a city" % (count["first " + name] / pairs)

    independent = [1.0] + [0.0] * len(CHAIN)
    for name in CHAIN:
        p = count["chain " + name] / every
        independent = [(independent[n] * (1 - p)) + (
            independent[n - 1] * p if n else 0) for n in range(6)]
    yield "four or five of the chain", "%s (independent: %.1f%%)" % (
        share(count["chain 4"] + count["chain 5"], every),
        100 * sum(independent[4:]))

    if count["exists size"]:
        sizes = [o.id for o in content.trait("city", "size").options]
        yield "sizes by city", " ".join(sizes)
        for n in range(1, MAX_CITIES + 1):
            yield "  city %d" % n, " ".join("%.0f%%" % (
                100 * count["size %d %s" % (n, s)] / seeds) for s in sizes)
    if count["exists settlers"]:
        yield "the same fall again", ""
        for who in ("newcomers", "a working lesson", "others"):
            yield "  after " + who, share(count["again after " + who],
                                          count["after " + who])
        yield "kept, if the same heart", share(count["same heart kept"],
                                               count["same heart"])
        yield "kept from the city below", " ".join(SETTLERS)
        for name in KEPT:
            yield "  " + name, " ".join(share(
                count["kept %s %s" % (name, who)],
                count["both %s %s" % (name, who)]) for who in SETTLERS)
        yield "neighbours, same lesson", share(count["same lesson"],
                                               count["late pairs"])
    if count["exists prize"]:
        yield "neighbours, same prize", share(count["same prize"],
                                              count["late pairs"])
        yield "  and the same heart", share(count["same place and prize"],
                                            count["late pairs"])
        yield "grain, if a sealed store", share(count["sealed stores, grain"],
                                                count["sealed stores"])
    open_ = count["plain open"]
    yield "plain reader", "%s of line-ups open" % share(open_,
                                                        count["plain all"])
    for what, name in (("same lines", "lines"), ("shared facts", "facts"),
                       ("guessing", "guess")):
        yield "  by " + what, share(count["plain " + name], 6 * open_)
    yield "  any same line", share(count["plain some line"], open_)
    for thing in content.things.values():
        for trait in thing.traits:
            number = count["exists " + trait.name]
            if number < every and not trait.repeats:
                yield "there is " + trait.name, share(number, every)
    yield "repeats of an oddity", "%.2f a history" % (count["repeats"] / seeds)

    reasons = _first({name[5:]: number for name, number in count.items()
                      if name.startswith("told ")})
    most = {}
    for name in count:
        if name.startswith("times "):
            _, id_, times = name.split(" ")
            most[id_] = max(most.get(id_, 0), int(times))
    yield "reasons told in a history", "on average, over %d times, most" % (
        OFTEN)
    for id_, number in reasons:
        if number >= seeds or 200 * count["often " + id_] >= seeds:
            yield "  " + id_, "%.2f  %s  %d" % (
                number / seeds, share(count["often " + id_], seeds),
                most[id_])


def name_counts(content, seeds, some):
    """Counter of all that is counted about names; empty without tongues."""
    if content.trait("city", "named-for") is None:
        return Counter()
    count = marks.counts(content, seeds, some)
    for seed in some:
        count.update(marks.fact_counts(names.state_of(
            helpers.history(content, seed), content), MAX_CITIES))
    return count


def thing_counts(descent):
    """What descent_counts() counted of things, under their own names."""
    return Counter({name[len("things "):]: number for name, number
                    in descent.items() if name.startswith("things ")})


def time_counts(content, seeds):
    """Counter of all that is counted about years; empty without them."""
    if content.trait("city", "age") is None:
        return Counter()
    return time_marks.counts(content, seeds)


# Parts of a survey


def _count(job):
    """One part of a survey. job: the content folder, how many seeds the whole
    survey has, the first of this part and the one after its last, and whether
    to count facts as well as descent."""
    data, seeds, low, high, facts = job
    content = (helpers.real_content() if data == helpers.REAL
               else content_module.load(data))
    part = {"code": CODE, "rules": content.rules, "texts": content.texts,
            "seeds": seeds, "range": [low, high], "columns": None}
    if facts:
        part["columns"] = []
        for content_ in (helpers.real_content(), helpers.real_content("loud")):
            before = (Survey(content_, [low - 1]).last if low else None)
            part["columns"].append(Survey(
                content_, range(low, high), before=before).counts())
    part["descent"] = dict(descent_counts(content, seeds, range(low, high)))
    part["names"] = dict(name_counts(content, seeds, range(low, high)))
    part["years"] = dict(time_counts(content, range(low, high)))
    return part


def _check(job):
    return check_seeds(helpers.real_content(), range(*job))


def ranges(seeds, parts):
    """The seeds in so many ranges of about the same length."""
    cuts = [seeds * n // parts for n in range(parts + 1)]
    return [(low, high) for low, high in zip(cuts, cuts[1:]) if low < high]


def side_by_side(work, jobs):
    """map(), each job in a process of its own."""
    if len(jobs) == 1:
        return [work(jobs[0])]
    # These processes make much and keep it, so there is nothing to collect.
    with multiprocessing.Pool(len(jobs), gc.disable) as pool:
        return pool.map(work, jobs, 1)


def merge(parts):
    """All parts as one. Raises ValueError unless they are the whole of one
    survey, each seed counted once."""
    parts = sorted(parts, key=lambda part: part["range"])
    for name in ("code", "rules", "texts", "seeds"):
        if any(part[name] != parts[0][name] for part in parts):
            raise ValueError("the parts differ in '%s'" % name)
    if len({part["columns"] is None for part in parts}) > 1:
        raise ValueError("some parts count descent only")
    at = 0
    for part in parts:
        if part["range"][0] != at:
            raise ValueError("seed %d is missing or counted twice" % min(
                at, part["range"][0]))
        at = part["range"][1]
    if at != parts[0]["seeds"]:
        raise ValueError("seed %d is missing" % at)
    whole = dict(parts[0], range=[0, at])
    for name in ("descent", "names", "years"):
        whole[name] = Counter()
        for part in parts:
            whole[name].update(part[name])
    return whole, parts


def figures(content, parts):
    """The lines that a survey prints, from its parts."""
    whole, parts = merge(parts)
    if (whole["rules"], whole["texts"]) != (content.rules, content.texts):
        raise ValueError("the parts were counted with other content")
    if whole["columns"] is not None:
        columns = []
        for n, content_ in enumerate((helpers.real_content(),
                                      helpers.real_content("loud"))):
            survey = Survey(content_, ())
            for part in parts:
                survey.add(part["columns"][n])
            columns.append(list(_column(content_, survey)))
        yield from _side_by_side(*columns)
    for name, figure in _descent(content, whole["descent"]):
        yield "%-24s %s" % (name, figure)
    things_ = thing_counts(whole["descent"])
    if things_:
        for name, figure in thing_marks.figures(things_)[0]:
            yield "%-28s %s" % (name, figure)
    if whole["names"]:
        for name, figure in marks.figures(whole["names"]):
            yield "%-28s %s" % (name, figure)
    if whole["years"]:
        for name, figure in time_marks.figures(content, whole["years"]):
            yield "%-28s %s" % (name, figure)


def main(arguments=None):
    parser = argparse.ArgumentParser(prog="python3 -m histgen.tests.survey")
    parser.add_argument("seeds", nargs="?", type=int, default=200)
    parser.add_argument("--check", action="store_true",
                        help="put each history through the checker instead")
    parser.add_argument("--descent", action="store_true",
                        help="only the figures about descent")
    parser.add_argument("--data", metavar="DIR", default=helpers.REAL,
                        help="other content files, for --descent")
    parser.add_argument("--jobs", type=int, default=1, metavar="N",
                        help="split the seeds among so many processes")
    parser.add_argument("--range", metavar="A:B",
                        help="count only seeds A to B-1 of the survey, and "
                        "write the counts to --out")
    parser.add_argument("--out", metavar="FILE")
    parser.add_argument("--merge", nargs="+", metavar="FILE",
                        help="print the figures of these parts together")
    args = parser.parse_args(arguments)
    if args.seeds < 1 or args.jobs < 1:
        parser.error("seeds and --jobs are at least 1")
    if (args.range is None) != (args.out is None):
        parser.error("--range and --out go together")
    if args.check and (args.range or args.merge):
        parser.error("--check can only be split with --jobs")
    if args.check:
        print("%d seeds, %d with faults" % (args.seeds, sum(side_by_side(
            _check, ranges(args.seeds, args.jobs)))))
        return
    content = content_module.load(args.data)
    if args.merge:
        parts = []
        for name in args.merge:
            with open(name, encoding="utf-8") as f:
                parts.append(json.load(f))
    else:
        cuts = ranges(args.seeds, args.jobs)
        if args.range:
            low, colon, high = args.range.partition(":")
            if not (colon and low.isdigit() and high.isdigit()
                    and int(low) < int(high) <= args.seeds):
                parser.error("--range is A:B, within the seeds")
            cuts = [(int(low), int(high))]
        parts = side_by_side(_count, [
            (args.data, args.seeds, low, high, not args.descent)
            for low, high in cuts])
    if args.range:
        with open(args.out, "w", encoding="utf-8") as f:
            json.dump(parts[0], f, sort_keys=True)
        return
    try:
        for line in figures(content, parts):
            print(line)
    except ValueError as error:
        sys.exit("survey: %s" % error)


if __name__ == "__main__":
    main()
