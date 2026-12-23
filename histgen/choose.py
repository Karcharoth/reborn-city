"""choose(): the only way anything in a history is decided.

State is the history so far. weigh() adds up the clauses that hold and gives a
Draw: every option with its weight and what put it there. The generator rolls
on a Draw, the checker compares one with a file, and why prints one.
"""
from dataclasses import dataclass, field

from histgen.content import Option, Thing
from histgen.model import (MAX_WHY, HistoryError, Record, is_number,
                           make_reason)
from histgen.rng import stream


# How much more a reason counts if it rests on a loud root of its city.
LOUDER = 3

# The chance that a city's anomaly is taken at a trait that may be odd: this
# many in one more than the number of such traits still to come, itself among
# them.
ODD_HERE = 3


class State:
    """The records so far, and which questions have been answered.

    settled holds (key of a thing, name of a trait or kind) pairs: whether that
    fact or those things exist is known. It is only ever asked, never listed.
    world has the words of this history, once names.world_of() was asked.
    """

    def __init__(self, content, seed):
        self.content = content
        self.seed = seed
        self.world = None
        self.records = []
        self.by_key = {}
        self.children = {}      # (key, kind) -> keys of things, in order
        self.settled = set()

    def add(self, record):
        self.records.append(record)
        self.by_key[record.key] = record
        if record.what == "thing":
            self.children.setdefault((record.of, record.trait), []).append(
                record.key)

    def value(self, key):
        """A fact that has to be there."""
        if key not in self.by_key:
            raise HistoryError("%s is needed and is missing" % key)
        return self.by_key[key].value

    def things(self, parent, kind):
        return self.children.get((parent, kind), [])


@dataclass
class Asking:
    """What is being decided, for the paths of its clauses to start from."""
    key: str
    own: str                # the thing itself, or the one the fact is about
    parent: str             # the thing that own belongs to
    kind: str               # the kind of own
    name: str               # the trait or kind being decided
    city: int
    number: int = 0         # number of the fact, if its trait repeats
    names: dict = field(default_factory=dict)   # bound names -> key or ""


@dataclass
class Fired:
    clause: object
    weight: int
    keys: list


@dataclass
class Row:
    option: Option
    weight: int
    fired: list


@dataclass
class Draw:
    rows: list
    free: bool              # chance alone may decide it
    other: object = None    # f(value): may it be set, though it has no row?

    def row(self, value, trait=None):
        """The row a value belongs to, or None. A value that may be set all
        the same gets one of its own, which is not among the others."""
        option = trait.option_for(value) if trait and trait.options else None
        wanted = option.id if option else value
        for row in self.rows:
            if row.option.id == wanted:
                return row
        if self.other and self.other(value):
            return Row(Option(value, 1, (), free=True), 1, [])
        return None

    def total(self):
        return sum(row.weight for row in self.rows)

    def outcome(self, row):
        """The fields won, total, how and why if this row wins."""
        # sorted() keeps the file order of clauses of equal weight.
        helped = sorted([f for f in row.fired if f.weight > 0],
                        key=lambda f: -f.weight)
        reasons = sum(f.weight for f in helped)
        derived = not self.free or 2 * reasons >= row.weight
        return {"won": row.weight, "total": self.total(),
                "how": "derived" if derived else "roll",
                "why": [make_reason(f.clause.id, f.keys)
                        for f in helped[:MAX_WHY]]}


class NothingLeft(HistoryError):
    """Every option of a draw has come to nothing."""


class _Missing:
    """A path that led nowhere: thing is what lacks the next step."""

    def __init__(self, thing):
        self.thing = thing


def _start(state, asking, path, candidate):
    """The key a path starts from, or "" if that stands for nothing."""
    if path.start == "own":
        return asking.own
    if path.start == "city":
        return "city/%d" % asking.city
    if path.start == "prev":
        key = "city/%d" % (asking.city - 1)
        return key if key in state.by_key else ""
    if path.start == "world":
        return "world"
    if path.start == "it":
        return candidate
    if path.start not in asking.names:
        raise HistoryError("nothing is bound to '%s' for %s"
                           % (path.start, asking.key))
    return asking.names[path.start]


def _guard(state, asking, thing, name):
    """Stop if a fact of this city is read before its turn.

    Otherwise it would only look missing, for ever. Other numbers of what is
    being decided now are fair to ask about.
    """
    if (thing, name) in state.settled:
        return
    if asking.number and (thing, name) == (asking.own, asking.name):
        return
    if thing == asking.parent and name == asking.kind:
        return
    if state.by_key[thing].city == asking.city:
        raise HistoryError("%s reads %s of %s before it is decided"
                           % (asking.key, name, thing))


def _group(state, asking, path, candidate):
    """The things that '*' may mean in this path, lowest number first."""
    at = _start(state, asking, path, candidate)
    for step in path.steps[:path.group]:
        if not at:
            return []
        at = _move(state, asking, at, step, "")
        if isinstance(at, _Missing):
            return []
        if step.move == "fact":
            at = state.by_key[at].value
    if not at:
        return []
    kind = path.steps[path.group].name
    _guard(state, asking, at, kind)
    found = state.things(at, kind)
    if at == asking.parent and kind == asking.kind:
        # Only things with lower numbers than the one being decided about.
        if asking.own in found:
            found = found[:found.index(asking.own)]
    return list(found)


def _move(state, asking, at, step, anyone):
    """Take one step from the thing at. Gives a key or a _Missing."""
    if step.move == "city":
        return "city/%d" % state.by_key[at].city
    if step.number == "*" and step.move == "thing":
        return anyone
    _guard(state, asking, at, step.name)
    key = at + "/" + step.name
    if step.number == "#":
        key += "/%d" % asking.number
    elif step.number:
        key += "/" + step.number
    return key if key in state.by_key else _Missing(at)


def _follow(state, asking, path, candidate, anyone):
    """The keys of what a path reaches: several only if it ends in '*'.

    Gives a _Missing if it reaches nothing.
    """
    at = _start(state, asking, path, candidate)
    if not at:
        return _Missing("city/%d" % asking.city)
    last = len(path.steps) - 1
    for i, step in enumerate(path.steps):
        if path.many and i == last:
            _guard(state, asking, at, step.name)
            high = state.content.trait(path.kind, step.name).high
            keys = ["%s/%s/%d" % (at, step.name, n)
                    for n in range(1, high + 1)]
            keys = [k for k in keys if k in state.by_key]
            return keys or _Missing(at)
        found = _move(state, asking, at, step, anyone)
        if isinstance(found, _Missing) or i == last:
            return found if isinstance(found, _Missing) else [found]
        at = state.by_key[found].value if step.move == "fact" else found
    return [at]


def _compare(op, trait, left, right):
    if trait.type == "int":
        left, right = int(left), int(right)
        if op == "<=":
            return left <= right
        if op == ">=":
            return left >= right
    return (left == right) == (op == "=")


def _holds(state, asking, condition, candidate, anyone):
    """The keys that make a condition true, or None if it is false."""
    path, trait = condition.path, condition.path.trait
    if condition.plain:
        # For speed only: what follows would give the same.
        at, name = _start(state, asking, path, candidate), path.steps[0].name
        if not at:
            return None
        if (at, name) not in state.settled:
            _guard(state, asking, at, name)
        record = state.by_key.get(at + "/" + name)
        if record is None or (record.value == condition.literal) != (
                condition.op == "="):
            return None
        return [record.key]
    found = _follow(state, asking, path, candidate, anyone)
    if condition.op == "absent":
        return [found.thing] if isinstance(found, _Missing) else None
    if condition.op == "present":
        if isinstance(found, _Missing):
            return None
        # As for "absent", the thing that was asked and not what it has.
        return [state.by_key[found[0]].of if path.steps else found[0]]
    if isinstance(found, _Missing):
        return None
    if condition.other:
        others = _follow(state, asking, condition.other, candidate, anyone)
        if isinstance(others, _Missing):
            return None
        for key in found:
            for other in others:
                if _compare(condition.op, trait, state.by_key[key].value,
                            state.by_key[other].value):
                    return [key, other]
        return None
    band = None
    if trait.type == "int":
        band = [o for o in trait.options if o.id == condition.literal]
    for key in found:
        value = state.by_key[key].value
        if band:
            inside = band[0].low <= int(value) <= band[0].high
            if inside == (condition.op == "="):
                return [key]
        elif _compare(condition.op, trait, value, condition.literal):
            return [key]
    return None


def conditions_hold(state, asking, conditions, candidate=""):
    """The keys a list of conditions rests on, or None if any is false.

    The keys are in the order of the lines, without repeats.
    """
    keys = []
    for condition in conditions:
        # For speed only: what follows would give the same.
        if not condition.plain:
            break
        found = _holds(state, asking, condition, candidate, "")
        if found is None:
            return None
        keys += found
    else:
        return list(dict.fromkeys(keys))
    anyones = [""]
    for condition in conditions:
        if condition.plain:
            continue
        path, other = condition.path, condition.other
        if path.group < 0 and other is not None:
            path = other
        if path.group >= 0:
            anyones = _group(state, asking, path, candidate)
            break
    for anyone in anyones:
        keys = []
        for condition in conditions:
            found = _holds(state, asking, condition, candidate, anyone)
            if found is None:
                break
            keys.extend(found)
        else:
            return list(dict.fromkeys(keys))
    return None


def _fire(state, asking, trait, clause, options):
    """The options a clause speaks for here, each with the keys it rests on."""
    if clause.option == "*":
        result = []
        for option in options:
            keys = conditions_hold(state, asking, clause.conditions, option.id)
            if keys is not None:
                result.append((option, keys))
        return result
    first = []
    wanted = clause.option
    if clause.path:
        found = _follow(state, asking, clause.path, "", "")
        if isinstance(found, _Missing):
            return []
        first = found
        wanted = state.by_key[found[0]].value
        if trait.options:
            option = trait.option_for(wanted)
            wanted = option.id if option else ""
    for option in options:
        if option.id == wanted:
            keys = conditions_hold(state, asking, clause.conditions)
            if keys is not None:
                return [(option, first + [k for k in keys if k not in first])]
            break
    return []


class _Index:
    """For speed only: the clauses of an owner by their first condition. Most
    ask first whether one fact has one value, so that value says at once which
    of them may hold."""

    def __init__(self, clauses):
        self.clauses = clauses
        self.rest = []      # places of the clauses that ask something else
        self.asked = {}     # (start, fact) -> {value: places}, a Path of it
        for place, clause in enumerate(clauses):
            first = clause.conditions[0] if clause.conditions else None
            if (first is None or not first.plain or first.op != "="
                    or first.path.start == "it"):
                self.rest.append(place)
                continue
            key = first.path.start, first.path.steps[0].name
            values, _ = self.asked.setdefault(key, ({}, first.path))
            values.setdefault(first.literal, []).append(place)

    def may_hold(self, state, asking):
        """The clauses worth asking about, in the order of the file."""
        places = list(self.rest)
        for (_, name), (values, path) in self.asked.items():
            at = _start(state, asking, path, "")
            if not at:
                continue
            if (at, name) not in state.settled:
                _guard(state, asking, at, name)
            record = state.by_key.get(at + "/" + name)
            if record is not None and record.value in values:
                places += values[record.value]
        places.sort()
        return [self.clauses[place] for place in places]


def _may_hold(state, asking, owner):
    if owner.index is None or owner.index.clauses is not owner.clauses:
        owner.index = _Index(owner.clauses)
    return owner.index.may_hold(state, asking)


def weigh(state, asking, owner, options):
    """Add up every clause that holds. Raises HistoryError if nothing is left.

    owner is the Trait or Thing that has the clauses. A clause that rests on a
    loud root of the city counts LOUDER times, for or against.
    """
    content = state.content
    loud = content.loud_keys(state.by_key, asking.city)
    trait = None if isinstance(owner, Thing) else owner
    rows = [Row(option, 0, []) for option in options]
    sure = None
    for clause in _may_hold(state, asking, owner):
        for option, keys in _fire(state, asking, trait, clause, options):
            for row in rows:
                if row.option is option:
                    break
            weight = clause.weight
            if loud and content.made_louder(owner, clause, keys, loud):
                weight *= LOUDER
            row.fired.append(Fired(clause, weight, keys))
            if clause.sure:
                if sure is not None and sure is not option:
                    raise HistoryError("%s: two clauses are sure of different "
                                       "options" % asking.key)
                sure = option
    for row in rows:
        weight = row.option.weight + sum(f.weight for f in row.fired)
        reason = row.option.free or any(f.weight > 0 for f in row.fired)
        if weight > 0 and reason and (sure is None or row.option is sure):
            row.weight = weight
    draw = Draw(rows, trait is not None and trait.free)
    if draw.total() == 0:
        raise NothingLeft("nothing is left in the draw for %s of %s"
                          % (asking.name, asking.parent
                             if trait is None else asking.own))
    return draw


def existence(thing):
    """The two options of a thing that may or may not exist."""
    return [Option("yes", 0, thing.where),
            Option("no", thing.no, thing.where, free=True)]


class Streams:
    """The random streams of one history. Each may be opened only once."""

    def __init__(self, seed):
        self.seed = seed
        self.opened = set()

    def open(self, name):
        if name in self.opened:
            raise HistoryError("the stream %s is opened twice" % name)
        self.opened.add(name)
        return stream(self.seed, name)


def choose(streams, key, trait, draw, forced=None):
    """Pick a value. Gives the value and its row.

    trait is None for a thing, whose value is "yes" or "no". A forced value
    replaces the roll and nothing else.
    """
    if forced is not None:
        row = None
        if trait is None or trait.type != "int" or is_number(forced):
            row = draw.row(forced, trait)
        if row is None or row.weight == 0:
            raise HistoryError("%s cannot be '%s' in this city"
                               % (key, forced))
        return forced, row
    option = streams.open(key).weighted(
        [(row.option, row.weight) for row in draw.rows])
    row = [r for r in draw.rows if r.option is option][0]
    if trait is not None and trait.type == "int":
        value = streams.open(key + "#value").between(option.low, option.high)
        return str(value), row
    return option.id, row


def chosen_record(asking, trait, draw, value, row):
    """The record of a choice."""
    return Record(key=asking.key, city=asking.city,
                  what="thing" if trait is None else "fact",
                  of=asking.parent if trait is None else asking.own,
                  trait=asking.name, value="" if trait is None else value,
                  **draw.outcome(row))


# The anomaly of a city


@dataclass
class Odd:
    """An oddity that is possible here, and what it would go against."""
    oddity: object
    keys: list
    asking: Asking
    trait: object
    draw: Draw              # what the trait's own clauses give
    usual: Row              # the heaviest row of that


def anomaly_key(own):
    """What the choice of a city's anomaly is called: its stream, and the key
    to set it by."""
    return own + "#anomaly"


def weigh_oddities(state, asking, trait):
    """Every Odd that is possible for a trait here, in the order of the file:
    its conditions hold, and its option is not the usual one."""
    found, usual = [], None
    for oddity in trait.oddities:
        keys = conditions_hold(state, asking, oddity.conditions)
        if keys is None:
            continue
        if usual is None:
            draw = weigh(state, asking, trait, trait.options)
            heaviest = max(row.weight for row in draw.rows)
            usual = [r for r in draw.rows if r.weight == heaviest][0]
        if oddity.option != usual.option.id:
            found.append(Odd(oddity, keys, asking, trait, draw, usual))
    return found


def choose_oddity(streams, own, trait, odds, left, forced=None):
    """Pick one Odd for this trait, or None to leave it an ordinary fact.

    left counts the traits of the city that may still be odd, this one
    included. The last of them has to take the anomaly. Before it the chance
    is ODD_HERE in left + 1, so that it is certain at the last but one, if
    anything is possible there. forced is the id of an oddity, or None; the
    anomaly waits for the trait that it belongs to.
    """
    last = left == 1
    if forced is not None:
        for odd in odds:
            if odd.oddity.id == forced:
                return odd
        if last or any(o.id == forced for o in trait.oddities):
            raise HistoryError("%s cannot be '%s': that is not possible "
                               "there, or its fact is set too"
                               % (anomaly_key(own), forced))
        return None
    if not odds:
        return None
    if not last and streams.open("%s/%s#odd" % (own, trait.name)).below(
            left + 1) >= ODD_HERE:
        return None
    return streams.open(anomaly_key(own)).weighted(
        [(odd, odd.oddity.weight) for odd in odds])


def odd_record(odds, odd):
    """The record of an anomaly."""
    return Record(key=odd.asking.key, city=odd.asking.city, what="fact",
                  of=odd.asking.own, trait=odd.trait.name,
                  value=odd.oddity.option, how="anomaly",
                  won=odd.oddity.weight,
                  total=sum(o.oddity.weight for o in odds),
                  why=[make_reason(odd.oddity.id, odd.keys)],
                  expected=odd.usual.option.id,
                  against=odd.draw.outcome(odd.usual)["why"])
