"""What the years of many histories come to.

The survey prints these figures, and test_histories.py holds them to their
limits over 1,000 histories. Everything is counted in whole numbers, so that
parts can be added up.

    never       histories in which a pair of data/never.txt meets. None may.
"""
import os
from collections import Counter

from histgen import years
from histgen.model import MAX_CITIES, split_reason
from histgen.tests import helpers

NEVER = os.path.join(helpers.DATA, "never.txt")
AGES = ("early",) + years.AGES
KING = "king/"
AFTER = -200            # the last city should have fallen by this year


class City:
    """What time decides in one city, and the reasons of all its facts."""

    def __init__(self, content, city, records):
        self.value, self.ids, self.why, self.how = {}, set(), {}, {}
        own = "city/%d/" % city
        for r in records:
            self.ids.update(split_reason(reason)[0]
                            for reason in r.why + r.against)
            name = r.key[len(own):]
            trait = content.locate(r.key).trait
            if trait is None:
                continue
            option = trait.option_for(r.value) if trait.options else None
            self.value[name] = option.id if option else r.value
            self.why[name], self.how[name] = r.why, r.how


def cities_of(content, history):
    """The City of each number; 0 is what the world has."""
    found = [[] for _ in range(MAX_CITIES + 1)]
    for record in history.records:
        found[record.city].append(record)
    return [City(content, n, records) for n, records in enumerate(found)]


# The table of what may never meet


def never():
    """[(one thing, another)] of the table."""
    rows = []
    with open(NEVER, encoding="utf-8") as f:
        for line in f:
            line = line.split("#")[0].split(" : ")[0].strip()
            if line:
                rows.append(tuple(line.split(" + ")))
    return rows


def can_fail(content, row):
    """Whether both things of a row are in the content files. Raises
    ValueError if it asks for a fact that they don't have."""
    there = True
    for item in row:
        item = item.lstrip("!").replace("prev.", "").replace("older.", "")
        name, equals, option = item.partition("=")
        if not equals:
            there &= name in content.clauses or name in content.oddities
            continue
        kind, trait = ("king", name[len(KING):]) if name.startswith(
            KING) else ("city", name)
        found = content.trait(kind, trait)
        if found is None or option not in ["*"] + [
                o.id for o in found.options]:
            raise ValueError("never.txt: there is no %s" % item)
    return there


def holds(cities, n, item):
    if item.startswith("!"):
        return not holds(cities, n, item[1:])
    if item.startswith("prev."):
        return n > 1 and holds(cities, n - 1, item[len("prev."):])
    if item.startswith("older."):
        return any(holds(cities, m, item[len("older."):])
                   for m in range(1, n))
    name, equals, option = item.partition("=")
    if not equals:
        return name in cities[n].ids
    value = cities[n].value.get(name)
    return value is not None and option in ("*", value)


def denials(cities, rows):
    """The rows that hold in some city, each once."""
    return [row for row in rows if any(
        all(holds(cities, n, item) for item in row)
        for n in range(1, len(cities)))]


# Counting


def counts(content, seeds):
    """Counter for the histories of these seeds."""
    count, rows = Counter(), never()
    for seed in seeds:
        cities = cities_of(content, helpers.history(content, seed))
        count["histories"] += 1
        denied = denials(cities, rows)
        count["denied"] += bool(denied)
        count.update("never " + " + ".join(row) for row in denied)
        _count_years(count, cities)
    return count


def _count_years(count, cities):
    last = int(cities[-1].value["fell"])
    count["late"] += last > AFTER
    count["fell %d" % last] += 1
    for n, city in enumerate(cities[1:], 1):
        value = city.value
        count["cities"] += 1
        count["age " + value["age"]] += 1
        count["layer %d %s" % (MAX_CITIES + 1 - n, value["age"])] += 1
        count["stood " + value["stood"]] += 1
        if n > 1:
            count["settled"] += 1
            count["settlers %s %s" % (value["settlers"], value["empty"])] += 1


# Printing


def share(some, of):
    return "%.1f%%" % (100 * some / of) if of else "-"


def commonest(count, start):
    """(name, number) of the largest count whose name starts so; the first by
    name, if there are several."""
    found = sorted((-number, name[len(start):]) for name, number
                   in count.items() if name.startswith(start))
    return found[0][1], -found[0][0]


def last_falls(count):
    """The years of the last fall in all histories, in order."""
    return sorted(int(name[len("fell "):]) for name in count
                  if name.startswith("fell ") for _ in range(count[name]))


def ages_by_layer(count):
    """[(layer, its commonest age, in how many histories)]"""
    return [(layer,) + commonest(count, "layer %d " % layer)
            for layer in range(1, MAX_CITIES + 1)]


def figures(content, count):
    """(name, figure) pairs."""
    seeds = count["histories"]
    rows = never()
    yield "never.txt", "%s of histories; %d pairs that can fail, %d that " \
        "name what is gone" % (
            share(count["denied"], seeds),
            sum(can_fail(content, row) for row in rows),
            sum(not can_fail(content, row) for row in rows))
    for row in rows:
        number = count["never " + " + ".join(row)]
        if number:
            yield "  " + " + ".join(row), share(number, seeds)
    falls = last_falls(count)
    yield "last fall", "%d to %d, median %d; after %d: %s" % (
        falls[0], falls[-1], falls[len(falls) // 2], AFTER,
        share(count["late"], seeds))
    yield "ages", ", ".join("%s %s" % (age, share(count["age " + age],
                                                  count["cities"]))
                            for age in AGES)
    yield "commonest age by layer", ", ".join(
        "%d %s %s" % (layer, age, share(number, seeds))
        for layer, age, number in ages_by_layer(count))
