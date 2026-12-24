"""What the years of many histories come to, and what goes with them.

The survey prints these figures, and test_histories.py holds them to their
limits over 1,000 histories. Everything is counted in whole numbers, so that
parts can be added up. These have a mark:

    never       histories in which a pair of data/never.txt meets. None may.
    order       at least 85%. A reader sees two layers of one history, at least
                four apart, with only their metal, signs, chase, money and kind
                of writing, and says which is older. Guessing gives 50%.
    backwards   8 to 20%. The share of neighbours of which the older city has
                the better metal.
    rulers      at least 40% of their deeds rest first on the city below, and
                in at most 15% of histories three rulers have the same reason.
    coin        at least 85% of histories have a city that pays in coin, and in
                at least 65% the newest does.
"""
import os
from collections import Counter

from histgen import years
from histgen.model import MAX_CITIES, split_reason
from histgen.rulers import KING
from histgen.things import FIND, WORK
from histgen.tests import helpers

NEVER = os.path.join(helpers.DATA, "never.txt")
AGES = ("early",) + years.AGES
DEED = KING + "/deed"
# What a reader of 'order' goes by, the oldest first. Two that are as old as
# each other stand together.
RANKS = {"metal": (("stone",), ("copper",), ("bronze",), ("iron",)),
         "signs": (("pictures",), ("strokes",), ("letters",)),
         "chase": (("foot",), ("asses",), ("chariots",), ("riders",)),
         "money": (("barley", "silver", "wool", "shells", "tokens"),
                   ("coin",)),
         "writing": (("counters",), ("clay", "stone"), ("ink",))}
LOSABLE = ("metal", "writing", "signs", "chase")
FAR = 4                 # layers apart, for that reader
# What has no business in an age, and the first age that may have it.
FIRST = {("metal", "copper"): "early", ("metal", "bronze"): "bronze",
         ("metal", "iron"): "iron", ("writing", "clay"): "signs",
         ("writing", "stone"): "signs", ("writing", "ink"): "letters",
         ("signs", "letters"): "letters", ("money", "silver"): "bronze",
         ("prize", "silver"): "bronze", ("money", "coin"): "coin",
         ("prize", "coin"): "coin", ("chase", "asses"): "bronze",
         ("chase", "chariots"): "horses", ("chase", "riders"): "iron",
         ("flock", "horses"): "horses"}
AFTER = -200            # the last city should have fallen by this year


class City:
    """What time decides in one city, and the reasons of all its facts."""

    def __init__(self, content, city, records):
        self.value, self.ids, self.why, self.how = {}, set(), {}, {}
        self.found = {}         # a find's key, less the city -> its reasons
        own = "city/%d/" % city
        for r in records:
            self.ids.update(split_reason(reason)[0]
                            for reason in r.why + r.against)
            name = r.key[len(own):]
            trait = content.locate(r.key).trait
            if trait is None:
                self.found[name] = r.why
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
        kind = ""
        if item.startswith("find:"):
            item = item[len("find:"):].replace("found:", "")
            kind = FIND
        name, equals, option = item.partition("=")
        if not equals:
            there &= name in content.clauses or name in content.oddities
            continue
        if name == "made" or kind and name == "kind":
            kind, name = WORK, "what"
        elif kind and name == "last":
            name = "use"
        kind, _, trait = (kind + "/" + name if kind else name).rpartition("/")
        found = content.trait(kind or "city", trait)
        if found is None or option not in ["*"] + [
                o.id for o in found.options]:
            raise ValueError("never.txt: there is no %s" % item)
    return there


def _ids(reasons):
    return {split_reason(reason)[0] for reason in reasons}


def finds(cities, n):
    """For each find of a city, what never.txt may ask of it as 'find:'."""
    found = []
    value = cities[n].value
    for name in sorted(cities[n].found):
        if not name.startswith(FIND + "/"):
            continue
        origin = value[name + "/origin"]
        maker = int(origin.split("/")[1])
        old = cities[n - 1].value if n > 1 else {}
        last_use = [old[k[:-len("origin")] + "use"] for k, v in old.items()
                    if k.startswith(FIND + "/") and k.endswith("/origin")
                    and v == origin]
        found.append({"use": value[name + "/use"],
                      "ids": _ids(cities[n].why[name + "/use"]),
                      "found": _ids(cities[n].found[name]),
                      "kind": cities[maker].value["work/what"],
                      "last": (last_use or [None])[0]})
    return found


def _holds_of_find(find, item):
    name, equals, option = item.partition("=")
    if name.startswith("found:"):
        return name[len("found:"):] in find["found"]
    if not equals:
        return name in find["ids"]
    return find.get(name) == option


def holds(cities, n, item, find=None):
    if item.startswith("!"):
        return not holds(cities, n, item[1:], find)
    if item.startswith("find:"):
        return find is not None and _holds_of_find(find, item[len("find:"):])
    if item.startswith("prev."):
        return n > 1 and holds(cities, n - 1, item[len("prev."):])
    if item.startswith("older."):
        return any(holds(cities, m, item[len("older."):])
                   for m in range(1, n))
    name, equals, option = item.partition("=")
    if not equals:
        return name in cities[n].ids
    if name == "made":
        name = WORK + "/what"
    value = cities[n].value.get(name)
    return value is not None and option in ("*", value)


def _row_holds(cities, n, row):
    if not any(item.startswith("find:") for item in row):
        return all(holds(cities, n, item) for item in row)
    # Each 'find:' asks of the same find.
    return any(all(holds(cities, n, item, find) for item in row)
               for find in finds(cities, n))


def denials(cities, rows):
    """The rows that hold in some city, each once."""
    return [row for row in rows if any(
        _row_holds(cities, n, row) for n in range(1, len(cities)))]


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
        _count_things(content, count, cities)
        _count_rulers(count, cities)
    return count


def rank(city, name):
    """How new something of a city is, or None if it has no such thing."""
    value = city.value.get(name)
    return next((n for n, some in enumerate(RANKS[name]) if value in some),
                None)


def is_worse(content, cities, n, name):
    """Whether a city lacks what the one before it had, or has it in an older
    kind."""
    now, before = (cities[m].value.get(name) for m in (n, n - 1))
    return None not in (now, before) and content.trait("city", name).is_loss(
        now, before)


def newer(one, other):
    """1 if the plain reader takes the first city for the newer one, -1 for
    the older one, and 0 if there is nothing to tell them apart."""
    score = 0
    for name in RANKS:
        a, b = rank(one, name), rank(other, name)
        if a is not None and b is not None:
            score += (a > b) - (a < b)
    return (score > 0) - (score < 0)


def _count_things(content, count, cities):
    for n, city in enumerate(cities[1:], 1):
        value = city.value
        for name in ("metal", "writing", "chase"):
            if name in value:
                count["there " + name] += 1
                count["%s %s" % (name, value[name])] += 1
        count["layer metal %d %s" % (n, value["metal"])] += 1
        count.update("too early: %s=%s" % item for item, age in FIRST.items()
                     if value.get(item[0]) == item[1]
                     and AGES.index(value["age"]) < AGES.index(age))
        if value["age"] == "coin":
            for name in ("money", "prize"):
                count["coin as " + name] += value.get(name) == "coin"
        for other in cities[n + FAR:]:
            count["ordered"] += 2
            count["ordered right"] += 1 + newer(other, city)
        if n > 1:
            for name in LOSABLE:
                if is_worse(content, cities, n, name):
                    count["lost " + name] += 1
                    clause = content.clauses.get(split_reason(
                        (city.why[name] or [""])[0])[0])
                    if clause is None or not clause[1].lost:
                        count["lost without a line %s=%s" % (
                            name, value[name])] += 1
            count["backwards"] += is_worse(content, cities, n, "metal")
    count["oldest can be read"] += "signs" in cities[1].value
    coin = [city.value["money"] == "coin" for city in cities[1:]]
    count["coin somewhere"] += any(coin)
    count["coin in the newest"] += coin[-1]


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


def looks_back(cities, n):
    """Whether the first reason for its ruler's deed names the city below."""
    deed = cities[n].why.get(DEED)
    return deed is not None and any(key.startswith("city/%d/" % (n - 1))
                                    for key in split_reason(deed[0])[1])


def _count_rulers(count, cities):
    first = Counter()
    for n, city in enumerate(cities[1:], 1):
        if DEED not in city.value:
            continue
        first[split_reason(city.why[DEED][0])[0]] += 1
        count["rulers"] += 1
        count["deed " + city.value[DEED]] += 1
        count["looks back"] += looks_back(cities, n)
    count["one reason of three"] += max(first.values(), default=0) >= 3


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
    yield "metal, from the number", share(sum(
        commonest(count, "layer metal %d " % n)[1]
        for n in range(1, MAX_CITIES + 1)), count["cities"])
    for name in ("metal", "writing", "chase"):
        found = [item for item in sorted(count)
                 if item.startswith(name + " ")]
        yield name, ", ".join("%s %s" % (
            item[len(name) + 1:], share(count[item], count["there " + name]))
            for item in found)
    yield "which is older", "order: %s" % share(count["ordered right"],
                                                count["ordered"])
    yield "backwards", share(count["backwards"], count["settled"])
    yield "a city pays in coin", "%s of histories; the newest: %s" % (
        share(count["coin somewhere"], seeds),
        share(count["coin in the newest"], seeds))
    yield "coin, in its age", "as money: %s, as prize: %s" % tuple(
        share(count["coin as " + name], count["age coin"])
        for name in ("money", "prize"))
    yield "rulers", "%.1f a history, %s look back; three with one reason in " \
        "%s of histories" % (
            count["rulers"] / seeds,
            share(count["looks back"], count["rulers"]),
            share(count["one reason of three"], seeds))
    for option in content.trait(KING, "deed").options:
        yield "  " + option.id, share(count["deed " + option.id],
                                      count["rulers"])
