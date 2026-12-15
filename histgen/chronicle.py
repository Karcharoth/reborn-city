"""The bare chronicle: every city's facts in plain sentences, oldest first.

It reads only the open records and the content files.
"""
import textwrap

from histgen.model import HistoryError, split_reason

WIDTH = 78
IN_HEADING = ("name", "late", "founded", "fell")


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


def chronicle(history, content):
    """The chronicle as text. history has the open records only.

    A fact with a reason has a line of its own; others share lines.
    """
    facts = {r.key: r for r in history.records if r.what == "fact"}
    cities = []
    for city in range(1, history.cities + 1):
        lines = [[]]
        for record in history.records:
            if (record.city != city or record.what != "fact"
                    or record.how == "fixed" or record.trait in IN_HEADING):
                continue
            sentence = _sentence(content, record)
            if record.how == "derived":
                clause_id, _ = split_reason(record.why[0])
                reason = content.clauses[clause_id][1].text
                lines += [[sentence, reason], []]
            else:
                lines[-1].append(sentence)
        heading = _heading(city, facts, history.cities + 1 - city)
        body = [textwrap.fill(" ".join(line), WIDTH, break_on_hyphens=False)
                for line in lines if line]
        cities.append("\n".join([heading, ""] + body) + "\n")
    return "\n\n".join(cities)
