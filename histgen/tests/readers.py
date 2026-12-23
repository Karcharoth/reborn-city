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

The tasks begin with the third city. The first two are villages or little more,
with no ruler and hardly a craft, and there is not much to see in them.
"""
import argparse
import textwrap

from histgen.chronicle import seen, years
from histgen.model import MAX_CITIES, split_reason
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
            for name in ("metal", "writing", "signs", "chase"):
                if time_marks.is_worse(cities, city, name):
                    keys.append("City %d has worse %s than city %d: %s" % (
                        city - FIRST + 1, name, city - FIRST,
                        _first_reason(content, cities[city].why[name])))
    return shown, keys


TASKS = {"order": order, "warning": warning, "surprise": surprise}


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
