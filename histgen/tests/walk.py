"""Goes through every combination of the facts that a trait's clauses read.

Each combination is built as a small history: city 1 with the facts read
through 'prev', and city 2 with the rest. Then the real weigh() is asked for
the odds in city 2, or, to see a first city, with no city 1 at all.
"""
import itertools

from histgen.choose import Asking, State, conditions_hold, weigh
from histgen.model import Record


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
        item = (before, path.kind, path.trait)
        if any(item[:2] == f[:2] and item[2] is f[2] for f in found):
            continue
        found.append(item)
        todo += [(before or p.start == "prev", p)
                 for p in paths_of(path.trait.when)]
    return found


def _values(trait):
    if trait.type == "int":
        return [str(option.low) for option in trait.options]
    return [option.id for option in trait.options]


def _key(content, city, kind):
    """The key of the only thing of a kind in a city."""
    if kind == "city":
        return "city/%d" % city
    single = kind in content.outside.single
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


def draws(content, trait):
    """Every Draw that a derived trait can have, one for each combination."""
    facts = facts_read(content, trait)
    here = [f for f in facts if not f[0]]
    before = [f for f in facts if f[0]]
    for chosen, city in [(here, 1)] + ([(facts, 2)] if before else []):
        for values in itertools.product(*[_values(f[2]) for f in chosen]):
            state = _state(content, range(1, city + 1))
            for (past, kind, fact), value in zip(chosen, values):
                at = city - 1 if past else city
                own = _key(content, at, kind)
                state.add(Record(own + "/" + fact.name, at, "fact", fact.name,
                                 "roll", own, value))
            # A combination in which a fact has a value although its own
            # 'when' fails cannot happen; nor can one the trait is not in.
            if not all(conditions_hold(
                    state, _asking(content, city - 1 if past else city, fact),
                    fact.when) is not None for past, _, fact in chosen):
                continue
            asking = _asking(content, city, trait)
            if conditions_hold(state, asking, trait.when) is None:
                continue
            yield values, weigh(state, asking, trait, trait.options)
