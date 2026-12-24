"""The bare chronicle: every city's facts in plain sentences, oldest first.

It reads only the open records and the content files. chronicle() tells what
is true and why; seen() tells only what somebody walking about would see;
years() gives a line for each city, to look at them side by side.
"""
import textwrap

from histgen import names, things
from histgen.content import HEART
from histgen.model import HistoryError, split_reason
from histgen.rulers import KING

WIDTH = 78
IN_HEADING = ("name", "founded", "fell")
OLD_HEART = "old-heart"     # what became of the heart of the city before
DEED = "deed"               # what the ruler is remembered for
PRIZE = "prize"             # what is worth stealing; it lies in the heart
CUSTOM, MEANING = "custom", "meaning"     # the custom, and what it meant
GONE = "gone"               # the meaning of a custom that nobody keeps
DONE = "did it"             # what a meaning says, until the custom is named
WHAT, MARK, USE = "what", "mark", "use"
SLAB = "slab"               # the thing that has writing on it
JAR = "jar"                 # the thing that stands hidden from the first
READABLE = ("set-up", "put-to-work")    # uses in which a slab can be read
HIDDEN = "hidden"
SEEN_AS = "seen-"          # 'of:seen-<kind>:' is what shows a use of a kind
# What seen() says nothing of, since nobody would remark on it.
UNREMARKABLE = (("openness", "wary"), ("wealth", "middling"),
                ("arms", "middling"))


def _year(text):
    year = int(text)
    return "%d BC" % -year if year < 0 else "AD %d" % (year + 1)


def _heading(state, city, facts, layer):
    values = []
    for name in ("name", "founded", "fell"):
        key = "city/%d/%s" % (city, name)
        if key not in facts:
            raise HistoryError("%s is needed and is missing" % key)
        values.append(facts[key].value)
    return ("%s, layer %d. Founded %s, fell %s."
            % (names.called(state, city), layer, _year(values[1]),
               _year(values[2])))


def _sentence(content, record):
    trait = content.locate(record.key).trait
    option = trait.option_for(record.value)
    if option is None or not option.text:
        raise HistoryError("the content files have no sentence for %s = %s"
                           % (record.key, record.value))
    return option.text


def _with_reason(content, record):
    found = [_sentence(content, record)]
    if record.why:
        found.append(_reason(content, record.why[0]))
    return found


def _tongue(state, city):
    """What the city spoke and why it was called what it was, as one line.

    A stock that came with the old city's tongue, or with the villages', is
    not worth a sentence. The words themselves are for 'names' to list.
    """
    content, own = state.content, "city/%d/" % city
    of_law = content.trait(names.TONGUE, "law")
    told = []
    for key in ("tongue/speech", "tongue/stock", "tongue/law", "tongue/law2",
                "named-for", "epithet"):
        record = state.by_key.get(own + key)
        if record is None or names.goes_untold(state, record):
            continue
        if record.trait in ("law", "law2"):
            told.append(of_law.option_for(record.value).text)
            continue
        sentences = _with_reason(content, record)
        if (record.trait == "epithet" and record.value != names.PLAIN
                and not names.says_epithet(state, city)):
            sentences[0] = ("People called it %s, though its name did not say "
                            "so." % record.value)
        told += sentences
        if record.trait == "named-for":
            found = names.explained(state, city)
            told += names.of_carrying(found) if found else []
    return told


def _reason(content, reason):
    """The text of a reason."""
    clause_id, _ = split_reason(reason)
    found = content.clauses.get(clause_id) or content.oddities.get(clause_id)
    if found is None:
        raise HistoryError("there is no clause called %s" % clause_id)
    return found[1].text


def _clause(content, record):
    """The clause that is told as the reason of a fact, or None."""
    if not record.why or record.how == "anomaly":
        return None
    return content.clauses[split_reason(record.why[0])[0]][1]


def _anomaly(content, record):
    """What was usual and its best reason, then what came and the reason."""
    usual = content.locate(record.key).trait.usual_for(record.expected)
    if usual is None:
        raise HistoryError("the content files have no 'usual' sentence for "
                           "%s = %s" % (record.key, record.expected))
    return [usual.text, _reason(content, record.against[0]),
            _sentence(content, record), _reason(content, record.why[0])]


def _quoted(facts, city):
    """Who it was that people went on quoting. Where no one man rules, he is
    not called a ruler."""
    own = "city/%d/" % city
    several = facts[own + "ruler"].value in ("elders", "merchants")
    return "The %s they went on quoting was %s." % (
        "man" if several else "ruler", facts[own + names.RULER].value)


def _option(content, facts, key):
    return content.locate(key).trait.option_for(facts[key].value)


def _called(content, facts, work):
    """What a thing is and what is cut into it."""
    return "%s, %s" % (_option(content, facts, work + "/" + WHAT).called,
                       _option(content, facts, work + "/" + MARK).called)


def _maker(work):
    return int(work.split("/")[1])


def _inscription(content, facts, work, whole=True, now=False):
    """What stands on a slab: the name of the ruler of the city that made it
    and his deed, all of it or what can still be read. "" if there is none."""
    king = "city/%d/%s/" % (_maker(work), KING)
    if facts[work + "/" + WHAT].value != SLAB or king + "deed" not in facts:
        return ""
    name, deed = facts[king + "name"].value, facts[king + "deed"]
    if not whole:
        return 'What can still be read is "%s ... %s".' % (
            name, _option(content, facts, deed.key).part)
    return ('On it %s "%s", and under that, "%s"' % (
        "stands" if now else "stood", name, _sentence(content, deed)))


def _used(content, facts, record, work):
    """What was done with a thing, in the words for its kind if it has
    them. A kind with several takes them in turn by city."""
    option = content.locate(record.key).trait.option_for(record.value)
    texts = option.of.get(facts[work + "/" + WHAT].value, [option.text])
    return texts[record.city % len(texts)]


def tells_how_found(content, record):
    """Whether the reason that a find was met is told: only for a thing that
    had been hidden, since how it came to light again is worth a sentence."""
    if not record.why:
        return False
    clause = content.clauses[split_reason(record.why[0])[0]][1]
    return any(c.path.text == "last>" + USE and c.op == "="
               and c.literal == HIDDEN for c in clause.conditions)


def _find(content, records, facts, record, layers):
    """The line of a thing out of an older city: where it was from, what it
    was, how it came to light if that is worth telling, and what was done."""
    work = facts[record.of + "/origin"].value
    maker = _maker(work)
    line = ["Something was there from %s (layer %d): %s." % (
        facts["city/%d/name" % maker].value, layers + 1 - maker,
        _called(content, facts, work))]
    line += [t for t in [_inscription(content, facts, work)] if t]
    found = [r for r in records if r.key == record.of][0]
    if tells_how_found(content, found):
        line.append(_reason(content, found.why[0]))
    line.append(_used(content, facts, record, work))
    if record.why:
        line.append(_reason(content, record.why[0]))
    return line


def is_told(record):
    """Whether the chronicle tells a record's reason, as far as the record
    alone can say. A custom is told only where it began: above, the
    villages carry it on, and the city's meaning says what was done."""
    return not (record.trait == CUSTOM and record.city > 1)


def _city(content, records, facts, city, layers):
    """The sentences about one city, as a list of lines."""
    own = "city/%d" % city
    loud = content.loud_keys(facts, city)
    lines = [[]]

    def tell(record, between=()):
        """A fact with a reason has a line of its own; others share lines."""
        sentences = [_sentence(content, record)] + list(between)
        if record.trait == MEANING:
            sentences[0] = sentences[0].replace(DONE, _option(
                content, facts, own + "/" + CUSTOM).called)
        if record.trait == WHAT:
            sentences[0] = "It left %s." % _called(content, facts, record.of)
            sentences += [t for t in [_inscription(
                content, facts, record.of)] if t]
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
        if record.trait == DEED:
            lines += [[_quoted(facts, city)] + _with_reason(content, record),
                      []]
            continue
        if record.trait == USE:
            lines += [_find(content, records, facts, record, layers), []]
            continue
        if is_told(record):
            tell(record)
    return lines + [_anomaly(content, r) for r in odd]


def chronicle(history, content):
    """The chronicle as text. history has the open records only.

    For each city: its tongue and its name; its loud roots, each with what
    makes it loud; its other roots and the facts that follow; its anomaly; and
    then its things.
    """
    state = names.state_of(history, content)
    facts = {r.key: r for r in history.records if r.what == "fact"}
    cities = []
    for city in range(1, history.cities + 1):
        lines = _city(content, [r for r in history.records if r.city == city
                                and not names.is_about_names(r)], facts, city,
                      history.cities)
        if names.has_tongue(state, city):
            lines.insert(0, _tongue(state, city))
        heading = _heading(state, city, facts, history.cities + 1 - city)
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


def _name_seen(facts, record):
    """How somebody who walks about comes to know the ruler's name."""
    written = facts["city/%d/writing" % record.city].value not in (
        "none", "counters")
    return ("One name is cut over doors and stamped on bricks: %s." if written
            else "In the market people swear by one name, %s.") % record.value


UNREAD = "Nobody here can read a word of it."


def _seen_find(content, facts, record, line):
    """A thing out of an older city as it is now. What is hidden is not to be
    seen, only the patch in the floor; what is broken is in pieces; and of a
    slab only what is turned outwards and whole can be read."""
    work = facts[record.of + "/origin"].value
    if record.value == HIDDEN:
        return [line]
    what = _option(content, facts, work + "/" + WHAT)
    mark = _option(content, facts, work + "/" + MARK)
    if record.value == things.BROKEN:
        found = ["Three houses share the pieces of %s. One piece is %s."
                 % (what.part, mark.called)]
    else:
        # A kind may have its own words for what is seen, as for what was
        # done; several are taken in turn by city, as there.
        seen_as = content.locate(record.key).trait.option_for(
            record.value).of.get(SEEN_AS + facts[work + "/" + WHAT].value)
        if seen_as:
            line = seen_as[record.city % len(seen_as)]
        found = ["There is %s, from an older city." % _called(
            content, facts, work), line]
    written = _inscription(content, facts, work, record.value in READABLE,
                           True)
    if not written:
        return found
    # The letters are there whether or not anybody here can read them.
    if facts["city/%d/writing" % record.city].value in ("none", "counters"):
        return found + [written, UNREAD]
    return found + [written]


def _seen_work(content, facts, record, line):
    """What a city made, with its mark and anything written on it. A jar is
    under the floor from the first, so nothing on it shows."""
    if record.value == JAR:
        return [line]
    found = [line, "It is %s." % _option(
        content, facts, record.of + "/" + MARK).called]
    return found + [t for t in [_inscription(
        content, facts, record.of, True, True)] if t]


def _seen_in(content, records, facts, city):
    """What shows each fact of a city that is no placeholder, and its fall."""
    lines = []
    gone = facts.get("city/%d/%s" % (city, MEANING))
    for record in _heart_first(content, records, city):
        trait = content.locate(record.key).trait
        falls = record.key == "city/%d/fall/kind" % city
        if (trait is None or trait.fixed or trait is content.loud
                or trait.stub and not falls
                or record.trait == CUSTOM and gone and gone.value == GONE
                or (record.key == "city/%d/%s" % (city, trait.name)
                    and (trait.name, record.value) in UNREMARKABLE)):
            continue
        if record.key == "city/%d/%s" % (city, names.RULER):
            lines.append(_name_seen(facts, record))
            continue
        reason = _clause(content, record)
        line = (reason and reason.seen or trait.option_for(record.value).seen
                or _sentence(content, record))
        if record.trait == USE:
            lines += _seen_find(content, facts, record, line)
            continue
        if record.trait == WHAT:
            lines += _seen_work(content, facts, record, line)
            continue
        if record.trait == MEANING:
            # Where nobody keeps it, somebody from the villages is seen to.
            line = trait.option_for(record.value).of.get(
                facts["city/%d/%s" % (city, CUSTOM)].value, [line])[0]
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
        if (record.key == "city/%d/%s" % (city, trait.name) and reason
                and last and trait.is_loss(record.value, last.value)):
            lines.append(reason.lost)
    # Told once in a city, however many old slabs it has.
    return [line for n, line in enumerate(lines)
            if line != UNREAD or UNREAD not in lines[:n]]


def seen(history, content):
    """What can be seen in each city, oldest first, as text.

    There are no tongues, dates, layers or reasons in it, and no name but the
    one that people there quote; nothing says which fact is loud or odd, and
    placeholders are left out, except for the fall.
    """
    facts = {r.key: r for r in history.records if r.what == "fact"}
    cities = []
    for city in range(1, history.cities + 1):
        lines = _seen_in(content, [r for r in history.records
                                   if r.city == city and not
                                   names.is_about_names(r)], facts, city)
        cities.append("City %d\n\n%s\n" % (city, textwrap.fill(
            " ".join(line for line in lines if line), WIDTH,
            break_on_hyphens=False)))
    return "\n\n".join(cities)


def years(history, content):
    """One line for each city, the newest first, as they are dug: its layer,
    its name, its years, what it had of its age, and whom it quoted."""
    if content.trait("city", "age") is None:
        raise HistoryError("these content files have no ages")
    facts = {r.key: r.value for r in history.records if r.what == "fact"}
    columns = ("name", "founded", "fell", "age", "metal", "signs", "money",
               names.RULER)
    rows = [("layer",) + columns[:-1] + ("ruler",)]
    for city in range(history.cities, 0, -1):
        found = [facts.get("city/%d/%s" % (city, name), "-")
                 for name in columns]
        found[1:3] = [_year(year) for year in found[1:3]]
        rows.append([str(history.cities + 1 - city)] + found)
    wide = [max(len(row[n]) for row in rows) for n in range(len(rows[0]))]
    return "".join("  ".join(
        text.ljust(width) for text, width in zip(row, wide)).rstrip() + "\n"
        for row in rows)
