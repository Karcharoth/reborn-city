"""Makes a history: the world, then each city from the oldest to the newest.

walk() is the order of decisions, and follows the content files. The generator
gives it a function that rolls; the checker gives it one that looks each record
up in a file. Neither knows the order for itself.
"""
from dataclasses import dataclass, field

from histgen.choose import (Asking, State, Streams, anomaly_key, choose,
                            choose_oddity, chosen_record, conditions_hold,
                            existence, odd_record, weigh, weigh_oddities)
from histgen.content import Option
from histgen.model import (CODE, MAX_CITIES, MAX_KEY, MAX_RECORDS, MAX_VALUE,
                           History, HistoryError, Record, size)

FIRST_YEAR = -3500
YEARS_APART = 220


@dataclass
class Sources:
    """What code decides. Each function may read only earlier records.

    slots   kind -> f(state, parent key): which numbers may exist, in rising
            order, each with the names bound for it: [(1, {"old": key})].
            Without one there is a single slot, number 1.
    options (kind, trait) -> f(state, asking): the candidates, as a list of
            (value, weight)
    fixed   (kind, trait) -> f(state, asking): the list of values of a fixed
            fact: none, one, or several if it repeats
    """
    slots: dict = field(default_factory=dict)
    options: dict = field(default_factory=dict)
    fixed: dict = field(default_factory=dict)


def _unused_names(state, asking):
    used = [r.value for r in state.records
            if r.trait == "name" and r.of.startswith("city/")]
    trait = state.content.trait("city", "name")
    return [(o.id, o.weight) for o in trait.options if o.id not in used]


def _founded(state, asking):
    late = int(state.value(asking.own + "/late"))
    return [str(FIRST_YEAR + YEARS_APART * (asking.city - 1) + late)]


def _fell(state, asking):
    return [str(int(state.value(asking.own + "/founded"))
                + int(state.value(asking.own + "/stood")))]


SOURCES = Sources(
    options={("city", "name"): _unused_names},
    fixed={("city", "founded"): _founded, ("city", "fell"): _fell})


class Walk:
    """Goes through every decision in order.

    decide(asking, trait, draw, fixed) is called for each. For a choice, draw
    is the Draw; for anything fixed it is None and fixed is the record. trait
    is None for a thing. It returns the record to keep, or None.

    Only where the content has traits that may be odd, decide_odd(own, odds)
    is called once in each city, straight after its loud roots. odds is what
    weigh_oddities() found possible. It returns the record of the anomaly; its
    trait is then passed over when its turn comes. This is the one exception
    to the order of the files. by_hand holds the keys that are set by hand.
    """

    def __init__(self, content, sources, decide, decide_odd=None, by_hand=()):
        self.content = content
        self.sources = sources
        self.decide = decide
        self.decide_odd = decide_odd
        self.by_hand = by_hand
        self.state = State(content)
        self.names = {}         # key of a thing -> names bound for it
        self.at = "world"       # the key being decided, for messages

    def run(self, cities):
        """cities is a list of city numbers in rising order."""
        self.city(0)
        for number in cities:
            self.city(number)

    def city(self, number):
        for what, thing, rest in self.content.order:
            here = self.content.in_city(thing.name) == (number > 0)
            if thing.sealed or not here:
                continue
            if what == "block":
                for parent in self.parents(thing, number):
                    self.block(thing, parent, number,
                               [t for t in rest if not t.sealed])
            elif not rest.sealed:
                for key in self.every(thing.name, number):
                    self.trait(rest, key, number, self.names[key])

    def every(self, kind, number):
        """Keys of all things of a kind in this city, in order."""
        return [r.key for r in self.state.records
                if r.what == "thing" and r.trait == kind and r.city == number]

    def parents(self, thing, number):
        if thing.name == "world":
            return [""]
        if thing.name == "city":
            return ["world"]
        return self.every(thing.parent, number)

    def slots(self, thing, parent, city):
        """(key, bound names) of each thing that may exist under a parent."""
        if thing.name == "world":
            return [("world", {})]
        if thing.name == "city":
            return [("city/%d" % city, {})]
        source = self.sources.slots.get(thing.name)
        slots = source(self.state, parent) if source else [(1, {})]
        key = parent + "/" + thing.name
        if thing.single:
            if len(slots) > 1:
                raise HistoryError("there can be only one %s" % key)
            return [(key, names) for _, names in slots]
        return [("%s/%d" % (key, n), names) for n, names in slots]

    def ask(self, asking, trait, draw, fixed):
        return self.keep(self.decide(asking, trait, draw, fixed))

    def anomaly(self, own, city):
        self.at = anomaly_key(own)
        odds = weigh_oddities(self.state, own, city, self.by_hand)
        record = self.keep(self.decide_odd(own, odds))
        if record is not None:
            self.state.settled.add((own, record.trait))

    def keep(self, record):
        if record is not None:
            if size(record.key) > MAX_KEY:
                raise HistoryError("the key %s is too long" % record.key)
            if size(record.value) > MAX_VALUE:
                raise HistoryError("the value of %s is too long" % record.key)
            if len(self.state.records) >= MAX_RECORDS:
                raise HistoryError("the history has too many records")
            self.state.add(record)
        return record

    def block(self, thing, parent, city, traits):
        for key, names in self.slots(thing, parent, city):
            self.at = key
            asking = Asking(key, key, parent, thing.name, thing.name, city,
                            names=names)
            if thing.fixed:
                record = self.ask(asking, None, None, Record(
                    key=key, city=city, what="thing", of=parent,
                    trait=thing.name, how="fixed"))
            else:
                draw = weigh(self.state, asking, thing, existence(thing))
                record = self.ask(asking, None, draw, None)
            if record is not None:
                self.names[key] = names
                for trait in traits:
                    self.trait(trait, key, city, names)
        self.state.settled.add((parent, thing.name))

    def trait(self, trait, own, city, names):
        key = self.at = own + "/" + trait.name
        if trait.may_be_odd and key in self.state.by_key:
            return
        parent = self.state.by_key[own].of
        asking = Asking(key, own, parent, trait.kind, trait.name, city,
                        names=names)
        if conditions_hold(self.state, asking, trait.when) is not None:
            if trait.fixed:
                self.fixed_facts(trait, asking)
            else:
                self.chosen_facts(trait, asking)
        self.state.settled.add((own, trait.name))
        if trait is self.content.odd_after:
            self.anomaly(own, city)

    def numbered(self, trait, asking, number):
        if not trait.repeats:
            return asking
        self.at = "%s/%s/%d" % (asking.own, trait.name, number)
        return Asking(self.at, asking.own, asking.parent, asking.kind,
                      asking.name, asking.city, number, asking.names)

    def fixed_facts(self, trait, asking):
        source = self.sources.fixed.get((trait.kind, trait.name))
        if source is None:
            raise HistoryError("no code works out %s" % asking.key)
        values = source(self.state, asking)
        if trait.repeats and not trait.low <= len(values) <= trait.high:
            raise HistoryError("%s has the wrong number of values"
                               % asking.key)
        for i, value in enumerate(values):
            one = self.numbered(trait, asking, i + 1)
            self.ask(one, trait, None, Record(
                key=one.key, city=one.city, what="fact", of=one.own,
                trait=trait.name, value=value, how="fixed"))

    def chosen_facts(self, trait, asking):
        for number in range(1, trait.high + 1):
            one = self.numbered(trait, asking, number)
            draw = weigh(self.state, one, trait, self.options(trait, one))
            self.ask(one, trait, draw, None)

    def options(self, trait, asking):
        """The options still open: a repeated trait never repeats a value."""
        source = self.sources.options.get((trait.kind, trait.name))
        if source:
            options = [Option(value, weight, trait.where,
                              free=trait.root or trait.chance)
                       for value, weight in source(self.state, asking)]
        else:
            options = trait.options
        if not trait.repeats:
            return options
        taken = [self.state.by_key[key].value for key in
                 ("%s/%s/%d" % (asking.own, trait.name, n)
                  for n in range(1, trait.high + 1))
                 if key in self.state.by_key]
        if trait.type == "int":
            taken = [trait.option_for(value).id for value in taken]
        return [o for o in options if o.id not in taken]


def generate(seed, content, cities=MAX_CITIES, forced=None, sources=None):
    """Make a History.

    cities is how many, or a list of the numbers to make. forced gives values
    for chosen keys: a fact's value, "yes" or "no" for a thing, or the id of an
    oddity for "city/4#anomaly". The header's set is left empty; the command
    line fills it in. (check() needs it where a fact that may be odd is forced,
    because that changes the odds of the others.)
    """
    numbers = cities if isinstance(cities, list) else range(1, cities + 1)
    streams = Streams(seed)
    forced = dict(forced or {})
    used = {}

    def decide(asking, trait, draw, fixed):
        if fixed is not None:
            if asking.key in forced:
                raise HistoryError("%s is not a choice, so it cannot be set"
                                   % asking.key)
            return fixed
        value, row = choose(streams, asking.key, trait, draw,
                            forced.get(asking.key))
        if asking.key in forced:
            used[asking.key] = True
        if trait is None and value == "no":
            return None
        return chosen_record(asking, trait, draw, value, row)

    def decide_odd(own, odds):
        key = anomaly_key(own)
        odd = choose_oddity(streams, own, odds, forced.get(key))
        if key in forced:
            used[key] = True
        return odd_record(odds, odd)

    walk = Walk(content, sources or SOURCES, decide, decide_odd, forced)
    walk.run(numbers)
    for key in forced:
        if key not in used:
            raise HistoryError("nothing called %s is chosen in this history"
                               % key)
    return History(CODE, content.rules, content.texts, seed, [], max(numbers),
                   walk.state.records)
