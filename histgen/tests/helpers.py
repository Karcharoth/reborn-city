"""Things several test modules need. The files in tests/data are worked
examples: content, and the records it must give, made by another program."""
import json
import os
import shutil
import tempfile

from histgen import content as content_module
from histgen import rawfile
from histgen.content import Outside
from histgen.generate import Sources, generate

DATA = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data")
REAL = os.path.join(os.path.dirname(os.path.dirname(
    os.path.abspath(__file__))), "data")
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(
    os.path.abspath(__file__))))


def expected_lines(name):
    with open(os.path.join(DATA, name + ".records"), encoding="utf-8") as f:
        return f.read().splitlines()


def chosen_values(name):
    """The value of everything that was a choice in an example."""
    values = {}
    for line in expected_lines(name):
        record = json.loads(line)
        if record["how"] != "fixed":
            values[record["key"]] = record.get("value", "yes")
    return values


def two_content():
    return content_module.load(os.path.join(DATA, "two-cities"))


def two_cities(content=None):
    """The worked history of four cities."""
    return generate(1, content or two_content(), 4,
                    chosen_values("two-cities"))


LATER_OUTSIDE = Outside(names={"god": {"old": "god", "by": "people"}},
                        listed=(("reuse", "item"),))


def _gods(state, parent):
    if parent == "city/4":
        return [(1, {"old": "", "by": "city/4/people/1"})]
    return [(1, {"old": "", "by": "city/7/people/1"}),
            (2, {"old": "city/4/god/1", "by": "city/7/people/1"}),
            (5, {"old": "city/4/god/1", "by": "city/7/people/2"})]


def _peoples(state, parent):
    return [(1, {})] if parent == "city/4" else [(1, {}), (2, {})]


def _old_objects(state, asking):
    return [(r.key, 2) for r in state.records
            if r.trait == "object" and r.city < asking.city]


LATER_SOURCES = Sources(
    slots={"god": _gods, "people": _peoples},
    options={("reuse", "item"): _old_objects},
    fixed={("god", "from"): lambda state, asking:
           [asking.names["old"]] if asking.names["old"] else [],
           ("god", "keeper"): lambda state, asking: [asking.names["by"]]})


def later_content():
    return content_module.load(os.path.join(DATA, "later-packages"),
                               LATER_OUTSIDE)


def later_history(**changes):
    values = dict(chosen_values("later-packages"), **{"city/4/reuse/1": "no"})
    values.update(changes)
    return generate(1, later_content(), [4, 7], values, LATER_SOURCES)


def lines(history):
    return [rawfile.write_record(r) for r in history.records]


class Folder:
    """A temporary directory of content files, removed with the test."""

    def __init__(self, test, copy_of=None):
        self.path = tempfile.mkdtemp()
        test.addCleanup(shutil.rmtree, self.path)
        if copy_of:
            for name in sorted(os.listdir(copy_of)):
                shutil.copy(os.path.join(copy_of, name), self.path)

    def file(self, name):
        return os.path.join(self.path, name)

    def read(self, name):
        with open(self.file(name), encoding="utf-8") as f:
            return f.read()

    def write(self, name, text):
        with open(self.file(name), "w", encoding="utf-8", newline="") as f:
            f.write(text)
        return self.file(name)

    def load(self, outside=None):
        return content_module.load(self.path, outside)
