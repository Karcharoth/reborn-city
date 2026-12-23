"""Checks a raw file: its form, and every decision in it.

First each record alone: its fields, its key, its value, the records it names.
If the open records pass, the decisions are gone through again in order, with
each record looked up in the file instead of rolled, and the weights, reasons
and fixed facts are compared. The rolls themselves are not repeated. Since the
weights come from choose.py, as the generator's do, this finds damage and
drift, not mistakes in choose.py.

Faults in sealed records are kept apart. Their weights are not worked out
again, nor are the conditions behind their reasons tested, and no message
about an open record gives the name of a sealed one.
"""
from dataclasses import dataclass, field

from histgen.choose import State, anomaly_key, odd_record
from histgen.content import Thing
from histgen.generate import SOURCES, Walk
from histgen.model import (HIDDEN, HOW, MANY_IN_ONE_CITY, MAX_CITIES, MAX_KEY,
                           MAX_REASON_KEYS, MAX_RECORDS, MAX_VALUE, MAX_WEIGHT,
                           MAX_WHY, WHAT, History, HistoryError, has_control,
                           is_hidden, is_number, size, split_reason)
from histgen.words import well_formed


@dataclass
class Report:
    """Faults and warnings are (key, message) pairs."""
    open: list = field(default_factory=list)
    sealed: list = field(default_factory=list)
    warnings: list = field(default_factory=list)


def _bare(key):
    return key[len(HIDDEN):] if key.startswith(HIDDEN) else key


def _value_faults(content, trait, value, earlier, hidden=False):
    """What is wrong with a value for this trait."""
    if value == "":
        return ["a fact needs a value"]
    if trait.type == "ref":
        target = earlier.get(value)
        # hidden: sealed content; see docs/design/DESIGN.md
        if (target is None or target.what != "thing"
                or (target.trait != trait.ref and not hidden)):
            return ["its value is not an earlier '%s'" % trait.ref]
        return []
    if trait.type == "int" and not (is_number(value) and len(value) < 12):
        return ["its value is not a number"]
    if trait.coined and trait.type == "text" and not well_formed(value):
        return ["its value is not a name"]
    if trait.coined and trait.type == "sym" and (
            value not in content.words.shifts):
        return ["its value is not a change of sound"]
    if trait.options and trait.option_for(value) is None:
        return ["its value is not one of the options"]
    return []


def _reason_faults(content, name, reasons, owner, value, earlier, odd):
    """What is wrong with a list of reasons, for this trait and value.

    odd: it is an anomaly's own reason, an oddity and not a clause.
    """
    faults = []
    if len(reasons) > MAX_WHY:
        faults.append("'%s' has more than %d reasons" % (name, MAX_WHY))
    for reason in reasons:
        clause_id, keys = split_reason(reason)
        if (not 1 <= len(keys) <= MAX_REASON_KEYS
                or len(dict.fromkeys(keys)) != len(keys)):
            faults.append("'%s' has a reason with the wrong keys" % name)
        if any(key not in earlier for key in keys):
            faults.append("'%s' names something that does not come earlier"
                          % name)
        if odd and not content.odd:
            continue        # without such traits there is nothing to ask
        of, clause = (content.oddities if odd else content.clauses).get(
            clause_id, (None, None))
        if clause is None:
            faults.append("'%s' names an unknown clause" % name)
            continue
        good = of is owner and clause.weight > 0
        if good and not clause.path and clause.option != "*":
            chosen = value
            if not isinstance(owner, Thing) and owner.options:
                option = owner.option_for(value)
                chosen = option.id if option else ""
            good = clause.option == chosen
        if not good:
            faults.append("'%s' names a clause for something else" % name)
    return faults


def record_faults(record, content, earlier, cities=MAX_CITIES):
    """Everything wrong with one record, short of its weights.

    earlier maps the keys of the records it may name to those records.
    """
    hidden = is_hidden(record)
    faults = []
    longest = MAX_KEY + (len(HIDDEN) if hidden else 0)
    if size(record.key) > longest:
        faults.append("its key is too long")
    if record.sealed not in (0, 1):
        faults.append("'sealed' is neither 0 nor 1")
    if hidden and not (record.sealed and record.key.startswith(HIDDEN)):
        faults.append("'sealed' and the key disagree")
    if record.what not in WHAT:
        faults.append("'what' is wrong")
    if record.how not in HOW:
        faults.append("'how' is wrong")
    place = content.locate(record.key)
    if place is None:
        return faults + ["the content files allow no such key"]
    if place.city != record.city or not 0 <= record.city <= cities:
        faults.append("'city' is wrong")
    if size(record.value) > MAX_VALUE or has_control(record.value):
        faults.append("its value is too long or has a control character")

    trait = place.trait
    owner = trait or content.things[place.kind]
    if owner.sealed and not hidden:
        return faults + ["the content files allow no such key"]
    if record.trait != owner.name:
        faults.append("'trait' does not match the key")
    if record.what in WHAT and (record.what == "fact") != (trait is not None):
        faults.append("'what' does not match the key")
    of = place.parent if trait is None else place.thing
    allowed = [of, HIDDEN + of] if hidden and of else [of]
    if record.of not in allowed or (of and record.of not in earlier):
        faults.append("'of' is not the thing that the key belongs to")
    if trait is None:
        if record.value != "":
            faults.append("a thing has no value")
        value = "yes"
    else:
        faults += _value_faults(content, trait, record.value, earlier,
                                hidden)
        value = record.value
        if trait.repeats and not 1 <= place.number <= trait.high:
            faults.append("its number is too high")
    if faults:
        return faults

    # For sealed records 'how' is not compared with the content files.
    free = trait is not None and trait.free
    if not hidden and (record.how == "fixed") != owner.fixed:
        faults.append("'how' does not suit this trait")
    if record.how == "roll" and not free:
        faults.append("only a root, a placeholder or what code makes up "
                      "may be a roll")
    odd = record.how == "anomaly"
    if odd and (trait is None or trait.root or trait.fixed):
        faults.append("this cannot be an anomaly")
    elif odd and content.odd and not trait.may_be_odd:
        faults.append("this cannot be an anomaly")
    if odd and len(record.why) > 1:
        faults.append("an anomaly has one reason")
    if odd != (record.expected != "") or odd != (record.against != []):
        faults.append("'expected' and 'against' are for anomalies")
    if record.how == "fixed":
        if record.won or record.total or record.why:
            faults.append("something fixed has no weights or reasons")
    elif not 1 <= record.won <= record.total <= MAX_WEIGHT:
        faults.append("'won' and 'total' are impossible")
    if record.how in ("derived", "anomaly") and not record.why:
        faults.append("it has no reason")
    faults += _reason_faults(content, "why", record.why, owner, value,
                             earlier, odd)
    if odd:
        wrong = _value_faults(content, trait, record.expected, earlier)
        faults += ["'expected': " + message for message in wrong]
        if not wrong:
            faults += _reason_faults(content, "against", record.against,
                                     owner, record.expected, earlier, False)
    return faults


class _Found(Exception):
    """Stops a replay at the key it was looking for."""


def _replay(history, content, sources, decide, decide_odd):
    """Go through the decisions with the file's records.

    decide_odd is called where the anomaly of a city could have been spent and
    the file says that it was, with what was possible and the record.
    """
    by_key = {record.key: record for record in history.records}

    def look_up(asking, trait, draw, fixed):
        record = by_key.get(asking.key)
        decide(asking, trait, draw, fixed, record)
        return record

    def look_up_odd(own, trait, odds, left):
        record = by_key.get(own + "/" + trait.name)
        if record is None or record.how != "anomaly":
            return None
        decide_odd(own, odds, record)
        return record

    by_hand = [entry.partition("=")[0] for entry in history.set]
    walk = Walk(content, sources or SOURCES, history.seed, look_up,
                look_up_odd, by_hand)
    try:
        walk.run(range(1, history.cities + 1))
    except HistoryError as error:
        raise HistoryError("%s: %s" % (walk.at, error)) from None
    return walk.state


def draw_for(history, content, key, sources=None):
    """What decided a key: its Draw, or None if it was not a choice.

    For an anomaly it is the list of the oddities that were possible.
    """
    found = []

    def decide(asking, trait, draw, fixed, record):
        if asking.key == key:
            found.append(draw)
            raise _Found

    def decide_odd(own, odds, record):
        if record.key == key:
            found.append(odds)
            raise _Found

    try:
        _replay(history, content, sources, decide, decide_odd)
    except _Found:
        pass
    return found[0] if found else None


def _compare(report, trait, draw, fixed, key, record):
    """Compare one record of the file with what it should be."""
    if fixed is not None:
        if record is None:
            report.open.append((key, "it is missing"))
        elif record != fixed:
            report.open.append((key, "it is not what the other facts give"))
        return
    if record is None:
        if trait is not None:
            report.open.append((key, "it is missing"))
        elif draw.row("no").weight == 0:
            report.open.append((key, "it is missing, though it was certain"))
        return
    row = draw.row("yes" if trait is None else record.value, trait)
    if row is None or row.weight == 0:
        report.open.append((key, "its value had no chance"))
        return
    _compare_fields(report, record, dict(draw.outcome(row), expected="",
                                         against=[]))


def _compare_fields(report, record, should):
    for name, value in should.items():
        if getattr(record, name) != value:
            report.open.append((record.key, "'%s' is not what the content "
                                "files give" % name))


def _compare_odd(report, odds, record):
    """The same for the anomaly of a city. Gives the id of its oddity.

    Whether it was to be spent at this fact was a matter of chance, and that
    is not worked out again.
    """
    id_ = split_reason(record.why[0])[0]
    for odd in odds:
        if odd.oddity.id == id_ and odd.asking.key == record.key:
            should = odd_record(odds, odd)
            _compare_fields(report, record, {
                name: getattr(should, name) for name in (
                    "value", "won", "total", "why", "expected", "against")})
            return id_
    report.open.append((record.key, "its oddity had no chance"))
    return None


def _decision_faults(history, content, sources, report):
    visited = State(content, history.seed)
    chosen = {}     # what each choice came to: a value, or "yes" or "no"

    def decide(asking, trait, draw, fixed, record):
        if draw is not None:
            if trait is None:
                chosen[asking.key] = "no" if record is None else "yes"
            elif record is not None:
                chosen[asking.key] = record.value
        _compare(report, trait, draw, fixed, asking.key, record)
        if record is not None:
            visited.add(record)

    def decide_odd(own, odds, record):
        id_ = _compare_odd(report, odds, record)
        if id_ is not None:
            chosen[anomaly_key(own)] = id_
        visited.add(record)

    if content.odd:
        odd = [r.city for r in history.records if r.how == "anomaly"]
        for city in range(1, history.cities + 1):
            if odd.count(city) != 1:
                report.open.append(("city/%d" % city, "it has %d anomalies "
                                    "and not one" % odd.count(city)))

    try:
        _replay(history, content, sources, decide, decide_odd)
    except HistoryError as error:
        report.open.append(("history", "it cannot be followed further: %s"
                            % error))
        return
    _set_faults(history, chosen, report)
    extra = [r for r in history.records if r.key not in visited.by_key]
    for record in extra:
        report.open.append((record.key, "nothing calls for it in this city"))
    if not extra:
        for found, should in zip(history.records, visited.records):
            if found.key != should.key:
                report.open.append((found.key, "it is out of order"))
                break


def _set_faults(history, chosen, report):
    """Each entry of the header's 'set' must be a choice that came out so."""
    seen = []
    for entry in history.set:
        key, _, value = entry.partition("=")
        if key not in chosen or chosen[key] != value or key in seen:
            report.open.append(("header", "'set' does not match the records"))
        seen.append(key)


def require_sound(history, content):
    """Raises HistoryError if a record's own form is wrong.

    For programs that only read a history: it costs little, and after it they
    may trust every key, clause and value that they meet.
    """
    earlier = {}
    good = 1 <= history.cities <= MAX_CITIES
    for record in history.records:
        good = (good and record.key not in earlier and not record_faults(
            record, content, earlier, history.cities))
        earlier[record.key] = record
    if not good:
        raise HistoryError("the file is damaged; 'check' says where")


def check(history, form_faults, content, sources=None):
    """Check what rawfile.load_all() gave. Returns a Report."""
    report = Report()
    for record, message in form_faults:
        if record is None:
            report.open.append(("file", message))
        else:
            (report.sealed if is_hidden(record)
             else report.open).append((record.key, message))
    if not 1 <= history.cities <= MAX_CITIES:
        report.open.append(("header", "'cities' is wrong"))
    if len(history.records) > MAX_RECORDS:
        report.open.append(("file", "it has more than %d records"
                            % MAX_RECORDS))

    # Open records may name only open ones, so the open part stands alone.
    earlier_open, earlier = {}, {}
    per_city = {}
    sealed_begun = False
    for record in history.records:
        hidden = is_hidden(record)
        faults = report.sealed if hidden else report.open
        if record.key in earlier:
            faults.append((record.key, "the key is used twice"))
        if sealed_begun and not hidden:
            faults.append((record.key, "it is out of order"))
        sealed_begun = sealed_begun or hidden
        for message in record_faults(record, content,
                                     earlier if hidden else earlier_open,
                                     history.cities):
            faults.append((record.key, message))
        earlier[record.key] = record
        if not hidden:
            earlier_open[record.key] = record
            per_city[record.city] = per_city.get(record.city, 0) + 1
    for city in sorted(per_city):
        if per_city[city] > MANY_IN_ONE_CITY:
            report.warnings.append(("city/%d" % city, "it has %d records"
                                    % per_city[city]))
    if report.open:
        report.warnings.append(("file", "the decisions were not worked out "
                                "again, because of the faults found first"))
    else:
        alone = [r for r in history.records if not is_hidden(r)]
        _decision_faults(History(
            history.code, history.rules, history.texts, history.seed,
            history.set, history.cities, alone), content, sources, report)
    return report
