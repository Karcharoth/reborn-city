"""Figures over many histories. Run it from the repo root to print them:

    python3 -m histgen.tests.survey [seeds]

The second column of figures is for the same seeds with no root loud.

To put every history through the file and the checker instead (the tests do
this for 200 seeds only; 1,000 take over a minute):

    python3 -m histgen.tests.survey --check [seeds]
"""
import os
import sys
import tempfile
from collections import Counter

from histgen import rawfile
from histgen.check import check
from histgen.generate import SOURCES, Walk, generate
from histgen.choose import (Streams, choose, choose_oddity, chosen_record,
                            odd_record)
from histgen.content import LOUD, QUIET
from histgen.model import CODE, MAX_CITIES, History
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

        def decide_odd(own, odds):
            odd = choose_oddity(streams, own, odds)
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


def main():
    args = [a for a in sys.argv[1:] if a != "--check"]
    seeds = int(args[0]) if args else 200
    if len(args) < len(sys.argv) - 1:
        print("%d seeds, %d with faults" % (seeds, check_seeds(
            helpers.real_content(), range(seeds))))
        return
    with_loud = list(_column(helpers.real_content(), seeds))
    quiet = list(_column(helpers.real_content("loud"), seeds))
    for i, (name, figure) in enumerate(with_loud):
        other = quiet[i][1] if i < len(quiet) else ""
        print("%-24s %-22s %s" % (name, figure, other))


if __name__ == "__main__":
    main()
