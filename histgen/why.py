"""Explains a fact: what led to it, and what led to that."""
import textwrap

from histgen.check import draw_for
from histgen.choose import anomaly_key
from histgen.model import HistoryError, split_reason

WIDTH = 78


def _wrap(text, indent):
    return textwrap.wrap(text, WIDTH, initial_indent=" " * indent,
                         subsequent_indent=" " * indent,
                         break_long_words=False, break_on_hyphens=False)


class _Why:
    def __init__(self, history, content, depth):
        self.content = content
        self.depth = depth
        self.by_key = {r.key: r for r in history.records}
        self.by_hand = {entry.partition("=")[0] for entry in history.set}
        self.lines = []
        self.shown = {}     # key -> whether its reasons were shown too
        self.home = None

    def city(self, number):
        name = self.by_key.get("city/%d/name" % number)
        return name.value if name else "city %d" % number

    def title(self, record):
        """One line: the fact, its city if that is another, and its odds."""
        line = record.key
        if record.what == "fact":
            line += " = " + record.value
        if record.city not in (0, self.home):
            line += ", in " + self.city(record.city)
        if record.how == "fixed":
            line += "  (not a choice)"
        elif record.how == "anomaly":
            line += "  (the anomaly of %s)" % self.city(record.city)
        else:
            line += "  (%s%d in %d)" % ("chance, " if record.how == "roll"
                                        else "", record.won, record.total)
        if record.key in self.by_hand or (
                record.how == "anomaly"
                and anomaly_key(record.of) in self.by_hand):
            line += " (set by hand)"
        return line

    def explain(self, key, level):
        record = self.by_key[key]
        indent = " " * (4 * level)
        line = indent + self.title(record)
        cut = self.depth is not None and level >= self.depth
        if key in self.shown and (self.shown[key] or cut):
            self.lines.append(line + " (above)")
            return
        self.lines.append(line)
        self.shown[key] = not cut or not record.why
        if cut:
            return
        if record.how == "anomaly":
            self.lines.append(indent + "  Usual: %s." % record.expected)
            self.reasons(record, record.against, level)
            self.lines.append(indent + "  But:")
        self.reasons(record, record.why, level)

    def reasons(self, record, reasons, level):
        content = self.content
        loud = content.loud_keys(self.by_key, record.city)
        for reason in reasons:
            clause_id, keys = split_reason(reason)
            found = (content.clauses.get(clause_id)
                     or content.oddities.get(clause_id))
            if found is None:
                raise HistoryError("there is no clause called %s" % clause_id)
            text = found[1].text
            louder = [self.by_key[key].trait for key
                      in content.made_louder(*found, keys, loud)]
            if louder:
                text += " (Counted three times: %s %s loud here.)" % (
                    " and ".join(louder), "was" if len(louder) == 1
                    else "were")
            self.lines += _wrap(text, 4 * level + 2)
            for cause in keys:
                self.explain(cause, level + 1)


def _odds(draw, key):
    if draw is None:
        return ["", "It was not a choice, so there are no odds."]
    if isinstance(draw, list):
        return _odd_odds(draw, key)
    return ["", "The odds, out of %d:" % draw.total()] + _rows(draw)


def _odd_odds(odds, key):
    """What could be odd in the city, and the odds of this fact otherwise."""
    lines = ["", "What could be odd here, out of %d:"
             % sum(odd.oddity.weight for odd in odds)]
    wide = max(len(odd.oddity.id) for odd in odds)
    for odd in odds:
        lines.append("  %-*s %4d   %s = %s, where %s was usual" % (
            wide, odd.oddity.id, odd.oddity.weight, odd.trait.name,
            odd.oddity.option, odd.usual.option.id))
    draw = [odd.draw for odd in odds if odd.asking.key == key][0]
    return lines + ["", "The usual odds, out of %d:" % draw.total()
                    ] + _rows(draw)


def _rows(draw):
    lines = []
    wide = max(len(row.option.id) for row in draw.rows)
    for row in draw.rows:
        parts = ["base %d" % row.option.weight]
        for fired in row.fired:
            parts.append("%s %+d%s" % (fired.clause.id, fired.weight,
                                       " (sure)" if fired.clause.sure else ""))
        lines.append("  %-*s %4d   %s" % (wide, row.option.id, row.weight,
                                          ", ".join(parts)))
    return lines


def why(history, content, key, depth=None, odds=False, sources=None):
    """The explanation as text. history has the open records only."""
    shown = _Why(history, content, depth)
    if key not in shown.by_key:
        raise HistoryError("there is no record called %s" % key)
    record = shown.by_key[key]
    shown.home = record.city
    shown.explain(key, 0)
    lines = shown.lines
    if record.what == "thing":
        facts = [r.key for r in history.records
                 if r.of == key and r.what == "fact"]
        if facts:
            lines += ["  Its facts:"] + ["    " + k for k in facts]
    if odds:
        lines += _odds(draw_for(history, content, key, sources), key)
    return "\n".join(lines) + "\n"
