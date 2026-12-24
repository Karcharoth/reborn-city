"""What the things of many histories come to: what each city left, what the
cities above it found and did with it, and the custom.

descent_counts() in survey.py counts these with the rest, and test_histories.py
holds them to their limits over 1,000 histories. Counts are whole numbers, so
that parts can be added up; the figures are worked out from them. The marks:

    following   at least 80% of histories have a thing that is met in at
                least four layers running, its own included, with at least two
                uses, and no other thing that looks the same is met or made in
                between.
    use         at least 70%. A reader who has learnt from the first half of
                the histories is told, for a thing in the other half that was
                met in the city before, the city's facts, the thing and its
                last use, and picks the real use out of three. Guessing gives
                33%. Every pair of wrong uses is tried, so no dice are thrown.
    the city's share
                at least 10 points: the same reader over all finds, less one
                who is told the last use alone.
    last use    at least 50% of the uses of a thing met before rest first on
                its last use.
    below       at least 80%. A plain reader is shown three cities with the
                same fall, one of them the city below, and picks it by the
                lines that say what is the same underfoot and by the things
                carried up. The old heart's ruin is not shown.
    no reason   at most 5% of things are left without a reason.
"""
from collections import Counter
from math import log

from histgen.model import MAX_CITIES, split_reason
from histgen.things import FIND, WORK

USES = ("set-up", "put-to-work", "walled-in", "hacked", "hidden", "broken")
RUN = 4                 # layers running, for 'following'
# What the reader of 'use' is told of the city, besides the last use.
TOLD = ("settlers", "old-heart", "death", "wealth", "walls", "lesson",
        "ruler")
NOT_SHOWN = ("heart", "old-heart")      # for the reader of 'below'
NOTHING = "-"
LEAST_KEPT = 8          # cities in which the custom must mean something


class _City:
    """One city's things: what it made, as (kind, mark) or None, and its
    finds, as (origin city, use, first reason of the use, whether that rests
    on the use in the city before)."""

    def __init__(self, records):
        self.facts, self.made, self.finds = {}, None, []
        self.why = {}
        work = {}
        finds = {}
        for r in records:
            parts = r.key.split("/")
            if r.what != "fact":
                continue
            if len(parts) == 3:
                self.facts[parts[2]] = r.value
                self.why[parts[2]] = r.why
            elif parts[2] == WORK:
                work[parts[3]] = r
            elif parts[2] == FIND:
                finds.setdefault(int(parts[3]), {})[parts[4]] = r
            elif parts[2] == "fall" and parts[3] == "kind":
                self.facts["fall"] = r.value
        if "what" in work:
            self.made = (work["what"].value, work["mark"].value)
            self.work_why = work["what"].why
        for n in sorted(finds):
            use = finds[n]["use"]
            first = use.why[0] if use.why else ""
            self.finds.append((
                int(finds[n]["origin"].value.split("/")[1]), use.value,
                split_reason(first)[0] if first else "",
                any("/%s/" % FIND in key for key in split_reason(first)[1])
                if first else False))


def cities_of(by_city):
    """[None, city 1, ...] of what survey.by_city() gives."""
    return [None] + [_City(by_city.get(n, []))
                     for n in range(1, MAX_CITIES + 1)]


def _runs(cities):
    """(layers, uses, whether it can be told apart) for each thing met."""
    met = {}
    for n in range(1, MAX_CITIES + 1):
        for origin, use, _, _ in cities[n].finds:
            met.setdefault(origin, {})[n] = use
    found = []
    for origin in sorted(met):
        top, uses = origin, set()
        while top + 1 in met[origin]:
            top += 1
            uses.add(met[origin][top])
        look = cities[origin].made
        twin = any(cities[n].made == look for n in range(origin + 1, top + 1))
        twin |= any(cities[o].made == look and o != origin
                    for n in range(origin, top + 1)
                    for o, _, _, _ in cities[n].finds)
        found.append((top - origin + 1, len(uses), not twin))
    return found


def _rows(cities):
    """(what the reader of 'use' is told, the use, met before) of each find."""
    for n in range(2, MAX_CITIES + 1):
        before = {o: use for o, use, _, _ in cities[n - 1].finds}
        for origin, use, _, _ in cities[n].finds:
            last = before.get(origin, NOTHING)
            told = [cities[n].facts.get(name, NOTHING) for name in TOLD]
            told += [cities[n - 1].facts["fall"], last,
                     cities[origin].made[0]]
            yield told, use, last != NOTHING


def _told_as(told):
    """Each thing told, as (name, value), the pairs of the last use too."""
    names = TOLD + ("fall", "last", "kind")
    found = list(zip(names, told))
    last = told[names.index("last")]
    found.append(("last+settlers", last + " " + told[0]))
    found.append(("last+death", last + " " + told[2]))
    return found


def _below(cities_by_seed, seeds, seed, content, count):
    """The plain reader of 'below', in sixths: lines alone, and with things."""
    mine = cities_by_seed(seed)
    traits = [t for t in content.things["city"].traits
              if t.name not in NOT_SHOWN
              and (t.same or any(o.same for o in t.options))]
    for n in range(4, MAX_CITIES):
        fall = mine[n - 1].facts["fall"]
        candidates = [mine]
        for step in range(1, seeds):
            other = cities_by_seed((seed + step) % seeds)
            if other[n - 1].facts["fall"] == fall:
                candidates.append(other)
            if len(candidates) == 3:
                break
        if len(candidates) < 3:
            continue
        facts = mine[n].facts
        lines = [t.name for t in traits if t.name in facts
                 and t.same_for(facts[t.name])
                 and mine[n - 1].facts.get(t.name) == facts[t.name]]
        carried = Counter(mine[o].made for o, _, _, _ in mine[n].finds)
        by_lines, by_both = [], []
        for city in candidates:
            below = city[n - 1]
            have = Counter([city[o].made for o, _, _, _ in below.finds]
                           + [below.made])
            same = sum(below.facts.get(name) == facts[name]
                       for name in lines)
            by_lines.append(same)
            by_both.append(same - 3 * sum((carried - have).values()))
        count["below tried"] += 1
        for name, scores in (("lines", by_lines), ("both", by_both)):
            top = [s == max(scores) for s in scores]
            count["below " + name] += 6 * top[0] // sum(top)


def counts(content, histories, seeds, some):
    """Counter for the histories 'some' out of the first seeds. histories[seed]
    is what survey.by_city() gives. The reader of 'use' learns from the first
    half of the seeds and is tried on the rest."""
    made = {}

    def cities_by_seed(seed):
        if seed not in made:
            made[seed] = cities_of(histories[seed])
        return made[seed]

    count = Counter()
    for seed in some:
        cities = cities_by_seed(seed)
        count["histories"] += 1
        runs = _runs(cities)
        count["following any"] += any(
            layers >= RUN and uses > 1 for layers, uses, _ in runs)
        count["following"] += any(layers >= RUN and uses > 1 and apart
                                  for layers, uses, apart in runs)
        kept = 0
        for n in range(1, MAX_CITIES + 1):
            city = cities[n]
            count["cities"] += 1
            if city.made:
                count["made"] += 1
                count["made " + city.made[0]] += 1
                count["made without a reason"] += not city.work_why
                count["slab without writing"] += (
                    city.made[0] == "slab"
                    and city.facts["writing"] in ("none", "counters"))
            if n > 1:
                count["later cities"] += 1
                count["with a find"] += bool(city.finds)
                count["finds"] += len(city.finds)
                uses = [use for _, use, _, _ in city.finds]
                count["same use twice"] += len(uses) != len(set(uses))
                before = {o for o, _, _, _ in cities[n - 1].finds}
                for origin, use, _, rests in city.finds:
                    count["use " + use] += 1
                    if origin in before:
                        count["met before"] += 1
                        count["met before, resting on the last use"] += rests
                meaning = city.facts.get("meaning", NOTHING)
                count["meaning " + meaning] += 1
                kept += meaning not in ("gone", NOTHING)
            if "signs" in city.facts:
                count["signs"] += 1
                parent = city.facts.get("signs-from")
                count["signs with a parent"] += parent is not None
                if parent is not None:
                    older = cities[int(parent.split("/")[1])].facts
                    count["parent with later signs"] += (
                        _later(content, older.get("signs"),
                               city.facts["signs"]))
        count["custom kept in enough cities"] += kept >= LEAST_KEPT
        train = seed < seeds // 2
        for told, use, again in _rows(cities):
            if train:
                count["u base " + use] += 1
                for name, value in _told_as(told):
                    count["u %s=%s %s" % (name, value, use)] += 1
            else:
                count["u row %s|%s|%d" % ("|".join(told), use, again)] += 1
        _below(cities_by_seed, seeds, seed, content, count)
    return count


def _later(content, older, newer):
    """Whether the signs older are of a later kind than newer."""
    if older is None:
        return False
    signs = content.trait("city", "signs")
    return signs.option_for(older).rank > signs.option_for(newer).rank


def _score(count, told, use, only):
    base = count["u base " + use]
    score = log(base + 1)
    for name, value in _told_as(told):
        if only is None or name in only:
            score += log((count["u %s=%s %s" % (name, value, use)] + 0.5)
                         / (base + 3))
    return score


def use_reader(count, only=None):
    """(right over all finds, right over things met before), as fractions,
    of the reader of 'use'; only, if given, names all that it is told."""
    right = {True: 0.0, False: 0.0}
    tried = {True: 0, False: 0}
    for name, times in count.items():
        if not name.startswith("u row "):
            continue
        *told, use, again = name[len("u row "):].split("|")
        wrong = [u for u in USES if u != use]
        real = _score(count, told, use, only)
        others = {u: _score(count, told, u, only) for u in wrong}
        for i, one in enumerate(wrong):
            for other in wrong[i + 1:]:
                best = max(real, others[one], others[other])
                tops = [real, others[one], others[other]].count(best)
                hit = (real == best) / tops
                right[False] += times * hit
                tried[False] += times
                if again == "1":
                    right[True] += times * hit
                    tried[True] += times
    return (right[False] / max(tried[False], 1),
            right[True] / max(tried[True], 1))


def share(some, of):
    return 100 * some / of if of else 0.0


def figures(count):
    """(name, figure) pairs, and a dict of the marks for the tests."""
    seeds = count["histories"]
    every, before = use_reader(count)
    last_alone = use_reader(count, ("last",))
    marks = {
        "following": share(count["following"], seeds),
        "use": 100 * before,
        "the city's share": 100 * (every - last_alone[0]),
        "last use": share(count["met before, resting on the last use"],
                          count["met before"]),
        "below": share(count["below both"], 6 * count["below tried"]),
        "no reason": share(count["made without a reason"], count["made"])}
    lines = [
        ("following", "%.1f%% (any, alike or not: %.1f%%)" % (
            marks["following"], share(count["following any"], seeds))),
        ("use", "%.1f%% of things met before; %.1f%% of all" % (
            marks["use"], 100 * every)),
        ("  the city's share", "%.1f points; %.1f of things met before" % (
            marks["the city's share"], 100 * (before - last_alone[1]))),
        ("  resting on the last use", "%.1f%%" % marks["last use"]),
        ("below", "%.1f%% (by the lines alone %.1f%%)" % (
            marks["below"], share(count["below lines"],
                                  6 * count["below tried"]))),
        ("things without a reason", "%.1f%%" % marks["no reason"]),
        ("things", ", ".join("%s %.1f%%" % (kind, share(
            count["made " + kind], count["made"])) for kind in KINDS)),
        ("uses", ", ".join("%s %.1f%%" % (use, share(
            count["use " + use], count["finds"])) for use in USES)),
        ("finds", "%.1f of 14 cities have one; %.2f a city, %.2f in each "
         "that has one" % (count["with a find"] / max(seeds, 1),
                           count["finds"] / max(count["later cities"], 1),
                           count["finds"] / max(count["with a find"], 1))),
        ("custom", "means something in %d or more cities in %.1f%% of "
         "histories; %s" % (LEAST_KEPT, share(
             count["custom kept in enough cities"], seeds), ", ".join(
                 "%s %.1f%%" % (name[len("meaning "):], share(
                     count[name], count["later cities"]))
                 for name in sorted(count) if name.startswith("meaning ")))),
        ("signs with a parent", "%.1f%%" % share(count["signs with a parent"],
                                                 count["signs"]))]
    return lines, marks


KINDS = ("slab", "idol", "basin", "duck", "coffin", "jar")
