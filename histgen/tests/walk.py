"""Goes through every combination of the facts that a trait's clauses read.

Each combination is built as a small history: city 1 with the facts read
through 'prev', and city 2 with the rest. Then the real weigh() is asked for
the odds in city 2, or, to see a first city, with no city 1 at all.

Values that nothing here tells apart are tried once: if a trait's clauses ask
of the ruler only whether it is the temple, then the king, the elders and the
merchants all give the same odds, and one of them stands for the three.

A thing whose clauses start from a bound name, such as a find's 'old', is
walked in city 2, with each name bound to a thing of city 1. A name that a
clause asks about bare ('last:absent') is tried unbound too.

The fall reads so many facts that even so there are millions of combinations.
tally() counts them without listing them: reasons that share no fact cannot
affect each other, so each such part is walked alone and the results are added.
"""
import copy
import itertools
from collections import Counter
from dataclasses import dataclass

from histgen.choose import Asking, Draw, State, conditions_hold, weigh
from histgen.model import HistoryError, Record


def paths_of(conditions):
    for condition in conditions:
        yield condition.path
        if condition.other:
            yield condition.other


def _far(past, path):
    """Whether a path read with past reads a fact of the city before."""
    return past or path.start not in ("own", "city")


def facts_read(content, trait):
    """(is it of the city before, kind, Trait) for each fact read.

    A fact that has a 'when' brings in the facts which that reads.
    """
    found = []
    todo = list(paths_of(trait.when))
    for clause in trait.clauses:
        todo += list(paths_of(clause.conditions))
        if clause.path:
            todo.append(clause.path)
    bound = content.outside.names.get(trait.kind, {})
    todo = [(_far(False, path), path) for path in todo]
    while todo:
        before, path = todo.pop(0)
        if (path.start not in ("own", "city", "prev")
                and path.start not in bound) or path.group >= 0:
            raise ValueError("this walk cannot follow %s" % path.text)
        if any(step.move == "fact" for step in path.steps[:-1]):
            raise ValueError("this walk cannot follow %s" % path.text)
        if path.trait is None:
            continue
        if path.trait is trait and not before:
            continue        # another number of a repeated trait
        item = (before, path.kind, path.trait)
        if any(item[:2] == f[:2] and item[2] is f[2] for f in found):
            continue
        found.append(item)
        todo += [(_far(before, p), p)
                 for p in paths_of(path.trait.when)]
    return found


def _values(trait):
    """Every value, and None for a fact that may be missing."""
    missing = [None] if trait.when else []
    if trait.fixed and not trait.options:
        return ["there", None]      # code works it out, if it can
    if trait.type == "int":
        return [str(option.low) for option in trait.options] + missing
    return [option.id for option in trait.options] + missing


def _key(content, city, kind):
    """The key of the only thing of a kind in a city."""
    if kind == "city":
        return "city/%d" % city
    single = content.things[kind].single
    return "city/%d/%s" % (city, kind if single else kind + "/1")


def _state(content, cities):
    state = State(content, 0)
    state.add(Record("world", 0, "thing", "world", "fixed"))
    for city in cities:
        state.add(Record("city/%d" % city, city, "thing", "city", "fixed",
                         "world"))
        for kind, thing in content.things.items():
            if thing.parent == "city":
                state.add(Record(_key(content, city, kind), city, "thing",
                                 kind, "fixed", "city/%d" % city))
    for city in cities:
        for kind, thing in content.things.items():
            if kind != "world":
                for trait in thing.traits:
                    state.settled.add((_key(content, city, kind), trait.name))
                for child in thing.children:
                    state.settled.add((_key(content, city, kind), child))
    return state


def _asking(content, city, trait, names=None):
    own = _key(content, city, trait.kind)
    return Asking(own + "/" + trait.name, own, "", trait.kind, trait.name,
                  city, names=names or {})


def _bindings(content, trait):
    """Each way the names bound for the trait's kind may stand."""
    bound = content.outside.names.get(trait.kind, {})
    bare = {c.path.start for _, c, _ in _conditions(trait, [])
            if not c.path.steps and c.path.start in bound}
    ways = [[(name, _key(content, 1, kind))] + [(name, "")] * (name in bare)
            for name, kind in bound.items()]
    return [dict(way) for way in itertools.product(*ways)]


def _record(content, fact, value, city):
    """What gives a fact a value in a city, or in the one before it."""
    past, kind, trait = fact
    at = city - 1 if past else city
    own = _key(content, at, kind)
    return Record(own + "/" + trait.name, at, "fact", trait.name, "roll", own,
                  value)


def _records(content, facts, city):
    """For each fact, the record of every value that it may have."""
    return [{value: _record(content, fact, value, city)
             for value in _values(fact[2]) if value is not None}
            for fact in facts]


def _conditions(trait, facts):
    """(is it asked of the city before, Condition, Trait whose it is) for all
    that matters."""
    for condition in trait.when:
        yield False, condition, trait
    for clause in trait.clauses:
        for condition in clause.conditions:
            yield False, condition, trait
    for past, _, fact in facts:
        for condition in fact.when:
            yield past, condition, fact


def groups(content, trait, facts):
    """For each fact read, lists of values that nothing here tells apart."""
    asked = list(_conditions(trait, facts))
    names = _bindings(content, trait)[0]
    result = []
    for fact in facts:
        def about(past, path):
            return path is not None and path.trait is fact[2] and (
                _far(past, path)) == fact[0]

        # A value that is compared with another fact, or taken over as it is,
        # is only like itself.
        whole = any(about(False, c.path) for c in trait.clauses) or any(
            c.other and (about(past, c.path) or about(past, c.other))
            for past, c, _ in asked)
        alike = {}
        for value in _values(fact[2]):
            mark = value
            if value is not None and not whole:
                state = _state(content, [1, 2])
                state.add(_record(content, fact, value, 2))
                mark = tuple(
                    conditions_hold(state, _asking(
                        content, 1 if past else 2, whose,
                        names if whose is trait else None), [c]) is not None
                    for past, c, whose in asked if about(past, c.path))
            alike.setdefault(mark, []).append(value)
        result.append(list(alike.values()))
    return result


def _weigh(state, asking, trait, taken, known):
    """weigh() for what is not taken, or None if nothing is left.

    known, if it is not None, keeps the odds of every option by what is true
    of the earlier numbers; only the options that are taken still differ. Its
    entry "asked" lists the conditions that look at them.
    """
    left = [o for o in trait.options if o.id not in taken]
    try:
        if known is None:
            return weigh(state, asking, trait, left)
        mark = tuple(
            conditions_hold(state, asking, condition) is not None
            for condition in known["asked"])
        if mark not in known:
            known[mark] = weigh(state, asking, trait, trait.options)
    except HistoryError as error:
        if "nothing is left" not in str(error):
            raise
        return None
    full = known[mark]
    draw = Draw([r for r in full.rows if r.option.id not in taken], full.free)
    return draw if draw.total() else None


def _numbers(state, asking, trait, values, known, number=1, taken=()):
    """The draws of one combination: one, or one after another if the trait
    repeats, after each way the earlier ones may have gone."""
    if trait.repeats:
        asking = copy.copy(asking)
        asking.key = "%s/%s/%d" % (asking.own, trait.name, number)
        asking.number = number
    draw = _weigh(state, asking, trait, taken, known)
    yield values + taken, draw
    if draw is not None and number < trait.high:
        for row in draw.rows:
            if row.weight > 0:
                state.add(Record(asking.key, asking.city, "fact", trait.name,
                                 "derived", asking.own, row.option.id))
                yield from _numbers(state, asking, trait, values, known,
                                    number + 1, taken + (row.option.id,))
                # The state belongs to this combination, so it can be undone.
                del state.by_key[state.records.pop().key]


def _with(empty, records, values):
    """A copy of a state that has no facts yet, with these. records is what
    _records() gave. This is made for every combination, so it has to be
    quick."""
    new = State.__new__(State)
    new.__dict__.update(empty.__dict__)
    more = [some[value] for some, value in zip(records, values)
            if value is not None]
    new.records = empty.records + more
    new.by_key = dict(empty.by_key)
    for record in more:
        new.by_key[record.key] = record
    return new


def _cases(content, trait):
    """(facts read, number of the city, bound names): a first city, and a
    later one.

    A later city is another case even if only 'prev:absent' asks about it.
    """
    facts = facts_read(content, trait)
    if content.outside.names.get(trait.kind):
        for names in _bindings(content, trait):
            yield facts, 2, names
        return
    yield [f for f in facts if not f[0]], 1, {}
    if any(path.start == "prev" for _, condition, _ in _conditions(
            trait, facts) for path in paths_of([condition])) or any(
                c.path and c.path.start == "prev" for c in trait.clauses):
        yield facts, 2, {}


def _whens(content, facts, city):
    """(place in facts, 'when', Asking) of those that may be missing."""
    return [(at, fact[2].when, _asking(
        content, city - 1 if fact[0] else city, fact[2]))
        for at, fact in enumerate(facts) if fact[2].when]


def _reads(facts, past, paths):
    """The places in facts of what these paths read."""
    return {at for at, fact in enumerate(facts) for p in paths
            if p.trait is fact[2] and _far(past, p) == fact[0]}


def _states(content, facts, tried, empty, whens):
    """(values, state) of each combination of the values tried in which every
    fact is there exactly where its own 'when' holds. Most combinations are
    not like that, so what a 'when' says of the few facts that it reads is
    asked once."""
    # The newest city there is has the facts that are not of the one before.
    records = _records(content, facts, len(empty.things("world", "city")))
    rules = [(sorted({at} | _reads(facts, facts[at][0],
                                   list(paths_of(when)))),
              {}, at, when, asking) for at, when, asking in whens]
    for values in itertools.product(*tried):
        for places, known, at, when, asking in rules:
            mark = tuple([values[place] for place in places])
            if mark not in known:
                known[mark] = (conditions_hold(_with(
                    empty, records, values), asking, when) is None) == (
                        values[at] is None)
            if not known[mark]:
                break
        else:
            yield values, _with(empty, records, values)


def draws(content, trait, whole=False):
    """(values, Draw) for each combination; None if the draw is empty.

    whole: try every value, even those that make no difference. It finds
    nothing more, and is here for a test to prove that.
    """
    # What is sure, or taken from another number, is not a matter of weights.
    direct = whole or not trait.repeats or any(
        c.sure or (c.path and c.path.trait is trait) for c in trait.clauses)
    asked_of_itself = [[condition] for clause in trait.clauses
                       for condition in clause.conditions if any(
                           p.trait is trait for p in paths_of([condition]))]
    for chosen, city, names in _cases(content, trait):
        if whole:
            tried = [_values(f[2]) for f in chosen]
        else:
            tried = [[alike[0] for alike in group]
                     for group in groups(content, trait, chosen)]
        empty = _state(content, range(1, city + 1))
        asking = _asking(content, city, trait, names)
        for values, state in _states(content, chosen, tried, empty,
                                     _whens(content, chosen, city)):
            if conditions_hold(state, asking, trait.when) is None:
                continue
            known = None if direct else {"asked": asked_of_itself}
            yield from _numbers(state, asking, trait, values, known)


@dataclass
class Tally:
    """What a walk found: how many combinations, how many of them left one
    option or none, one that left none, and the ids of the reasons that hold
    in all."""
    combinations: int
    single: int
    none: int
    example: object
    always: set


def _parts(facts, trait):
    """[(places in facts, clauses, whether the trait's 'when' is here)]: no
    fact is in two parts, and each clause and each 'when' reads the facts of
    one part only."""
    def places(past, conditions, path=None):
        return _reads(facts, past, list(paths_of(conditions))
                      + ([path] if path else []))

    parts = []
    for some, clauses, when in (
            [(places(False, c.conditions, c.path), [c], False)
             for c in trait.clauses]
            + [(places(fact[0], fact[2].when) | {at}, [], False)
               for at, fact in enumerate(facts)]
            + [(places(False, trait.when), [], True)]):
        apart = []
        for part in parts:
            if some & part[0]:
                some, clauses = some | part[0], part[1] + clauses
                when = when or part[2]
            else:
                apart.append(part)
        parts = apart + [(some, clauses, when)]
    return [(sorted(some), clauses, when) for some, clauses, when in parts]


def _situations(content, city, trait, names):
    """[(options taken, Asking, record of what was taken)]: how a draw may
    stand. A fact that comes once has one; of two numbers, the second comes
    after any option."""
    asking = _asking(content, city, trait, names)
    if not trait.repeats:
        return [((), asking, None)]
    both = [copy.copy(asking), copy.copy(asking)]
    for number, one in enumerate(both, 1):
        one.key, one.number = "%s/%d" % (asking.key, number), number
    return [((), both[0], None)] + [
        ((option.id,), both[1], Record(
            both[0].key, city, "fact", trait.name, "derived", asking.own,
            option.id)) for option in trait.options]


def _live(options, mark, taken):
    """The options left in a draw, if this speaks for and against them."""
    return [option.id for option, (weight, reason) in zip(options, mark)
            if option.id not in taken and option.weight + weight > 0
            and (reason or option.free)]


def _named(fact):
    """How 'cannot' names a fact: by its trait, or, for one of an older
    thing, as kind>trait."""
    past, kind, trait = fact
    return "%s>%s" % (kind, trait.name) if past else trait.name


def tally(content, trait, cannot=()):
    """Count what draws() would give, for a trait that has no clause that is
    'sure' and comes at most twice.

    cannot lists facts of a city that never meet, as dicts; a fact of an
    older thing that a bound name stands for is called kind>trait. They are
    left out where one clause or 'when' ties them together; elsewhere they
    are counted, since there it makes no difference that they can't meet.
    """
    if trait.high > 2 or any(c.sure for c in trait.clauses):
        raise ValueError("%s has to be walked with draws()" % trait.name)
    total = Tally(0, 0, 0, None, {c.id for c in trait.clauses})
    # In this draw every option stays, so that all that fired can be read.
    options = [copy.copy(o) for o in trait.options]
    for option in options:
        option.weight, option.free = 1 << 20, True
    for facts, city, names in _cases(content, trait):
        groups_ = groups(content, trait, facts)
        empty = _state(content, range(1, city + 1))
        stands = _situations(content, city, trait, names)
        # For each situation (weight, whether anything speaks for it) of each
        # option -> how many combinations come to that, and one of them.
        sums = {(((0, False),) * len(options),) * len(stands): (1, ())}
        always = [set() for _ in stands]
        for places, clauses, when in _parts(facts, trait):
            part = copy.copy(trait)
            part.clauses = clauses
            chosen = [facts[at] for at in places]
            whens = _whens(content, chosen, city)
            found, holds = {}, [{c.id for c in clauses} for _ in stands]
            for values, state in _states(content, chosen, [
                    [alike[0] for alike in groups_[at]] for at in places],
                                         empty, whens):
                here = {_named(fact): value for fact, value
                        in zip(chosen, values)
                        if not fact[0] or fact[1] != "city"}
                if any(facts_.items() <= here.items() for facts_ in cannot):
                    continue
                if when and conditions_hold(state, stands[0][1],
                                            trait.when) is None:
                    continue
                marks = []
                for n, (taken, asking, record) in enumerate(stands):
                    if record is not None:
                        state.by_key[record.key] = record
                    rows = weigh(state, asking, part, options).rows
                    holds[n] &= {f.clause.id for row in rows
                                 if row.option.id not in taken
                                 for f in row.fired}
                    marks.append(tuple((sum(f.weight for f in row.fired),
                                        any(f.weight > 0 for f in row.fired))
                                       for row in rows))
                many, example = found.get(tuple(marks), (0, values))
                found[tuple(marks)] = (many + 1, example)
            for ids, more in zip(always, holds):
                ids |= more
            added = {}
            for one, (many, example) in sums.items():
                for other, (times, values) in found.items():
                    marks = tuple(tuple((a[0] + b[0], a[1] or b[1])
                                        for a, b in zip(x, y))
                                  for x, y in zip(one, other))
                    before, first = added.get(marks, (0, example + values))
                    added[marks] = (before + many * times, first)
            sums = added
        for marks, (many, example) in sums.items():
            first = _live(trait.options, marks[0], ())
            for n, (taken, _, _) in enumerate(stands):
                if taken and taken[0] not in first:
                    continue
                live = len(_live(trait.options, marks[n], taken))
                total.always &= always[n]
                total.combinations += many
                total.single += many * (live == 1)
                total.none += many * (live == 0)
                if live == 0:
                    total.example = total.example or example + taken
    return total


def is_anchor(content, trait):
    """Whether two oddities of this trait, for different options, are possible
    in every city, whatever its roots and whatever came before it.

    Only one option can be the usual one, so one of the two is always left.
    """
    local = copy.copy(trait)
    local.clauses = [oddity for oddity in trait.oddities if all(
        path.start != "prev" for path in paths_of(oddity.conditions))]
    facts = facts_read(content, local)
    asking = _asking(content, 1, trait)
    empty, records = _state(content, [1]), _records(content, facts, 1)
    for values in itertools.product(*[_values(f[2]) for f in facts]):
        state = _with(empty, records, values)
        if len({oddity.option for oddity in local.clauses if conditions_hold(
                state, asking, oddity.conditions) is not None}) < 2:
            return False
    return True


def made_loud(content, trait):
    """The trait as it is at worst: every clause against an option that rests
    on a root of the city counted three times, and none in favour."""
    trait = copy.copy(trait)
    trait.clauses = [copy.copy(c) for c in trait.clauses]
    for clause in trait.clauses:
        if clause.weight < 0 and any(
                path.trait and path.trait.root and path.start != "prev"
                for path in paths_of(clause.conditions)):
            clause.weight *= 3
    return trait
