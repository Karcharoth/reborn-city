"""Goes through every combination of the facts that a trait's clauses read.

Each combination is built as a small history: city 1 with the facts read
through 'prev', and city 2 with the rest. Then the real weigh() is asked for
the odds in city 2, or, to see a first city, with no city 1 at all.

Values that nothing here tells apart are tried once: if a trait's clauses ask
of the ruler only whether it is the temple, then the king, the elders and the
merchants all give the same odds, and one of them stands for the three.
"""
import copy
import itertools

from histgen.choose import Asking, Draw, State, conditions_hold, weigh
from histgen.model import HistoryError, Record


def paths_of(conditions):
    for condition in conditions:
        yield condition.path
        if condition.other:
            yield condition.other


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
    todo = [(path.start == "prev", path) for path in todo]
    while todo:
        before, path = todo.pop(0)
        if path.start not in ("own", "city", "prev") or path.group >= 0:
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
        todo += [(before or p.start == "prev", p)
                 for p in paths_of(path.trait.when)]
    return found


def _values(trait):
    """Every value, and None for a fact that may be missing."""
    missing = [None] if trait.when else []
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
    state = State(content)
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


def _asking(content, city, trait):
    own = _key(content, city, trait.kind)
    return Asking(own + "/" + trait.name, own, "", trait.kind, trait.name,
                  city)


def _add(state, content, fact, value, city):
    """Give a fact a value in a city, or in the one before it."""
    past, kind, trait = fact
    at = city - 1 if past else city
    own = _key(content, at, kind)
    if value is not None:
        state.add(Record(own + "/" + trait.name, at, "fact", trait.name,
                         "roll", own, value))


def _conditions(trait, facts):
    """(is it asked of the city before, Condition) for all that matters."""
    for condition in trait.when:
        yield False, condition
    for clause in trait.clauses:
        for condition in clause.conditions:
            yield False, condition
    for past, _, fact in facts:
        for condition in fact.when:
            yield past, condition


def groups(content, trait, facts):
    """For each fact read, lists of values that nothing here tells apart."""
    asked = list(_conditions(trait, facts))
    result = []
    for fact in facts:
        def about(past, path):
            return path is not None and path.trait is fact[2] and (
                past or path.start == "prev") == fact[0]

        # A value that is compared with another fact, or taken over as it is,
        # is only like itself.
        whole = any(about(False, c.path) for c in trait.clauses) or any(
            c.other and (about(past, c.path) or about(past, c.other))
            for past, c in asked)
        alike = {}
        for value in _values(fact[2]):
            mark = value
            if value is not None and not whole:
                state = _state(content, [1, 2])
                _add(state, content, fact, value, 2)
                mark = tuple(
                    conditions_hold(state, _asking(
                        content, 1 if past else 2, trait), [c]) is not None
                    for past, c in asked if about(past, c.path))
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


def _copy(state):
    """A state to add facts to. Nothing adds things to these."""
    new = copy.copy(state)
    new.records, new.by_key = list(state.records), dict(state.by_key)
    return new


def draws(content, trait, whole=False):
    """(values, Draw) for each combination; None if the draw is empty.

    whole: try every value, even those that make no difference. It finds
    nothing more, and is here for a test to prove that.
    """
    facts = facts_read(content, trait)
    # What is sure, or taken from another number, is not a matter of weights.
    direct = whole or not trait.repeats or any(
        c.sure or (c.path and c.path.trait is trait) for c in trait.clauses)
    asked_of_itself = [[condition] for clause in trait.clauses
                       for condition in clause.conditions if any(
                           p.trait is trait for p in paths_of([condition]))]
    here = [f for f in facts if not f[0]]
    # A later city is another case even if only 'prev:absent' asks about it.
    later = any(path.start == "prev" for _, condition in _conditions(
        trait, facts) for path in paths_of([condition])) or any(
            c.path and c.path.start == "prev" for c in trait.clauses)
    for chosen, city in [(here, 1)] + ([(facts, 2)] if later else []):
        if whole:
            tried = [_values(f[2]) for f in chosen]
        else:
            tried = [[alike[0] for alike in group]
                     for group in groups(content, trait, chosen)]
        empty = _state(content, range(1, city + 1))
        asking = _asking(content, city, trait)
        asked = [(value_at, fact[2].when, _asking(
            content, city - 1 if fact[0] else city, fact[2]))
            for value_at, fact in enumerate(chosen) if fact[2].when]
        for values in itertools.product(*tried):
            state = _copy(empty)
            for fact, value in zip(chosen, values):
                _add(state, content, fact, value, city)
            # A fact is there exactly where its own 'when' holds.
            if any((conditions_hold(state, its, when) is None)
                   != (values[at] is None) for at, when, its in asked):
                continue
            if conditions_hold(state, asking, trait.when) is None:
                continue
            known = None if direct else {"asked": asked_of_itself}
            yield from _numbers(state, asking, trait, values, known)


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
    empty = _state(content, [1])
    for values in itertools.product(*[_values(f[2]) for f in facts]):
        state = _copy(empty)
        for fact, value in zip(facts, values):
            _add(state, content, fact, value, 1)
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
