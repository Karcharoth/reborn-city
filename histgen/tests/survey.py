"""Figures over many histories. Run it from the repo root to print them:

    python3 -m histgen.tests.survey [seeds]

To put every history through the file and the checker instead (the tests do
this for 200 seeds only; 1,000 take over a minute):

    python3 -m histgen.tests.survey --check [seeds]
"""
import os
import sys
import tempfile
from collections import Counter

from histgen import content as content_module
from histgen import rawfile
from histgen.check import check
from histgen.generate import SOURCES, Walk, generate
from histgen.choose import Streams, choose, chosen_record
from histgen.model import MAX_CITIES
from histgen.tests import helpers


class Survey:
    """Counts over the cities of a range of seeds.

    values      trait -> Counter of options (bands, for numbers)
    draws       derived trait -> how many decisions
    single      derived trait -> how many had one option in the draw
    neighbours  pairs of neighbouring cities -> facts shared, facts compared
    strangers   the same for cities at the same depth from different seeds
    """

    def __init__(self, content, seeds):
        self.content = content
        self.cities = 0
        self.values = {}
        self.draws = Counter()
        self.single = Counter()
        self.clauses = Counter()
        self.neighbours = [0, 0]
        self.strangers = [0, 0]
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
            if not (trait.root or trait.chance):
                self.draws[name] += 1
                live = sum(1 for r in draw.rows if r.weight > 0)
                self.single[name] += live == 1
                derived.setdefault(asking.city, {})[name] = row.option.id
            return record

        Walk(self.content, SOURCES, decide).run(range(1, MAX_CITIES + 1))
        self.cities += MAX_CITIES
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


def main():
    args = [a for a in sys.argv[1:] if a != "--check"]
    seeds = int(args[0]) if args else 200
    content = content_module.load(helpers.REAL)
    if len(args) < len(sys.argv) - 1:
        print("%d seeds, %d with faults"
              % (seeds, check_seeds(content, range(seeds))))
        return
    survey = Survey(content, range(seeds))
    for trait, counts in survey.values.items():
        if trait in ("name", "late"):
            continue
        print("%-11s %s" % (trait, "  ".join(
            "%s %.1f" % (option, survey.percent(trait, option))
            for option, _ in counts.most_common())))
    draws, single = sum(survey.draws.values()), sum(survey.single.values())
    print("only one option: %.2f%% of %d derived draws; %s"
          % (100.0 * single / draws, draws, dict(survey.single)))
    for name in ("neighbours", "strangers"):
        shared, compared = getattr(survey, name)
        print("%s share %.1f%% of their derived facts"
              % (name, 100.0 * shared / compared))
    never = [c for c in content.clauses if c not in survey.clauses]
    print("clauses: %d; never a reason: %s" % (len(content.clauses), never))


if __name__ == "__main__":
    main()
