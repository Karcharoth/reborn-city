"""Explains a fact: what led to it, and what led to that."""
import textwrap

from histgen.check import draw_for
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

    def title(self, record):
        """One line: the fact, its city if that is another, and its odds."""
        line = record.key
        if record.what == "fact":
            line += " = " + record.value
        if record.city not in (0, self.home):
            name = self.by_key.get("city/%d/name" % record.city)
            line += ", in " + (name.value if name
                               else "city %d" % record.city)
        if record.how == "fixed":
            line += "  (not a choice)"
        else:
            line += "  (%s%d in %d)" % ("chance, " if record.how == "roll"
                                        else "", record.won, record.total)
        if record.key in self.by_hand:
            line += " (set by hand)"
        return line

    def explain(self, key, level):
        record = self.by_key[key]
        indent = 4 * level
        line = " " * indent + self.title(record)
        cut = self.depth is not None and level >= self.depth
        if key in self.shown and (self.shown[key] or cut):
            self.lines.append(line + " (above)")
            return
        self.lines.append(line)
        self.shown[key] = not cut or not record.why
        if cut:
            return
        for reason in record.why:
            clause_id, keys = split_reason(reason)
            _, clause = self.content.clauses[clause_id]
            self.lines += _wrap(clause.text, indent + 2)
            for cause in keys:
                self.explain(cause, level + 1)


def _odds(draw):
    if draw is None:
        return ["", "It was not a choice, so there are no odds."]
    lines = ["", "The odds, out of %d:" % draw.total()]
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
        lines += _odds(draw_for(history, content, key, sources))
    return "\n".join(lines) + "\n"
