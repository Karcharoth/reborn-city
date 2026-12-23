"""What a history is made of: records, their keys, and the list of them.

A record is a thing (a city, a god, a fall) or a fact (one statement about a
thing). SCHEMA below is the only description of its fields; the writer, the
loader and the checker all use it.

A key is a path. world, city/4, city/4/fall and city/4/god/2 are things;
city/4/god/2/domain and city/4/god/2/keeps/1 are facts. A reason is one string:
a clause id, then the 1 to 3 keys it rests on, separated by spaces.
"""
import re
from dataclasses import dataclass, field

# Which generator made a file. Raise it by one whenever a change to the code
# alters what the same seed and the same content files give.
CODE = 4

MAX_CITIES = 15
MAX_RECORDS = 16384
MANY_IN_ONE_CITY = 1000
MAX_WHY = 4
MAX_REASON_KEYS = 3
MAX_KEY = 45
MAX_VALUE = 79
MAX_WEIGHT = 1 << 32
HIDDEN = "x/"
WHAT = ("thing", "fact")
HOW = ("fixed", "roll", "derived", "anomaly")

# Field, type ("str", "int" or "list" of strings), and the default that is left
# out of the file. None means that the field must be there.
SCHEMA = (
    ("key", "str", None),
    ("city", "int", None),
    ("what", "str", None),
    ("of", "str", ""),
    ("trait", "str", None),
    ("value", "str", ""),
    ("how", "str", None),
    ("won", "int", 0),
    ("total", "int", 0),
    ("why", "list", []),
    ("expected", "str", ""),
    ("against", "list", []),
    ("sealed", "int", 0),
)

_NUMBER = re.compile(r"(?:0|-?[1-9][0-9]*)\Z")
_PART = re.compile(r"[a-z0-9-]+\Z")
_CONTROL = re.compile(r"[\x00-\x1f\x7f-\x9f]")


class HistoryError(Exception):
    """A history cannot be made, read or followed any further."""


@dataclass
class Record:
    key: str
    city: int
    what: str
    trait: str
    how: str
    of: str = ""
    value: str = ""
    won: int = 0
    total: int = 0
    why: list = field(default_factory=list)
    expected: str = ""
    against: list = field(default_factory=list)
    sealed: int = 0


@dataclass
class History:
    """A header and its records, in order."""
    code: int
    rules: str
    texts: str
    seed: int
    set: list
    cities: int
    records: list


def is_number(text):
    """Whether text is a whole number spelled the one way we allow."""
    return _NUMBER.match(text) is not None


def is_part(text):
    """Whether text can be one part of a key."""
    return _PART.match(text) is not None


def is_count(text):
    """Whether text can be the number of a thing or a fact in a key."""
    return is_number(text) and text[0] not in "0-"


def has_control(text):
    return _CONTROL.search(text) is not None


def size(text):
    """Length in bytes, as C will count it."""
    return len(text.encode("utf-8", "surrogatepass"))


def is_hidden(record):
    return record.sealed != 0 or record.key.startswith(HIDDEN)


def make_reason(clause_id, keys):
    return " ".join([clause_id] + list(keys))


def split_reason(reason):
    """The clause id and the list of keys."""
    parts = reason.split(" ")
    return parts[0], parts[1:]
