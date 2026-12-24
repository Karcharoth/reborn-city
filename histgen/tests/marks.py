"""What a reader without a mind can hear in the names of many histories.

The survey prints these figures. Each city gets a list of up to 13 names: its
own, and four each of men, women and gods. Five figures have a mark, which is
judged over seeds 0 to 199:

    sorting     at least 93%. A reader learns letter pairs from 6 names of each
                of two cities of different stocks in one history, and sorts the
                next 6 of each. Guessing gives 50%.
    kinship     at least 85%. From three lists of one stock it picks that of
                the city this tongue grew from. The other two are from other
                histories. Guessing gives 33%. It shows that kin share words,
                not that one came from the other.
    descent     at least 55%. Among the older cities of the same stock in a
                history, is the one whose names are nearest also one of those
                fewest changes away? Guessing gives 29%.
    of cousins  at least 45%. The same, only where the tongue is a cousin of
                the last one. Who always says "the latest" is never right.
    endings     at most 40%. The share of a city's names that end in its
                commonest last two letters.

Everything is counted in whole numbers, so that parts can be added up. Only the
reader itself uses logarithms: this measures, and generates nothing.
"""
import functools
from collections import Counter
from dataclasses import dataclass
from math import log

from histgen import names
from histgen.rng import stream
from histgen.tests import helpers
from histgen.words import split

FEW = (0, 1, 2, 5, 9)       # a city, two men, a woman and a god
MILLION = 10 ** 6


@dataclass
class City:
    number: int
    stock: str
    speech: str
    kin: int                # the number of the city, or 0
    line: tuple             # its changes of sound since the oldest tongue
    kept: bool
    name: tuple
    list: list


def cities_of(history, content):
    """The City of each number, in order."""
    state, found = names.state_of(history, content), []
    lists = names.bare(history, content)
    for number, some in enumerate(lists, 1):
        own = "city/%d/" % number
        key = own + names.TONGUE
        kin = state.by_key.get(key + "/kin")
        speech = state.by_key.get(key + "/speech")
        found.append(City(
            number, state.value(key + "/stock"),
            speech.value if speech else "",
            int(kin.value.split("/")[1]) if kin else 0,
            names.line(state, key),
            state.value(own + "named-for") == names.KEPT,
            split(some[0]), [split(name) for name in some]))
    return found


def _sounds(name):
    edge = ("#",) + name + ("#",)
    return list(zip(edge, edge[1:])) + [(x,) for x in name]


def _learn(some):
    count = Counter(s for name in some for s in _sounds(name))
    return count, sum(count.values()) + 60


def _score(learnt, name):
    count, total = learnt
    return sum(log((count[s] + .3) / total) for s in _sounds(name))


def sorted_right(one, other):
    """Learn from the first 6 names of each city, then sort the next 6. Gives
    how many are right, and of how many."""
    learnt = [_learn(some[:6]) for some in (one, other)]
    right = tried = 0
    for side, some in enumerate((one, other)):
        for name in some[6:12]:
            right += _score(learnt[side], name) > _score(learnt[1 - side],
                                                         name)
            tried += 1
    return right, tried


def far(one, other):
    """How unlike two lists are: the sum, over the names of one, of the least
    unlikeness to a name of the other."""
    return sum(min(_unlike(a, b) for b in other) for a in one)


# The same pairs of names are compared again and again: work each out once.
_unlike = functools.lru_cache(maxsize=1 << 20)(names.unlike)


def few(city):
    return [city.list[i % len(city.list)] for i in FEW]


def changes_between(one, other):
    """How many recorded changes lie between two tongues of one stock."""
    same = 0
    while (same < min(len(one), len(other)) and one[same] == other[same]):
        same += 1
    return len(one) + len(other) - 2 * same


def descent(city, before):
    """(older cities of this stock, those fewest changes away), or None if
    there is nothing to choose."""
    kin = [x for x in before if x.stock == city.stock]
    steps = [changes_between(city.line, x.line) for x in kin]
    best = [x for x, n in zip(kin, steps) if n == min(steps)]
    return None if len(best) == len(kin) else (kin, best)


class Lists:
    """cities_of() the histories of the first seeds, made when asked for."""

    def __init__(self, content, seeds):
        self.content, self.seeds, self.made = content, seeds, {}

    def __getitem__(self, seed):
        if seed not in self.made:
            self.made[seed] = cities_of(helpers.history(self.content, seed),
                                        self.content)
        return self.made[seed]

    def rivals(self, seed, stock, r):
        """A city of this stock from each of the next two histories that have
        one, or fewer if there are none."""
        found = []
        for i in range(1, self.seeds):
            some = [c for c in self[(seed + i) % self.seeds]
                    if c.stock == stock]
            if some:
                found.append(r.pick(some))
            if len(found) == 2:
                break
        return found


def counts(content, seeds, some):
    """Counter for the histories 'some' out of the first seeds."""
    lists, count = Lists(content, seeds), Counter()
    for seed in some:
        cities, r = lists[seed], stream(seed, "marks")
        for city in cities:
            _count_city(count, city, cities, r)
            if city.kin:
                rivals = lists.rivals(seed, city.stock, r)
                if len(rivals) == 2:
                    near = far(city.list, cities[city.kin - 1].list)
                    count["kinship tried"] += 1
                    count["kinship"] += near < min(
                        far(city.list, x.list) for x in rivals)
    return count


def _count_city(count, city, cities, r):
    count["cities"] += 1
    ends = Counter(name[-2:] for name in city.list)
    count["endings"] += max(ends.values()) * MILLION // len(city.list)
    others = [x for x in cities if x.stock != city.stock]
    pairs = [("sorting", r.pick(others))] if others else []
    if city.kin:
        pairs.append(("sorting kin", cities[city.kin - 1]))
    for what, other in pairs:
        right, tried = sorted_right(city.list, other.list)
        count[what] += right
        count[what + " tried"] += tried
    before = cities[:city.number - 1]
    found = descent(city, before)
    if found:
        kin, best = found
        nearest = min(kin, key=lambda x: far(city.list, x.list))
        shown = min(kin, key=lambda x: far(few(city), few(x)))
        for where in ["descent"] + ["cousins"] * (city.speech == "cousin"):
            count[where + " tried"] += 1
            count[where] += nearest in best
            count[where + " few"] += shown in best
            count[where + " latest"] += kin[-1] in best
            count[where + " guess"] += len(best) * MILLION // len(kin)
    if city.kept:
        # Against all names but those that this one goes back to.
        last = city.number - 1
        back = [last]
        while cities[last - 1].kept:
            last -= 1
            back.append(last)
        source = names.unlike(city.name, cities[city.number - 2].name)
        count["kept"] += 1
        count["kept known"] += all(
            names.unlike(city.name, x.name) > source for x in before
            if x.number not in back)
    else:
        for other in before:
            if other.stock != city.stock:
                count["strangers"] += 1
                count["strangers alike"] += names.unlike(
                    city.name, other.name) <= names.ALIKE


def fact_counts(state, cities):
    """Counter of what the facts of one history came to."""
    count = Counter()
    for city in range(1, cities + 1):
        own = "city/%d/" % city
        facts = {r.key[len(own):]: r.value for r in state.records
                 if r.city == city and names.is_about_names(r)}
        for what in ("speech", "stock"):
            if "tongue/" + what in facts:
                count["%s %s" % (what, facts["tongue/" + what])] += 1
        for law in ("tongue/law", "tongue/law2"):
            if law in facts:
                count["change " + facts[law]] += 1
        count["named-for " + facts["named-for"]] += 1
        if "epithet" in facts:
            count["epithet " + facts["epithet"]] += 1
            if facts["epithet"] != names.PLAIN:
                count["epithets"] += 1
                count["epithets in the name"] += names.says_epithet(state,
                                                                    city)
        found = names.carried(state, city)
        if found is None:
            continue
        count["knew the old name"] += 1
        count["no use for it"] += found.name is None
        if facts["named-for"] == names.KEPT:
            count["cause word" if found.added else "cause swaps"
                  if found.swaps else "cause changes"] += 1
    return count


def _share(some, of):
    return "%.1f%%" % (100.0 * some / of) if of else "-"


def _of_kind(count, what):
    """(name, count) of all that begins so, the largest first."""
    return sorted([(name[len(what) + 1:], n) for name, n in count.items()
                   if name.startswith(what + " ")],
                  key=lambda item: (-item[1], item[0]))


def figures(count):
    """(name, figure) pairs from counts() and fact_counts()."""
    for name in ("sorting", "kinship", "descent", "cousins"):
        yield "names: " + name, "%s of %d" % (
            _share(count[name], count[name + " tried"]),
            count[name + " tried"])
        if name in ("descent", "cousins"):
            for what in ("few", "latest"):
                yield "  " + {"few": "by five names", "latest":
                              "by always the latest"}[what], _share(
                                  count["%s %s" % (name, what)],
                                  count[name + " tried"])
            yield "  by guessing", _share(count[name + " guess"],
                                          MILLION * count[name + " tried"])
    yield "names: endings", _share(count["endings"], MILLION * count["cities"])
    yield "names: sorting from kin", _share(count["sorting kin"],
                                            count["sorting kin tried"])
    yield "kept names, known again", _share(count["kept known"], count["kept"])
    yield "new names, alike by chance", _share(count["strangers alike"],
                                               count["strangers"])
    for what in ("speech", "stock", "change", "named-for", "epithet"):
        found = _of_kind(count, what)
        total = sum(n for _, n in found)
        yield "names: " + what, str(total)
        for name, n in found:
            yield "  " + name, _share(n, total)
    yield "epithets in the name", _share(count["epithets in the name"],
                                         count["epithets"])
    yield "knew the old name", str(count["knew the old name"])
    yield "  but had no use for it", _share(count["no use for it"],
                                            count["knew the old name"])
    kept = _of_kind(count, "cause")
    total = sum(n for _, n in kept)
    yield "what changed kept names", str(total)
    for name, text in (("changes", "the changes alone"),
                       ("word", "and 'old' or 'new' added"),
                       ("swaps", "and sounds swapped")):
        yield "  " + text, _share(count["cause " + name], total)
