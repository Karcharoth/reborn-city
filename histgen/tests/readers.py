"""Tasks for people who read what can be seen in some cities, and know nothing
else. Run it from the repo root:

    python3 -m histgen.tests.readers TASK FIRST --out FILE --keys FILE

FIRST is the first seed to use: take seeds that nobody has read. --out is for
the reader, who gets nothing else; --keys has the answers. The tasks are

    order       12 pairs of layers from one history, 3 to 6 apart. Which is
                the older one? (seeds FIRST to FIRST + 11)
    warning     8 cities whose ruler is remembered for something that has to do
                with the last fall. What did the city below die of? The line
                about what the settlers had learned from it is left out, since
                that gives it away. (8 seeds, or more if a history has no such
                city)
    surprise    3 histories. Where did something go backwards, and why? Which
                two sentences can't both be true?
    follow      4 histories, layers 1 to 8 in the order they are dug. Two
                things are followed in each: at each layer, what lived at the
                heart of the city that made it, or what did it live on? Two
                more, marked with what a god had charge of, are asked apart.
    below       10 cities, and three others with the same fall. Which is the
                one below it? The ruin of the old heart is left out.
    next        10 things met in the city before: what is done with them now,
                out of three?

The tasks begin with the third city. The oldest is always a village, and the
next a village or a small town: there is least in them to compare.
"""
import argparse
import textwrap

from histgen.chronicle import _seen_in, seen, years
from histgen.model import MAX_CITIES, split_reason
from histgen.names import is_about_names, state_of
from histgen.rng import stream
from histgen.tests import helpers, time_marks

PAIRS, NEAR, FAR = 12, 3, 6
WARNINGS = 8
WHOLE = 3
FIRST = 3               # the oldest city that is shown
WIDTH = 78

ORDER = """\
On one mound many cities stood, one on top of the other. Each pair below is two
of them, from the same mound, and not next to each other. Which of the two is
the older one, A or B? What gave it away? Every pair is from another mound.
"""
WARNING = """\
On one mound many cities stood, one on top of the other. Below are eight such
cities, each from another mound, as somebody walking about in it would see it.
What did the city *below* it die of: a flood, a fire, hunger, an attack or a
sickness? Which line says so? (The last line says what this one died of. That
is another matter.)
"""
SURPRISE = """\
On one mound many cities stood, one on top of the other. Below are three such
mounds, each city as somebody walking about in it would see it, the oldest one
first. For each mound:
1. Where did something go backwards from one city to the next, so that people
   had something worse than those before them? Why did it?
2. Name any two sentences about one city, or about two that are next to each
   other, that can't both be true.
3. Name any sentence that only a modern reader would understand.
"""


def cities_seen(history, content):
    """What can be seen in each city, as one line of text each."""
    texts = " ".join(seen(history, content).split())
    for city in range(1, history.cities + 1):
        texts = texts.replace("City %d " % city, "\n", 1)
    return texts.split("\n")[1:]


def order(content, first):
    """(text for the reader, answers)"""
    shown, keys = [ORDER], []
    for n in range(1, PAIRS + 1):
        seed = first + n - 1
        r = stream(seed, "readers/order")
        apart = r.between(NEAR, FAR)
        older = r.between(FIRST, MAX_CITIES - apart)
        texts = cities_seen(helpers.history(content, seed), content)
        pair = [older, older + apart]
        if r.below(2):
            pair.reverse()
        shown.append("## Pair %d" % n)
        shown += ["%s. %s" % (letter, texts[city - 1])
                  for letter, city in zip("AB", pair)]
        keys.append("Pair %d: %s (seed %d, layers %d and %d)" % (
            n, "AB"[pair.index(older)], seed, *[
                MAX_CITIES + 1 - city for city in pair]))
    return shown, keys


def warning(content, first):
    lesson = content.trait("city", "lesson")
    shown, keys, seed = [WARNING], [], first
    while len(keys) < WARNINGS:
        history = helpers.history(content, seed)
        cities = time_marks.cities_of(content, history)
        looks_back = [n for n in range(FIRST + 1, MAX_CITIES + 1)
                      if time_marks.looks_back(cities, n)]
        if looks_back:
            n = stream(seed, "readers/warning").pick(looks_back)
            text, value = cities_seen(history, content)[n - 1], cities[n].value
            if "lesson" in value:
                line = lesson.option_for(value["lesson"]).seen
                text = " ".join(text.replace(line, "").split())
            shown += ["## City %d" % (len(keys) + 1), text]
            keys.append("City %d: %s; the ruler's deed: %s (seed %d, layer %d)"
                        % (len(keys) + 1, cities[n - 1].value["fall/kind"],
                           value[time_marks.DEED], seed, MAX_CITIES + 1 - n))
        seed += 1
    return shown, keys


def _first_reason(content, reasons):
    if not reasons:
        return "no reason"
    return content.clauses[split_reason(reasons[0])[0]][1].text


def surprise(content, first):
    shown, keys = [SURPRISE], []
    for n in range(1, WHOLE + 1):
        history = helpers.history(content, first + n - 1)
        shown.append("# Mound %d" % n)
        texts = cities_seen(history, content)[FIRST - 1:]
        for number, text in enumerate(texts, 1):
            shown += ["## City %d" % number, text]
        keys.append("Mound %d (seed %d; its city 1 is layer %d)\n\n%s" % (
            n, history.seed, MAX_CITIES + 1 - FIRST, years(history, content)))
        cities = time_marks.cities_of(content, history)
        for city in range(FIRST + 1, MAX_CITIES + 1):
            for name in time_marks.LOSABLE:
                if time_marks.is_worse(content, cities, city, name):
                    keys.append("City %d has worse %s than city %d: %s" % (
                        city - FIRST + 1, name, city - FIRST,
                        _first_reason(content, cities[city].why[name])))
    return shown, keys


FOLLOWED, MOUNDS, SHOWN = 2, 4, 8
LINE_UPS, NEXT = 10, 10
FOLLOW = """\
On one mound many cities stood, one on top of the other. Below are the top
eight of four such mounds, in the order in which they are dug, the newest
first, as somebody walking about in each would see it. Some things were made in
one city and carried up into the ones above it. Follow the things named for
each mound. At each layer where you meet one, say what lived at the heart of
the city that made it (a stepped tower, a palace, a market, a landing, a
granary, a fold, a well, or tombs), or what that city lived on (barley, herds,
trade or fish), and why you think so. Change your mind as often as you like.
"""
BELOW = """\
On one mound many cities stood, one on top of the other. Each task below is one
city, and three others, which all died the same way: one of them is the city
that stood right under the first one, and the other two are from other mounds.
The first city may have died some other way.
Which is it, and what made you think so?
"""
WHAT_NEXT = """\
On one mound many cities stood, one on top of the other. In each task below,
somebody in a city found a thing that the city before had had. You are told
what the city before did with it, and what this city is like. Which of the
three did they do with it now, and why?
"""
CHARGES = "charges"     # a mark that names what a god had charge of
CHARGED = 2             # things with such a mark asked, over all mounds
HIDDEN = "hidden"


def _things(content, history):
    """(origin city, its kind and mark, {city: use}) of each thing met."""
    facts = {r.key: r.value for r in history.records if r.what == "fact"}
    met = {}
    for key, origin in facts.items():
        if key.endswith("/origin") and "/find/" in key:
            city = int(key.split("/")[1])
            met.setdefault(origin, {})[city] = facts[key[:-len("origin")]
                                                     + "use"]
    return [(int(o.split("/")[1]), (facts[o + "/what"], facts[o + "/mark"]),
             met[o]) for o in sorted(met, key=lambda o: int(o.split("/")[1]))]


def _named(content, look):
    what, mark = look
    return "%s, %s" % (content.trait("work", "what").option_for(what).called,
                       content.trait("work", "mark").option_for(mark).called)


def follow(content, first):
    hearts = [o.id for o in content.trait("city", "heart").options]
    living = [o.id for o in content.trait("city", "livelihood").options]
    shown, keys, seed = [FOLLOW], [], first
    top = MAX_CITIES + 1 - SHOWN
    while len([k for k in keys if k.startswith("Mound")]) < MOUNDS:
        history = helpers.history(content, seed)
        seed += 1
        # Only what can be seen above the city that made it: a thing that
        # is only ever hidden shows nothing but a patch in a floor.
        found = [(o, look, met) for o, look, met in _things(content, history)
                 if o >= max(FIRST, top)
                 and any(c > o and use != HIDDEN for c, use in met.items())]
        plain = [t for t in found if t[1][1] in hearts + living]
        charged = [t for t in found if t[1][1] not in hearts + living]
        if len(plain) < FOLLOWED:
            continue
        # The longest ways up first.
        plain.sort(key=lambda t: (-len(t[2]), t[0]))
        state = state_of(history, content)
        n = len([k for k in keys if k.startswith("Mound")]) + 1
        shown.append("# Mound %d" % n)
        # Two more whose mark names a god's charge, over all the mounds.
        more = CHARGED - sum(CHARGES in key for key in keys)
        asked = plain[:FOLLOWED] + charged[:min(1, more)]
        for letter, (origin, look, _) in zip("ABC", asked):
            shown.append("Thing %s: %s." % (letter, _named(content, look)))
        # Without the old heart's ruin, which names the heart below.
        for layer, city in enumerate(range(MAX_CITIES, top - 1, -1), 1):
            shown += ["## Layer %d" % layer, _seen_without(
                content, history, city, {"city/%d/old-heart" % city})]
        keys.append("Mound %d (seed %d)" % (n, history.seed))
        for letter, (origin, look, met) in zip("ABC", asked):
            maker = helpers.city_facts(state, origin)
            keys.append("Thing %s%s: made in layer %d, whose heart was %s and "
                        "which lived on %s; marked with %s; met in layers %s"
                        % (letter, " (%s)" % CHARGES if look[1] not in
                           hearts + living else "", MAX_CITIES + 1 - origin,
                           maker["heart"], maker["livelihood"], look[1],
                           ", ".join(str(MAX_CITIES + 1 - c) for c in sorted(
                               met, reverse=True))))
    return shown, keys


def _seen_without(content, history, city, left_out):
    """What can be seen in one city, as one line, without some records."""
    facts = {r.key: r for r in history.records if r.what == "fact"}
    records = [r for r in history.records if r.city == city
               and r.key not in left_out and not is_about_names(r)]
    return " ".join(" ".join(_seen_in(content, records, facts, city)).split())


def below(content, first):
    shown, keys = [BELOW], []
    for n in range(1, LINE_UPS + 1):
        seed = first + n - 1
        r = stream(seed, "readers/below")
        city = r.between(FIRST + 1, MAX_CITIES)
        own = helpers.history(content, seed)
        # The candidates are cities below, so they died the same way.
        fall = time_marks.cities_of(content, own)[city - 1].value["fall/kind"]
        candidates, other = [own], seed + 1000
        while len(candidates) < 3:
            history = helpers.history(content, other)
            other += 1
            if time_marks.cities_of(content, history)[city - 1].value[
                    "fall/kind"] == fall:
                candidates.append(history)
        order_ = r.shuffle([0, 1, 2])
        shown += ["## Task %d" % n, "The city: " + _seen_without(
            content, own, city, {"city/%d/old-heart" % city})]
        for letter, i in zip("ABC", order_):
            shown.append("%s. %s" % (letter, _seen_without(
                content, candidates[i], city - 1, ())))
        keys.append("Task %d: %s (seed %d, layer %d; the others seeds %d "
                    "and %d)" % (n, "ABC"[order_.index(0)], seed,
                                 MAX_CITIES + 1 - city,
                                 *[h.seed for h in candidates[1:]]))
    return shown, keys


def what_next(content, first):
    uses = content.trait("find", "use")
    shown, keys, seed = [WHAT_NEXT], [], first
    while len(keys) < NEXT:
        history = helpers.history(content, seed)
        seed += 1
        again = [(o, look, c, met) for o, look, met in _things(
            content, history) for c in sorted(met)
            if c - 1 in met and o >= FIRST]
        if not again:
            continue
        r = stream(history.seed, "readers/next")
        origin, look, city, met = r.pick(again)
        key = [k for k in (r_.key for r_ in history.records)
               if k.startswith("city/%d/find/" % city) and k.endswith("/use")
               and {x.key: x.value for x in history.records}[
                   k[:-len("use")] + "origin"] == "city/%d/work" % origin][0]
        wrong = [u.id for u in uses.options if u.id != met[city]]
        picked = [met[city]] + [wrong.pop(r.below(len(wrong)))
                                for _ in range(2)]
        order_ = r.shuffle([0, 1, 2])
        n = len(keys) + 1
        # In the words of the chronicle, which the city's own lines don't
        # use, so that a line matched word for word is no answer.
        shown += ["## Task %d" % n, "The thing: %s. In the city before: %s"
                  % (_named(content, look), uses.option_for(
                      met[city - 1]).text),
                  "The city: " + _seen_without(content, history, city, {key})]
        shown += ["%s. %s" % (letter, uses.option_for(picked[i]).text)
                  for letter, i in zip("ABC", order_)]
        keys.append("Task %d: %s, %s (seed %d, layer %d)" % (
            n, "ABC"[order_.index(0)], met[city], history.seed,
            MAX_CITIES + 1 - city))
    return shown, keys


TASKS = {"order": order, "warning": warning, "surprise": surprise,
         "follow": follow, "below": below, "next": what_next}


def main(arguments=None):
    parser = argparse.ArgumentParser(prog="python3 -m histgen.tests.readers")
    parser.add_argument("task", choices=sorted(TASKS))
    parser.add_argument("first", type=int)
    parser.add_argument("--out", required=True, metavar="FILE")
    parser.add_argument("--keys", required=True, metavar="FILE")
    args = parser.parse_args(arguments)
    shown, keys = TASKS[args.task](helpers.real_content(), args.first)
    for path, parts in ((args.out, [
            part if "\n" in part else textwrap.fill(
                part, WIDTH, break_on_hyphens=False) for part in shown]),
                        (args.keys, keys)):
        with open(path, "w", encoding="utf-8") as f:
            f.write("\n\n".join(part.strip("\n") for part in parts) + "\n")


if __name__ == "__main__":
    main()
