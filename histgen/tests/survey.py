"""Figures over many histories. Run it from the repo root to print them:

    python3 -m histgen.tests.survey [seeds]

The second column of figures is for the same seeds with no root loud. Then
come figures about descent: whether each city grew out of the one before it.
They have two marks, which are judged over 1,000 seeds:

    line-up     at least 60%. A reader who knows every weight, and sees every
                fact of a city but no reason, is shown three cities that had
                the same fall and picks the one below. Guessing gives 33%.
    same heart  at most 15% of histories in which one heart comes six times.

To print only those, which takes a few minutes for 1,000 seeds:

    python3 -m histgen.tests.survey --descent [seeds] [--data DIR]

To put every history through the file and the checker instead (the tests do
this for 200 seeds only; 1,000 take over a minute):

    python3 -m histgen.tests.survey --check [seeds]
"""
import argparse
import os
import tempfile
from collections import Counter
from math import log

from histgen import content as content_module
from histgen import rawfile
from histgen.check import check
from histgen.generate import SOURCES, Walk, generate
from histgen.choose import (Streams, choose, choose_oddity, chosen_record,
                            odd_record)
from histgen.content import LOUD, QUIET
from histgen.model import CODE, MAX_CITIES, History, split_reason
from histgen.tests import helpers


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

    Loud roots are not counted among the derived facts; an odd fact is.
    """

    def __init__(self, content, seeds, keep=False):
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
        before = None
        for seed in seeds:
            now = self.history(seed)
            for city in range(1, MAX_CITIES + 1):
                if city > 1:
                    self.share(self.neighbours, now[city - 1], now[city])
                if before:
                    self.share(self.strangers, before[city], now[city])
            before = now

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
            self.values.setdefault(name, Counter())[row.option.id] += 1
            if trait is self.content.loud:
                if value != QUIET:
                    loud[asking.city].append(value)
                return record
            if not (trait.root or trait.chance):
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

        walk = Walk(self.content, SOURCES, decide, decide_odd)
        walk.run(range(1, MAX_CITIES + 1))
        if self.keep:
            self.kept.append(History(
                CODE, self.content.rules, self.content.texts, seed, [],
                MAX_CITIES, walk.state.records))
        self.cities += MAX_CITIES
        self.histories += 1
        before = None
        for names in loud.values():
            names.sort()
            self.loud.update(names)
            self.pairs[" ".join(names)] += 1
            self.same_loud += names == before
            before = names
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


def _column(content, seeds):
    """(name, figure) pairs, in the same order for any content."""
    survey = Survey(content, range(seeds))
    draws, single = sum(survey.draws.values()), sum(survey.single.values())
    yield "one option only", "%.2f%%" % (100.0 * single / draws)
    for name in ("neighbours", "strangers"):
        shared, compared = getattr(survey, name)
        yield "%s share" % name, "%.1f%%" % (100.0 * shared / compared)
    for kind in [t for thing in content.things.values()
                 for t in thing.traits]:
        trait = kind.name
        if trait in ("name", "late", LOUD) or kind.fixed:
            continue
        most = survey.values[trait].most_common(1)[0][0]
        yield trait + ", commonest", "%.1f%% %s" % (
            survey.percent(trait, most), most)
        for option in kind.options:
            yield "  %s" % option.id, "%.1f%%" % survey.percent(
                trait, option.id)
    total = sum(survey.oddities.values())
    for what, counts in (("trait", survey.odd_traits),
                         ("oddity", survey.oddities)):
        yield "anomalies, by " + what, str(total)
        for name in sorted(counts):
            yield "  " + name, "%.1f%%" % (100.0 * counts[name] / total)
    clauses = [c for c in list(content.clauses) + list(content.oddities)
               if c not in survey.clauses]
    yield "never a reason", " ".join(clauses) or "none"
    if content.loud:
        for name, count in survey.loud.most_common():
            yield "loud " + name, "%.1f%%" % (100.0 * count / survey.cities)
        pair, count = survey.pairs.most_common(1)[0]
        yield "commonest loud roots", "%.1f%% %s" % (
            100.0 * count / survey.cities, pair)
        yield "neighbours loud alike", "%.1f%%" % (
            100.0 * survey.same_loud / (survey.cities - survey.histories))


# Descent

# Facts that are about the city before by definition.
OF_DESCENT = ("settlers", "size", "old-heart", "turned-to", "lesson")
# What is worked out, or stands in for something better, or names other facts.
NOT_COUNTED = ("name", "late", "founded", "stood", "fell", "domain", LOUD)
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


def facts_of(records):
    """trait -> value for the facts of a city, its god and its fall."""
    return {r.trait: r.value for r in records if r.what == "fact"}


def _counted(facts):
    return {k: v for k, v in facts.items() if k not in NOT_COUNTED}


def _odds_over(content, below, records):
    """What the chance of each choice of a city would have been, had it been
    built over another one: trait -> chance.

    below holds the records of that other city. An anomaly is left out, since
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
        return fixed or record

    def decide_odd(own, trait, odds, left):
        record = replay.get(own + "/" + trait.name)
        return record if record and record.how == "anomaly" else None

    walk = Walk(content, SOURCES, decide, decide_odd)
    walk.city(0)
    for record in below:
        walk.state.add(record)
        if record.what == "thing":
            walk.names[record.key] = {}
            thing = content.things[record.trait]
            for name in [t.name for t in thing.traits] + thing.children:
                walk.state.settled.add((record.key, name))
    walk.city(city)
    own = "city/%d/" % city
    return [chance for key, chance in chances.items()
            if key not in (own + "name", own + "late")]


def line_up(content, cities):
    """(won, tried): how often a reader who knows every weight picks the city
    below out of three that had the same fall. A tie is won in part.

    cities is a list of what by_city() gives. The other two stand at the same
    depth in the next histories.
    """
    won, tried = 0, 0
    for i, own in enumerate(cities):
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
                          in _odds_over(content, below, own[city]))
                      for below in candidates]
            best = [s > max(scores) - 1e-9 for s in scores]
            won += best[0] / sum(best)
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


def _descent(content, seeds):
    """(name, figure) pairs about descent, over the first seeds."""
    def share(some, of):
        return "%.1f%%" % (100.0 * some / of) if of else "-"

    whole = [by_city(generate(seed, content)) for seed in range(seeds)]
    values = [[facts_of(cities[n]) for n in range(1, MAX_CITIES + 1)]
              for cities in whole]
    pairs = [(a, b) for cities in values for a, b in zip(cities, cities[1:])]
    yield "line-up", share(*line_up(content, whole))
    hearts = "heart" in values[0][0]
    yield "same heart six times", (share(one_heart(values), seeds)
                                   if hearts else "no heart")
    if hearts:
        yield "  as the neighbour", share(
            sum(a["heart"] == b["heart"] for a, b in pairs), len(pairs))

    alike = questions = compared = 0
    for cities in values:
        cities = [_counted(facts) for facts in cities]
        for i, facts in enumerate(cities[1:], 1):
            alike += max(_alike(facts, other) for j, other
                         in enumerate(cities) if j != i) >= 0.6
            for other in cities[1:i]:
                questions += len(set(facts) ^ set(other))
                compared += 1
    yield "60% like another", share(alike, len(pairs))
    yield "facts one of two has", "%.2f" % (questions / compared)
    reasons = sum((_first_reasons(cities) for cities in whole), Counter())
    yield "first reasons in the city before", ""
    for name in ("kept", "changed", "through"):
        yield "  " + name, "%.2f a city" % (reasons[name] / len(pairs))

    every = [facts for cities in values for facts in cities]
    count = Counter()
    independent = [1.0] + [0.0] * len(CHAIN)
    for facts in every:
        count[sum(facts[k] == v for k, v in CHAIN.items())] += 1
    for k, v in CHAIN.items():
        p = sum(facts[k] == v for facts in every) / len(every)
        independent = [(independent[n] * (1 - p)) + (
            independent[n - 1] * p if n else 0) for n in range(6)]
    yield "four or five of the chain", "%s (independent: %.1f%%)" % (
        share(count[4] + count[5], len(every)), 100 * sum(independent[4:]))

    if "size" in every[0]:
        sizes = [o.id for o in content.trait("city", "size").options]
        yield "sizes by city", " ".join(sizes)
        for n in range(MAX_CITIES):
            found = Counter(cities[n]["size"] for cities in values)
            yield "  city %d" % (n + 1), " ".join(
                "%.0f%%" % (100 * found[s] / seeds) for s in sizes)
    if "settlers" in every[1]:
        again = Counter()
        for a, b in pairs:
            who = ("newcomers" if b["settlers"] == "newcomers" else
                   "a working lesson" if b["lesson"] in WORKING else "others")
            again[who] += 1
            again[who, "same"] += a["kind"] == b["kind"]
        yield "the same fall again", ""
        for who in ("newcomers", "a working lesson", "others"):
            yield "  after " + who, share(again[who, "same"], again[who])
        same = [b for a, b in pairs if a["heart"] == b["heart"]]
        yield "kept, if the same heart", share(
            sum(b["old-heart"] == "kept" for b in same), len(same))
    exist = Counter(name for facts in every for name in facts)
    for name, number in exist.items():
        if number < len(every):
            yield "there is " + name, share(number, len(every))
    repeats = 0
    for cities in whole:
        odd = [split_reason(r.why[0])[0] for records in cities.values()
               for r in records if r.how == "anomaly"]
        repeats += len(odd) - len(set(odd))
    yield "repeats of an oddity", "%.2f a history" % (repeats / seeds)


def main():
    parser = argparse.ArgumentParser(prog="python3 -m histgen.tests.survey")
    parser.add_argument("seeds", nargs="?", type=int, default=200)
    parser.add_argument("--check", action="store_true",
                        help="put each history through the checker instead")
    parser.add_argument("--descent", action="store_true",
                        help="only the figures about descent")
    parser.add_argument("--data", metavar="DIR", default=helpers.REAL,
                        help="other content files, for --descent")
    args = parser.parse_args()
    if args.check:
        print("%d seeds, %d with faults" % (args.seeds, check_seeds(
            helpers.real_content(), range(args.seeds))))
        return
    if not args.descent:
        with_loud = list(_column(helpers.real_content(), args.seeds))
        quiet = list(_column(helpers.real_content("loud"), args.seeds))
        for i, (name, figure) in enumerate(with_loud):
            other = quiet[i][1] if i < len(quiet) else ""
            print("%-24s %-22s %s" % (name, figure, other))
    for name, figure in _descent(content_module.load(args.data), args.seeds):
        print("%-24s %s" % (name, figure))


if __name__ == "__main__":
    main()
