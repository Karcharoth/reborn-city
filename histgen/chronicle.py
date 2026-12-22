"""The bare chronicle: every city's facts in plain sentences, oldest first.

It reads only the open records and the content files. chronicle() tells what
is true and why; seen() tells only what somebody walking about would see.
"""
import textwrap

from histgen.content import HEART
from histgen.model import HistoryError, split_reason

WIDTH = 78
IN_HEADING = ("name", "late", "founded", "fell")
OLD_HEART = "old-heart"     # what became of the heart of the city before
PRIZE = "prize"             # what is worth stealing; it lies in the heart
# What seen() says nothing of, since nobody would remark on it.
UNREMARKABLE = (("openness", "wary"), ("wealth", "middling"),
                ("arms", "middling"))


def _year(text):
    year = int(text)
    return "%d BC" % -year if year < 0 else "AD %d" % (year + 1)


def _heading(city, facts, layer):
    values = []
    for name in ("name", "founded", "fell"):
        key = "city/%d/%s" % (city, name)
        if key not in facts:
            raise HistoryError("%s is needed and is missing" % key)
        values.append(facts[key].value)
    return ("%s, layer %d. Founded %s, fell %s."
            % (values[0], layer, _year(values[1]), _year(values[2])))


def _sentence(content, record):
    trait = content.locate(record.key).trait
    option = trait.option_for(record.value)
    if option is None or not option.text:
        raise HistoryError("the content files have no sentence for %s = %s"
                           % (record.key, record.value))
    return option.text


def _reason(content, reason):
    """The text of a reason."""
    clause_id, _ = split_reason(reason)
    found = content.clauses.get(clause_id) or content.oddities.get(clause_id)
    if found is None:
        raise HistoryError("there is no clause called %s" % clause_id)
    return found[1].text


def _anomaly(content, record):
    """What was usual and its best reason, then what came and the reason."""
    usual = content.locate(record.key).trait.usual_for(record.expected)
    if usual is None:
        raise HistoryError("the content files have no 'usual' sentence for "
                           "%s = %s" % (record.key, record.expected))
    return [usual.text, _reason(content, record.against[0]),
            _sentence(content, record), _reason(content, record.why[0])]


def _city(content, records, facts, city):
    """The sentences about one city, as a list of lines."""
    own = "city/%d" % city
    loud = content.loud_keys(facts, city)
    lines = [[]]

    def tell(record, between=()):
        """A fact with a reason has a line of its own; others share lines."""
        sentences = [_sentence(content, record)] + list(between)
        if record.how == "derived":
            sentences.append(_reason(content, record.why[0]))
        if len(sentences) > 1:
            lines.extend([sentences, []])
        else:
            lines[-1].extend(sentences)

    for key in loud:
        if key not in facts:
            raise HistoryError("%s is needed and is missing" % key)
        naming = [r for r in records if r.trait == content.loud.name
                  and r.of == own and r.value == facts[key].trait][0]
        tell(facts[key], [_reason(content, naming.why[0])])
    odd = [r for r in records if r.how == "anomaly"]
    for record in records:
        if record.what == "thing" and record.of == own:
            # The facts about the city itself end where its things begin.
            lines += [_anomaly(content, r) for r in odd] + [[]]
            odd = []
        if (record.what == "thing" or record.how in ("fixed", "anomaly")
                or record.trait in IN_HEADING or record.key in loud
                or content.locate(record.key).trait is content.loud):
            continue
        tell(record)
    return lines + [_anomaly(content, r) for r in odd]


def chronicle(history, content):
    """The chronicle as text. history has the open records only.

    For each city: its loud roots, each with what makes it loud; its other
    roots and the facts that follow; its anomaly; and then its things.
    """
    facts = {r.key: r for r in history.records if r.what == "fact"}
    cities = []
    for city in range(1, history.cities + 1):
        lines = _city(content, [r for r in history.records
                                if r.city == city], facts, city)
        heading = _heading(city, facts, history.cities + 1 - city)
        body = [textwrap.fill(" ".join(line), WIDTH, break_on_hyphens=False)
                for line in lines if line]
        cities.append("\n".join([heading, ""] + body) + "\n")
    return "\n\n".join(cities)


def _heart_first(content, records, city):
    """The records, with what lies in the heart straight after the heart."""
    own = "city/%d/" % city
    inside = []
    for record in records:
        trait = content.locate(record.key).trait
        if trait and record.key == own + trait.name and (
                trait.name == PRIZE or any(c.path.text == HEART and c.op == "="
                                           for c in trait.when)):
            inside.append(record)
    ordered = []
    for record in records:
        if record not in inside:
            ordered.append(record)
        if record.key == own + HEART:
            ordered += inside
    return ordered


def _seen_in(content, records, facts, city):
    """What shows each fact of a city that is no placeholder, and its fall."""
    lines = []
    for record in _heart_first(content, records, city):
        trait = content.locate(record.key).trait
        falls = record.key == "city/%d/fall/kind" % city
        if (trait is None or trait.fixed or trait is content.loud
                or trait.stub and not falls
                or (record.key == "city/%d/%s" % (city, trait.name)
                    and (trait.name, record.value) in UNREMARKABLE)):
            continue
        line = (trait.option_for(record.value).seen
                or _sentence(content, record))
        if record.key == "city/%d/%s" % (city, PRIZE):
            # Its options end the sentence that the heart's 'inside' opens.
            heart = facts["city/%d/%s" % (city, HEART)]
            line = "%s %s" % (content.locate(heart.key).trait.option_for(
                heart.value).inside, line)
        before = facts.get("city/%d/%s" % (city - 1, HEART))
        last = facts.get("city/%d/%s" % (city - 1, trait.name))
        if record.key == "city/%d/%s" % (city, OLD_HEART) and before:
            # Its options say "that", so say first what is left of it.
            lines += [content.locate(before.key).trait.option_for(
                before.value).ruin, line]
        else:
            lines.append(line)
        if (record.key == "city/%d/%s" % (city, trait.name)
                and last and last.value == record.value):
            lines.append(trait.same_for(record.value))
    return lines


def seen(history, content):
    """What can be seen in each city, oldest first, as text.

    There are no names, dates, layers or reasons in it, nothing says which
    fact is loud or odd, and placeholders are left out, except for the fall.
    """
    facts = {r.key: r for r in history.records if r.what == "fact"}
    cities = []
    for city in range(1, history.cities + 1):
        lines = _seen_in(content, [r for r in history.records
                                   if r.city == city], facts, city)
        cities.append("City %d\n\n%s\n" % (city, textwrap.fill(
            " ".join(line for line in lines if line), WIDTH,
            break_on_hyphens=False)))
    return "\n\n".join(cities)
