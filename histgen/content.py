"""Loads the content files: what can be true of a city, and why.

Content is plain text, one name:value line each, in the format src/parser.c
reads. A directory holds the files; *.txt are read in name order, then
sealed*.b64, which hold the same text in base64. The order of the lines is the
order in which a city's facts are decided.

Everything that can be wrong with a file is refused here, with its name and
line, so that the generator may trust what it is given. An error in a sealed
file says nothing else.

Two things a city's traits may have besides clauses. The repeated trait 'loud'
names the one or two root facts that a city is about; choose.py lets reasons
that rest on those count for more. A trait marked 'may-be-odd' has oddities,
which are clauses for the one fact in each city that goes against its pattern,
and for each option a 'usual' sentence, told when that was to be expected.

Whatever is made must be there to be noticed. 'seen' lines say how, for a trait
or for one option of it. A main fact needs three ways, one of them a matter of
what the player does; a trait marked 'minor' is a detail of another. A 'same'
line shows, in the ground, that the city before had the very same option.
A trait marked 'coined' has values that code makes up, so it may be a roll
without a reason; if it lists options, they are the changes of sound that
words.txt has, each with its sentence. That file and blocked.txt hold words and
not declarations: words.py reads them.
A clause may have a 'seen' line too, which is shown in place of its option's
where it is the reason that is told. Options with a 'rank' stand in an order
that people would sooner go up than down. Where a city has a lower one than the
city before it, the 'lost' line of the reason shows what was lost, and why.
Under the options of the heart, 'ruin' says what the next city has of it, and
'inside' where in it things are kept, as the opening of a sentence.

The data cannot say everything. Outside, below, lists what the calling code
decides instead.
"""
import base64
import binascii
import os
from dataclasses import dataclass, field

from histgen import things
from histgen.model import (MAX_REASON_KEYS, HIDDEN, has_control, is_count,
                           is_number, is_part, size)
from histgen.rng import _fnv1a
from histgen.words import FILES as WORD_FILES
from histgen.words import Reader

MAX_LINE = 900
MAX_NAME = 15
MAX_ID = 23
MAX_AMOUNT = 1000000
MAX_DIGITS = 11
SURE = 100
MIN_WORDS = 8
STARTS = ("own", "city", "prev", "world", "it")
OPERATORS = ("=", "!=", "<=", ">=")
EXISTS = ("absent", "present")      # operators without a right side
SEEN = ("look", "play")
WAYS = 3                # how many ways there must be to notice a main fact
HEART = "heart"         # the trait of a city with 'ruin' and 'inside' lines
LOUD = "loud"           # the trait of a city that names its loud roots
QUIET = "none"          # its option that names no root
# Lines that end in free text, which may hold a colon: 'text' first.
TEXT_LINES = ("text", "seen", "ruin", "inside", "same", "lost", "called",
              "of", "part")


@dataclass
class Outside:
    """What code decides, as far as the loader must know it.

    names   for each kind, the names its clauses may start a path with, and
            the kind of thing each stands for
    listed  (kind, trait) pairs whose options are worked out by code
    """
    names: dict = field(default_factory=lambda: dict(things.NAMES))
    listed: tuple = (("city", "name"), ("king", "name"), ("tongue", "law"),
                     ("tongue", "law2"))


class ContentError(Exception):
    """A fault in a content file."""


@dataclass
class Option:
    id: str
    weight: int
    where: tuple
    text: str = ""
    low: int = None
    high: int = None
    free: bool = False      # stays in the draw without a clause
    seen: str = ""          # what shows this option and no other
    ruin: str = ""          # what the next city has of it
    inside: str = ""        # where in it things are kept; opens a sentence
    same: str = ""          # what shows that the city before had it too
    called: str = ""        # how it is spoken of; ends a sentence
    of: dict = field(default_factory=dict)  # kind of thing -> its texts
    part: str = ""          # what is left of it, or can be made out of it
    rank: int = None        # its place among options that can be lost


@dataclass
class Step:
    """One move along a path: to a thing, to a fact, or to the thing's city."""
    move: str               # "thing", "fact" or "city"
    name: str = ""
    number: str = ""        # "", a number, "*" or "#"


@dataclass
class Path:
    text: str
    start: str
    steps: list
    kind: str               # the kind of thing it ends at or whose fact it is
    trait: object = None    # the Trait it ends at, or None for a thing
    group: int = -1         # index of the step that means "any thing"
    many: bool = False      # ends at any one of a repeated fact
    others: bool = False    # has reached others of the owner's own kind


@dataclass
class Condition:
    path: Path
    op: str                 # one of OPERATORS or of EXISTS
    literal: str = ""
    other: Path = None
    where: tuple = None

    def __post_init__(self):
        """plain: it compares the one fact of a thing with a word. Most do, and
        choose.py has a short way with them."""
        steps = self.path.steps
        self.plain = (self.op in ("=", "!=") and self.other is None
                      and self.path.trait.type != "int" and len(steps) == 1
                      and steps[0].move == "fact" and not steps[0].number
                      and not self.path.many)


@dataclass
class Clause:
    id: str
    option: str             # an option id, "*", or "" if path is set
    weight: int
    sure: bool
    where: tuple
    path: Path = None
    conditions: list = field(default_factory=list)
    text: str = ""
    seen: str = ""          # shown in place of its option's line
    lost: str = ""          # what shows that the city before had better


class Oddity(Clause):
    """A clause for something that goes against the pattern of its city."""


@dataclass
class Usual:
    """What is said of an option that was to be expected and did not come."""
    id: str
    where: tuple
    text: str = ""


@dataclass
class Trait:
    name: str
    kind: str
    type: str               # "sym", "int", "text" or "ref"
    where: tuple
    position: int
    ref: str = ""
    root: bool = False
    fixed: bool = False
    chance: bool = False
    coined: bool = False    # code makes up its values
    stub: bool = False
    minor: bool = False     # a detail of another fact
    low: int = 1            # how many facts of this trait
    high: int = 1
    repeats: bool = False
    seen: list = field(default_factory=list)
    same: str = ""          # for every option without such a line of its own
    when: list = field(default_factory=list)
    options: list = field(default_factory=list)
    clauses: list = field(default_factory=list)
    sealed: bool = False
    may_be_odd: bool = False
    usual: list = field(default_factory=list)
    oddities: list = field(default_factory=list)
    index: object = field(default=None, repr=False, compare=False)

    @property
    def free(self):
        """Whether chance alone may decide it."""
        return self.root or self.chance or self.coined

    def usual_for(self, value):
        """The Usual of an option, or None."""
        for usual in self.usual:
            if usual.id == value:
                return usual
        return None

    def same_for(self, value):
        """What shows that the city before had this value too, or ""."""
        option = self.option_for(value)
        return option.same or self.same if option else ""

    def is_loss(self, value, before):
        """Whether this value has a lower rank than what was there before."""
        now, then = self.option_for(value), self.option_for(before)
        return (now is not None and then is not None
                and now.rank is not None and now.rank < then.rank)

    def option_for(self, value):
        """The option a value belongs to: its band, if it is a number."""
        for option in self.options:
            if self.type == "int":
                # int() itself refuses a number that is thousands of digits.
                if (len(value) <= MAX_DIGITS
                        and option.low <= int(value) <= option.high):
                    return option
            elif option.id == value:
                return option
        return None


@dataclass
class Thing:
    name: str
    parent: str
    where: tuple
    position: int
    fixed: bool = False
    stub: bool = False
    single: bool = False    # at most one, so its key has no number
    no: int = None
    clauses: list = field(default_factory=list)
    traits: list = field(default_factory=list)      # all, in order
    children: list = field(default_factory=list)    # names of kinds
    sealed: bool = False
    index: object = field(default=None, repr=False, compare=False)


@dataclass
class Place:
    """What a key means, according to the declarations."""
    kind: str
    thing: str              # key of the thing: itself, or a fact's owner
    parent: str             # key of the thing's own parent
    city: int
    trait: object = None
    number: int = 0


class Content:
    """The loaded declarations.

    things  name -> Thing
    order   what to decide, in order: ("block", thing, [traits]) for a thing
            and the traits right after it, ("trait", thing, trait) for a trait
            declared away from its thing
    clauses id -> (Thing or Trait, Clause)
    oddities id -> (Trait, Oddity); no clause has the same id
    loud    the trait that names a city's loud roots, or None
    odd     the traits that may be odd, in order. The last is the anchor: it
            takes the anomaly if none before it did
    words   the Words that tongues are made from, or None
    """

    def __init__(self, outside):
        self.outside = outside
        self.things = {}
        self.order = []
        self.clauses = {}
        self.oddities = {}
        self.loud = None
        self.odd = []
        self.words = None
        self.rules = ""
        self.texts = ""

    def trait(self, kind, name):
        for trait in self.things[kind].traits:
            if trait.name == name:
                return trait
        return None

    def loud_keys(self, by_key, city):
        """The keys of a city's loud root facts, loudest first."""
        if self.loud is None:
            return []
        own = "city/%d" % city
        named = [by_key.get("%s/%s/%d" % (own, LOUD, n))
                 for n in range(1, self.loud.high + 1)]
        return ["%s/%s" % (own, record.value) for record in named
                if record is not None and record.value != QUIET]

    def made_louder(self, owner, clause, keys, loud):
        """Those of a reason's keys that are loud, if that counts for it.

        loud is what loud_keys() gave for the city being decided about. The
        roots, and all else that comes before the loud trait, are decided
        before anything is loud, and an oddity is no part of the pattern that
        loudness makes.
        """
        if (clause.sure or isinstance(clause, Oddity) or self.loud is None
                or owner.position <= self.loud.position):
            return []
        return [key for key in loud if key in keys]

    def in_city(self, kind):
        while kind != "world":
            if kind == "city":
                return True
            kind = self.things[kind].parent
        return False

    def locate(self, key):
        """The Place of a key, or None if no such key is possible."""
        if key.startswith(HIDDEN):
            place = self.locate(key[len(HIDDEN):])
            return place if place and not key[2:].startswith(HIDDEN) else None
        parts = key.split("/")
        if parts[0] == "world":
            place, at = Place("world", "world", "", 0), 1
        elif (parts[0] == "city" and len(parts) > 1 and is_count(parts[1])
              and len(parts[1]) < 4):
            place = Place("city", "city/" + parts[1], "world", int(parts[1]))
            at = 2
        else:
            return None
        while at < len(parts):
            name = parts[at]
            number = parts[at + 1] if at + 1 < len(parts) else ""
            counted = is_count(number) and len(number) < 6
            if name in self.things[place.kind].children and name != "city":
                many = not self.things[name].single
                if many and not counted:
                    return None
                at += 2 if many else 1
                place = Place(name, "/".join(parts[:at]), place.thing,
                              place.city)
                continue
            trait = self.trait(place.kind, name)
            if trait is None or (trait.repeats and not counted):
                return None
            at += 2 if trait.repeats else 1
            if at != len(parts):
                return None
            place.trait = trait
            place.number = int(number) if trait.repeats else 0
        return place


class _Loader:
    def __init__(self, outside):
        self.content = Content(outside)
        self.outside = outside
        self.thing = None       # the thing or trait that lines now add to
        self.trait = None
        self.last = None        # the last option or clause
        self.sentences = {}
        self.position = 0
        self.sealed = False
        self.where = None
        self.unresolved = []    # (owner, list to add to, fields, where)
        self.words = Reader(self.fail, lambda: self.where)

    # Errors. Nothing else in this module may raise ContentError.

    def fail(self, message, where=None):
        name, line, sealed = where or self.where
        if sealed:
            raise ContentError("%s:%d" % (name, line)) from None
        raise ContentError("%s:%d: %s" % (name, line, message)) from None

    # Lines

    def read_file(self, name, text, sealed):
        self.thing = self.trait = self.last = None
        self.sealed = sealed
        lines = text.split("\n")
        if lines[-1] == "":
            lines.pop()
        for i, line in enumerate(lines):
            self.where = (name, i + 1, sealed)
            # Comments too: the game's reader would cut a long one in two.
            if size(line) >= MAX_LINE - 1:
                self.fail("the line is too long")
            if line == "" or line.startswith("#"):
                continue
            if has_control(line):
                self.fail("the line has a control character")
            if line[0] == " ":
                self.fail("the line is indented")
            if name in WORD_FILES:
                self.words.line(name, line)
            else:
                self.read_line(line)

    def read_line(self, line):
        name, _, rest = line.partition(":")
        handler = {
            "thing": (self.line_thing, 2, 2), "no": (self.line_no, 1, 1),
            "trait": (self.line_trait, 3, 4),
            "root": (self.line_flag, 1, 1), "fixed": (self.line_flag, 1, 1),
            "chance": (self.line_flag, 1, 1), "stub": (self.line_flag, 1, 1),
            "coined": (self.line_flag, 1, 1),
            "single": (self.line_flag, 1, 1), "minor": (self.line_flag, 1, 1),
            "may-be-odd": (self.line_flag, 1, 1),
            "usual": (self.line_usual, 1, 1),
            "oddity": (self.line_oddity, 3, 3),
            "repeats": (self.line_repeats, 2, 2),
            "seen": (self.line_seen, 2, 2), "ruin": (self.line_ruin, 1, 1),
            "inside": (self.line_inside, 1, 1),
            "same": (self.line_same, 2, 2),
            "called": (self.line_called, 1, 1), "of": (self.line_of, 2, 2),
            "part": (self.line_part, 1, 1),
            "lost": (self.line_lost, 2, 2), "rank": (self.line_rank, 1, 1),
            "when": (self.line_when, 2, 3),
            "option": (self.line_option, 2, 2),
            "range": (self.line_range, 2, 2),
            "clause": (self.line_clause, 3, 3), "if": (self.line_if, 2, 3),
            "text": (self.line_text, 1, 1),
        }.get(name)
        if handler is None:
            self.fail("unknown line '%s'" % name)
        function, low, high = handler
        if name in TEXT_LINES:
            fields = rest.split(":", high - 1)
        else:
            fields = rest.split(":")
        if not low <= len(fields) <= high:
            self.fail("'%s' has the wrong number of fields" % name)
        if any(f.strip() == "" for f in fields):
            self.fail("empty field")
        if function == self.line_flag:
            function(name, *fields)
        else:
            function(*fields)

    def number(self, text, low=-MAX_AMOUNT):
        if not is_number(text):
            self.fail("'%s' is not a number" % text)
        value = int(text) if len(text) < 9 else MAX_AMOUNT + 1
        if not low <= value <= MAX_AMOUNT:
            self.fail("'%s' is out of range" % text)
        return value

    def name(self, text, longest):
        if not is_part(text):
            self.fail("'%s' is not a name" % text)
        if len(text) > longest:
            self.fail("the name '%s' is too long" % text)
        return text

    def need_owner(self):
        if self.thing is None:
            self.fail("this line belongs to no thing or trait")
        return self.trait or self.thing

    def need_trait(self):
        self.need_owner()
        if self.trait is None:
            self.fail("this line belongs under a trait")
        return self.trait

    def line_thing(self, name, parent):
        self.name(name, MAX_NAME)
        things = self.content.things
        if name in things:
            self.fail("the thing '%s' is declared twice" % name)
        if name.isdigit() or name in ("own", "prev", "it", "x"):
            self.fail("the name '%s' is reserved" % name)
        expected = {"world": "-", "city": "world"}.get(name)
        if expected is not None and parent != expected:
            self.fail("the parent of '%s' is '%s'" % (name, expected))
        if name != "world":
            if parent not in things:
                self.fail("unknown thing '%s'" % parent)
            if self.content.trait(parent, name):
                self.fail("'%s' already has a trait '%s'" % (parent, name))
            things[parent].children.append(name)
        self.position += 1
        self.thing = Thing(name, "" if name == "world" else parent,
                           self.where, self.position, sealed=self.sealed)
        self.trait = self.last = None
        things[name] = self.thing
        self.content.order.append(("block", self.thing, []))

    def line_trait(self, name, kind, type_, ref=""):
        self.name(name, MAX_NAME)
        if name.isdigit() or name in STARTS or name == "x":
            self.fail("the name '%s' is reserved" % name)
        if kind not in self.content.things:
            self.fail("unknown thing '%s'" % kind)
        thing = self.content.things[kind]
        if self.content.trait(kind, name) or name in thing.children:
            self.fail("'%s' already has '%s'" % (kind, name))
        if type_ not in ("sym", "int", "text", "ref"):
            self.fail("unknown type '%s'" % type_)
        if (type_ == "ref") != (ref != ""):
            self.fail("only 'ref' names a kind of thing, and it must")
        if ref and ref not in self.content.things:
            self.fail("unknown thing '%s'" % ref)
        self.position += 1
        self.thing = thing
        self.trait = Trait(name, kind, type_, self.where, self.position, ref,
                           sealed=self.sealed)
        self.last = None
        thing.traits.append(self.trait)
        order = self.content.order
        if order[-1][0] == "block" and order[-1][1] is thing:
            order[-1][2].append(self.trait)
        else:
            order.append(("trait", thing, self.trait))

    def line_flag(self, flag, value):
        owner = self.need_owner()
        if value != "yes":
            self.fail("'%s' can only be 'yes'" % flag)
        field_ = flag.replace("-", "_")
        if not hasattr(owner, field_):
            self.fail("'%s' does not belong here" % flag)
        if getattr(owner, field_):
            self.fail("'%s' is given twice" % flag)
        setattr(owner, field_, True)

    def line_no(self, weight):
        owner = self.need_owner()
        if self.trait is not None:
            self.fail("'no' belongs under a thing")
        if owner.no is not None:
            self.fail("'no' is given twice")
        owner.no = self.number(weight, 1)

    def line_repeats(self, low, high):
        trait = self.need_trait()
        if trait.repeats:
            self.fail("'repeats' is given twice")
        trait.repeats = True
        trait.low = self.number(low, 0)
        trait.high = self.number(high, 1)
        if trait.low > trait.high:
            self.fail("the minimum is above the maximum")

    def line_seen(self, how, text):
        trait = self.need_trait()
        if how not in SEEN:
            self.fail("'seen' needs 'look' or 'play'")
        if self.last is None:
            trait.seen.append((how, text))
            return
        if not isinstance(self.last, (Option, Clause)):
            self.fail("'seen' belongs under a trait, an option or a clause")
        if how != "look":
            self.fail("an option or a clause can only have 'seen:look'")
        if self.last.seen:
            self.fail("'seen' is given twice for '%s'" % self.last.id)
        self.last.seen = text

    def line_lost(self, how, text):
        self.need_trait()
        if how != "look":
            self.fail("'lost' needs 'look'")
        if not isinstance(self.last, Clause) or isinstance(self.last, Oddity):
            self.fail("'lost' belongs under a clause")
        if self.last.lost:
            self.fail("'lost' is given twice for '%s'" % self.last.id)
        self.last.lost = text

    def line_rank(self, rank):
        trait = self.need_trait()
        if (not isinstance(self.last, Option) or trait.kind != "city"
                or trait.type != "sym" or trait.repeats):
            self.fail("'rank' is for the options of single 'sym' facts of a "
                      "city")
        if self.last.rank is not None:
            self.fail("'rank' is given twice for '%s'" % self.last.id)
        self.last.rank = self.number(rank, 0)

    def of_option(self, what):
        """The option that a line of its own belongs under."""
        self.need_trait()
        if not isinstance(self.last, Option):
            self.fail("'%s' belongs under an option" % what)
        return self.last

    def line_called(self, text):
        option = self.of_option("called")
        if option.called:
            self.fail("'called' is given twice for '%s'" % option.id)
        option.called = text

    def line_of(self, kind, text):
        option = self.of_option("of")
        self.name(kind, MAX_ID)
        option.of.setdefault(kind, []).append(text)

    def line_part(self, text):
        option = self.of_option("part")
        if option.part:
            self.fail("'part' is given twice for '%s'" % option.id)
        option.part = text

    def line_ruin(self, text):
        self.of_heart("ruin", text)

    def line_inside(self, text):
        self.of_heart("inside", text)

    def of_heart(self, what, text):
        trait = self.need_trait()
        if (not isinstance(self.last, Option) or trait.kind != "city"
                or trait.name != HEART):
            self.fail("'%s' belongs under an option of '%s'" % (what, HEART))
        if getattr(self.last, what):
            self.fail("'%s' is given twice for '%s'" % (what, self.last.id))
        setattr(self.last, what, text)

    def line_same(self, how, text):
        trait = self.need_trait()
        if how != "look":
            self.fail("'same' needs 'look'")
        if trait.kind != "city" or trait.type != "sym" or trait.repeats:
            self.fail("'same' is for single 'sym' facts of a city")
        if self.last is not None and not isinstance(self.last, Option):
            self.fail("'same' belongs under a trait or an option")
        owner = self.last or trait
        if owner.same:
            self.fail("'same' is given twice")
        owner.same = text

    def line_when(self, *fields):
        trait = self.need_trait()
        self.unresolved.append((trait, None, trait.when, fields, self.where))

    def line_option(self, id_, weight):
        trait = self.need_trait()
        if trait.type == "ref":
            self.fail("the options of a 'ref' come from code")
        if trait.type == "text":
            if size(id_) > MAX_ID:
                self.fail("the name '%s' is too long" % id_)
        else:
            self.name(id_, MAX_ID)
        if trait.type == "int" and is_number(id_):
            self.fail("a band needs a name that is not a number")
        if any(o.id == id_ for o in trait.options):
            self.fail("the option '%s' is given twice" % id_)
        self.last = Option(id_, self.number(weight, 0), self.where)
        trait.options.append(self.last)

    def line_range(self, low, high):
        trait = self.need_trait()
        option = self.last
        if trait.type != "int" or not isinstance(option, Option):
            self.fail("'range' belongs under an option of an 'int'")
        if option.low is not None:
            self.fail("'range' is given twice")
        option.low, option.high = self.number(low), self.number(high)
        if option.low > option.high:
            self.fail("the range is empty")
        for other in trait.options[:-1]:
            if (other.low is not None and option.low <= other.high
                    and other.low <= option.high):
                self.fail("the range overlaps that of '%s'" % other.id)

    def line_usual(self, id_):
        trait = self.need_trait()
        self.name(id_, MAX_ID)
        if trait.usual_for(id_):
            self.fail("'usual' is given twice for '%s'" % id_)
        self.last = Usual(id_, self.where)
        trait.usual.append(self.last)

    def line_oddity(self, id_, option, weight):
        trait = self.need_trait()
        self.reason_name(id_)
        self.last = Oddity(id_, option, self.number(weight, 1), False,
                           self.where)
        trait.oddities.append(self.last)
        self.content.oddities[id_] = (trait, self.last)

    def reason_name(self, id_):
        """A reason in a history gives only the id, so no two may share it."""
        self.name(id_, MAX_ID)
        if id_ in self.content.clauses or id_ in self.content.oddities:
            self.fail("the clause '%s' is given twice" % id_)

    def line_clause(self, id_, option, weight):
        owner = self.need_owner()
        self.reason_name(id_)
        sure = weight == "sure"
        amount = SURE if sure else self.number(weight)
        if amount == 0:
            self.fail("a clause of weight 0 does nothing")
        clause = Clause(id_, option, amount, sure, self.where)
        owner.clauses.append(clause)
        self.content.clauses[id_] = (owner, clause)
        self.last = clause

    def line_if(self, *fields):
        owner = self.need_owner()
        if not isinstance(self.last, Clause):
            self.fail("'if' belongs under a clause")
        self.unresolved.append((owner, self.last, self.last.conditions,
                                fields, self.where))

    def line_text(self, text):
        if self.last is None:
            self.fail("'text' belongs under an option or a clause")
        if self.last.text:
            self.fail("'text' is given twice")
        if text in self.sentences:
            self.fail("the same text is used twice")
        self.sentences[text] = True
        if isinstance(self.last, Clause) and len(text.split()) < MIN_WORDS:
            self.fail("a reason needs at least %d words" % MIN_WORDS)
        self.last.text = text

    # Paths and conditions, once every name is known

    def resolve(self):
        self.content.words = self.words.end()
        for owner, clause, target, fields, where in self.unresolved:
            self.where = where
            target.append(self.condition(owner, clause, fields))
        for table in (self.content.clauses, self.content.oddities):
            for owner, clause in table.values():
                self.where = clause.where
                self.check_clause(owner, clause)
        for thing in self.content.things.values():
            self.check_thing(thing)
            for trait in thing.traits:
                self.check_trait(trait)
        self.check_loud()
        self.check_odd()
        self.check_heads()

    def condition(self, owner, clause, fields):
        path = self.path(owner, clause, fields[0])
        if fields[1] in EXISTS:
            if len(fields) != 2:
                self.fail("'%s' has no right side" % fields[1])
            if path.many or (path.trait is None and path.group >= 0):
                self.fail("'%s' cannot be asked of '*'" % fields[1])
            return Condition(path, fields[1], where=self.where)
        if fields[1] not in OPERATORS:
            self.fail("unknown operator '%s'" % fields[1])
        if len(fields) != 3:
            self.fail("the condition has no right side")
        op, right = fields[1], fields[2]
        if path.trait is None:
            self.fail("'%s' is a thing, not a fact" % path.text)
        if op == "!=" and path.many:
            self.fail("'!=' cannot be used with a repeated fact and '*'")
        ordered = op in ("<=", ">=")
        if ordered and path.trait.type != "int":
            self.fail("'%s' needs a number" % op)
        if right.startswith("@"):
            other = self.path(owner, clause, right[1:])
            if other.trait is None:
                self.fail("'%s' is a thing, not a fact" % other.text)
            if op == "!=" and other.many:
                self.fail("'!=' cannot be used with a repeated fact and '*'")
            if (other.trait.type, other.trait.ref) != (path.trait.type,
                                                       path.trait.ref):
                self.fail("the two facts are of different types")
            return Condition(path, op, other=other, where=self.where)
        if path.trait.type == "ref":
            self.fail("a 'ref' can only be compared with another fact")
        if path.trait.type == "int" and is_number(right):
            self.number(right)
        elif ordered:
            self.fail("'%s' needs a number" % op)
        elif all(o.id != right for o in path.trait.options):
            self.fail("'%s' has no option '%s'" % (path.trait.name, right))
        return Condition(path, op, literal=right, where=self.where)

    def path(self, owner, clause, text):
        """Work out what a path means from the declarations alone."""
        content = self.content
        kind = owner.kind if isinstance(owner, Trait) else owner.name
        names = self.outside.names.get(kind, {})
        steps = text.split(">")
        first = steps[0]
        if first in STARTS or first in names:
            steps.pop(0)
            start = first
        else:
            name = first.split("/")[0]
            if self.has(kind, name):
                start = "own"
            else:
                start = "city"
        # near: the path is still in the city being decided, and was not
        # reached through a reference or a bound name, so its order is known.
        near = start in ("own", "city") or (start == "world"
                                            and not content.in_city(kind))
        if start == "own":
            at = kind
        elif start in ("city", "prev"):
            if not content.in_city(kind):
                self.fail("'%s' is not in a city" % kind)
            at = "city"
        elif start == "world":
            at = "world"
        elif start == "it":
            if clause is None or clause.option != "*":
                self.fail("'it' needs a clause for '*'")
            if not isinstance(owner, Trait) or owner.type != "ref":
                self.fail("'it' needs candidates that are things")
            at = owner.ref
        else:
            at = names[first]
            if at not in content.things:
                self.fail("unknown thing '%s'" % at)
        path = Path(text, start, [], at)
        for step in steps:
            if path.trait is not None:
                if path.trait.type != "ref":
                    self.fail("'%s' is not a reference" % path.trait.name)
                if path.many:
                    self.fail("a path cannot go on from a repeated '*'")
                path.kind, path.trait, near = path.trait.ref, None, False
            if step == "city":
                if not content.in_city(path.kind):
                    self.fail("'%s' is not in a city" % path.kind)
                path.steps.append(Step("city"))
                path.kind = "city"
                continue
            self.step(owner, kind, path, step, near)
        if not path.steps and start in ("own", "city", "world", "it"):
            self.fail("'%s' alone says nothing" % start)
        return path

    def own_city(self, kind, path):
        """Whether a path has gone only to the city that a kind belongs to."""
        return (self.content.things[kind].parent == "city"
                and path.start in ("own", "city")
                and all(step.move == "city" for step in path.steps))

    def has(self, kind, name):
        """Whether a kind of thing has such a trait or child.

        To an open file, what a sealed file declares does not exist.
        """
        found = self.content.trait(kind, name)
        if (found is None and name != "city"
                and name in self.content.things[kind].children):
            found = self.content.things[name]
        return found is not None and (self.where[2] or not found.sealed)

    def step(self, owner, kind, path, step, near):
        parts = step.split("/")
        at = 0
        while at < len(parts):
            if path.trait is not None:
                self.fail("'%s' goes on after a fact" % step)
            name = parts[at]
            number = parts[at + 1] if at + 1 < len(parts) else ""
            if not name or not self.has(path.kind, name):
                self.fail("'%s' has no '%s'" % (path.kind, name))
            trait = self.content.trait(path.kind, name)
            if trait is None:
                thing = self.content.things[name]
                if thing.single:
                    at += 1
                    number = ""
                elif number == "*":
                    if path.group >= 0:
                        self.fail("a path can use '*' for one kind of thing")
                    path.group = len(path.steps)
                    at += 2
                else:
                    self.fail("'%s' must be followed by '/*'" % name)
                # Things of the owner's own kind with lower numbers are done.
                others = (name == kind and number == "*"
                          and self.own_city(kind, path))
                path.others = others
                if near and (thing.position > owner.position
                             or (thing is owner and not others)):
                    self.fail("'%s' is decided later" % name)
                path.steps.append(Step("thing", name, number))
                path.kind = name
                continue
            if trait.repeats:
                if number not in ("*", "#") and not is_count(number):
                    self.fail("'%s' needs a number" % name)
                if is_count(number) and not (len(number) < 6 and
                                             int(number) <= trait.high):
                    self.fail("there is no '%s/%s'" % (name, number))
                if number == "#" and not (isinstance(owner, Trait)
                                          and owner.repeats):
                    self.fail("'#' needs a repeated trait")
                path.many = number == "*"
                at += 2
            else:
                number = ""
                at += 1
            if near:
                self.check_order(owner, trait, number, path.others)
            path.steps.append(Step("fact", name, number))
            path.trait = trait

    def check_order(self, owner, trait, number, others):
        """Refuse a fact of this city that is declared later than its reader.

        others: the fact is of another thing of the owner's own kind, with a
        lower number. Those are finished as far as the owner's own block.
        """
        if trait.position < owner.position:
            return
        if others:
            if trait is owner:
                return
            for item in self.content.order:
                if item[0] == "block" and item[1].name == trait.kind:
                    inside = item[2]
                    if (any(t is trait for t in inside)
                            and (item[1] is owner
                                 or any(t is owner for t in inside))):
                        return
        elif trait is owner and trait.repeats and number != "#":
            return
        self.fail("'%s' is decided later" % trait.name)

    # Whole declarations

    def check_clause(self, owner, clause):
        if not clause.text:
            self.fail("the clause '%s' has no text" % clause.id)
        if not clause.conditions and (isinstance(clause, Oddity) or
                                      not clause.option.startswith("@")):
            self.fail("the clause '%s' has no condition" % clause.id)
        if isinstance(owner, Thing):
            if clause.option != "yes":
                self.fail("the option of a thing's clause is 'yes'")
        elif isinstance(clause, Oddity):
            if all(o.id != clause.option for o in owner.options):
                self.fail("'%s' has no option '%s'"
                          % (owner.name, clause.option))
        elif clause.option.startswith("@"):
            clause.path = self.path(owner, clause, clause.option[1:])
            clause.option = ""
            found = clause.path
            if found.trait is None:
                self.fail("'%s' is a thing, not a fact" % found.text)
            if found.many or found.group >= 0:
                self.fail("the option of a clause cannot use '*'")
            if (found.trait.type, found.trait.ref) != (owner.type, owner.ref):
                self.fail("'%s' is of another type" % found.text)
        elif clause.option == "*":
            if not any(c.path.start == "it" for c in clause.conditions):
                self.fail("a clause for '*' must ask something of 'it'")
        elif all(o.id != clause.option for o in owner.options):
            self.fail("'%s' has no option '%s'" % (owner.name, clause.option))
        paths = [clause.path] if clause.path else []
        for condition in clause.conditions:
            paths.append(condition.path)
            if condition.other:
                paths.append(condition.other)
        self.check_group(paths)
        keys = []
        for path in paths:
            if path.many or path.text not in keys:
                keys.append(path.text)
        if len(keys) > MAX_REASON_KEYS:
            self.fail("the clause could need more than %d keys"
                      % MAX_REASON_KEYS)

    def check_group(self, paths):
        """'*' for a thing means one and the same thing throughout."""
        group = None
        for path in paths:
            if path.group >= 0:
                steps = (path.start, path.steps[:path.group + 1])
                if group is not None and group != steps:
                    self.fail("'*' means two different kinds of thing")
                group = steps

    def check_thing(self, thing):
        self.where = thing.where
        if thing.fixed == (thing.no is not None):
            self.fail("'%s' needs either 'fixed' or 'no'" % thing.name)
        if thing.name in ("world", "city") and not thing.fixed:
            self.fail("'%s' must be fixed" % thing.name)
        if thing.fixed and thing.clauses:
            self.fail("'%s' is fixed, so it has no clauses" % thing.name)
        self.check_weights(thing)

    def check_trait(self, trait):
        self.where = trait.where
        if trait.root + trait.fixed + trait.chance + trait.coined > 1:
            self.fail("only one of 'root', 'fixed', 'chance' and 'coined' is "
                      "allowed")
        self.check_seen(trait)
        ranked = [o for o in trait.options if o.rank is not None]
        if ranked and len(ranked) < len(trait.options):
            self.fail("some options of '%s' have a 'rank', and others don't"
                      % trait.name)
        for clause in trait.clauses:
            if clause.lost and not ranked:
                self.fail("'%s' has a 'lost' line, and no option a 'rank'"
                          % clause.id, clause.where)
        if trait.fixed and trait.clauses:
            self.fail("'%s' is fixed, so it has no clauses" % trait.name)
        listed = (trait.kind, trait.name) in self.outside.listed
        if trait.coined:
            self.check_coined(trait, listed)
        if not trait.fixed:
            if trait.low != trait.high:
                self.fail("only a fixed trait may vary in number")
            if not trait.options and not listed:
                self.fail("the trait '%s' has no options" % trait.name)
            if not listed and trait.high > len(trait.options):
                self.fail("'%s' repeats more often than it has options"
                          % trait.name)
        for option in trait.options:
            self.where = option.where
            option.free = trait.free
            if option.free and option.weight < 1:
                self.fail("this option needs a weight of at least 1")
            if trait.type == "int" and option.low is None:
                self.fail("the option '%s' has no range" % option.id)
        paths = []
        for condition in trait.when:
            self.where = condition.where
            paths.append(condition.path)
            if condition.other:
                paths.append(condition.other)
            self.check_group(paths)
        self.check_weights(trait)

    def check_coined(self, trait, listed):
        if not listed or trait.type not in ("sym", "text") or trait.repeats:
            self.fail("no code makes up '%s'" % trait.name)
        if self.content.words is None:
            self.fail("'%s' is coined, and there is no words.txt" % trait.name)
        given = [option.id for option in trait.options]
        shifts = list(self.content.words.shifts)
        if trait.type == "text" and given:
            self.fail("'%s' is made from words, so it has no options"
                      % trait.name)
        for option in trait.options:
            if option.id not in shifts:
                self.fail("words.txt has no shift '%s'" % option.id,
                          option.where)
            if not option.text:
                self.fail("the option '%s' has no text" % option.id,
                          option.where)
        for id_ in shifts:
            if given and id_ not in given:
                self.fail("'%s' lacks the shift '%s' of words.txt"
                          % (trait.name, id_))

    def check_heads(self):
        """Whatever a city is named for, there is a word for it."""
        content = self.content
        named_for = content.trait("city", "named-for")
        if named_for is None or content.words is None:
            return
        for option in named_for.options:
            fact = content.trait("city", option.id)
            for value in fact.options if fact else ():
                if (option.id, value.id) not in content.words.heads:
                    self.fail("words.txt has no 'head' for %s = %s"
                              % (option.id, value.id), value.where)

    def check_seen(self, trait):
        """Nothing is made that a player could not notice.

        Each line of the trait is one way, and a line under every option is
        one more, since together they tell the options apart.
        """
        where = trait.where
        for what in ("seen", "ruin", "inside"):
            missing = [o for o in trait.options if not getattr(o, what)]
            if missing and len(missing) < len(trait.options):
                self.fail("the option '%s' has no '%s', and others have"
                          % (missing[0].id, what), missing[0].where)
        full = bool(trait.options) and bool(trait.options[0].seen)
        hows = [how for how, _ in trait.seen] + ["look"] * full
        if trait.fixed:
            return
        if not hows:
            self.fail("the trait '%s' has no 'seen'" % trait.name, where)
        if trait.stub:
            return
        if "play" not in hows:
            self.fail("the trait '%s' has no 'seen:play'" % trait.name, where)
        if trait.minor:
            if "look" not in hows:
                self.fail("the trait '%s' has no 'seen:look'" % trait.name,
                          where)
        elif len(hows) < WAYS:
            self.fail("the trait '%s' needs %d ways to notice it, or "
                      "'minor'" % (trait.name, WAYS), where)

    def check_loud(self):
        """The trait that names loud roots, if there is one."""
        content = self.content
        loud = content.trait("city", LOUD)
        if loud is None or loud.sealed:
            return
        self.where = loud.where
        roots = [t for t in content.things["city"].traits
                 if t.root and not t.sealed]
        if (loud.type != "sym" or not loud.repeats or loud.free or loud.fixed
                or loud.when):
            self.fail("'%s' must be a repeated 'sym', there in every city and "
                      "decided by its clauses" % LOUD)
        if not roots or loud.position != roots[-1].position + 1:
            self.fail("'%s' must come right after the last root" % LOUD)
        for option in loud.options:
            self.where = option.where
            if option.id != QUIET and all(t.name != option.id for t in roots):
                self.fail("'%s' is not a root" % option.id)
        content.loud = loud

    def check_odd(self):
        """The traits that may be odd, the last of which is the anchor."""
        content = self.content
        last = content.loud
        for trait in content.things["city"].traits:
            if trait.root and not trait.sealed and content.loud is None:
                last = trait
        for thing in content.things.values():
            for trait in thing.traits:
                if trait.may_be_odd:
                    self.check_odd_trait(trait, last)
                    content.odd.append(trait)
                elif trait.usual or trait.oddities:
                    self.where = (trait.usual + trait.oddities)[0].where
                    self.fail("'%s' is not marked 'may-be-odd'" % trait.name)
        if content.odd and content.odd[-1].when:
            self.where = content.odd[-1].where
            self.fail("'%s' is the last that may be odd, so it cannot have a "
                      "'when'" % content.odd[-1].name)

    def check_odd_trait(self, trait, last):
        self.where = trait.where
        listed = (trait.kind, trait.name) in self.outside.listed
        if (trait.kind != "city" or trait.type != "sym" or trait.root
                or trait.fixed or trait.chance or trait.coined
                or trait.repeats or listed
                or trait.sealed or trait is self.content.loud):
            self.fail("'%s' cannot be odd: that is for single 'sym' facts of "
                      "a city that follow from its roots" % trait.name)
        if last is None or trait.position < last.position:
            self.fail("'%s' may be odd, so it must come after the roots"
                      % trait.name)
        if not trait.oddities:
            self.fail("'%s' may be odd, but has no oddity" % trait.name)
        for usual in trait.usual:
            self.where = usual.where
            if all(o.id != usual.id for o in trait.options):
                self.fail("'%s' has no option '%s'" % (trait.name, usual.id))
            if not usual.text:
                self.fail("'usual' for '%s' has no text" % usual.id)

    def check_weights(self, owner):
        """A reason must matter. The limits are starting values.

        Where chance could have decided alone, a clause must raise the share
        of its option to at least 1.5 times what it was. Elsewhere it must
        weigh at least a quarter of the heaviest clause beside it.
        """
        positive = [c for c in owner.clauses if c.weight > 0 and not c.sure]
        if isinstance(owner, Trait) and owner.free:
            total = sum(o.weight for o in owner.options)
            for clause in positive:
                self.where = clause.where
                for option in owner.options:
                    if clause.option not in ("", "*", option.id):
                        continue
                    base, more = option.weight, clause.weight
                    if (2 * (base + more) * total
                            < 3 * base * (total + more)):
                        self.fail("the clause '%s' hardly matters" % clause.id)
            return
        heaviest = max([c.weight for c in positive], default=0)
        for clause in positive:
            self.where = clause.where
            if 4 * clause.weight < heaviest:
                self.fail("the clause '%s' hardly matters" % clause.id)


def _split_lines(text):
    """The lines that each of the two hashes covers.

    A sentence is hashed with the id it belongs to, as "id:line", so that it
    cannot move to another option unnoticed.
    """
    rules, texts = [], []
    trait = last = option = ""
    for line in text.split("\n"):
        if line == "" or line.startswith("#"):
            continue
        name, _, rest = line.partition(":")
        if name == "text":
            texts.append("%s:%s\n" % (last, line))
        elif name in TEXT_LINES[1:]:
            texts.append("%s%s:%s\n" % (trait, option, line))
        else:
            rules.append(line + "\n")
            if name == "trait":
                trait, option = rest.split(":")[0], ""
            elif name in ("option", "clause", "oddity"):
                last = rest.split(":")[0]
                option = "/" + last
            elif name == "usual":
                last = "usual/" + rest
    return rules, texts


def _hash(lines):
    return "%016x" % (_fnv1a("".join(lines).encode("utf-8")))


def _read(loader, directory, name):
    """The text of one file."""
    sealed = name.endswith(".b64")
    with open(os.path.join(directory, name), "rb") as f:
        data = f.read()
    try:
        if sealed:
            data = base64.b64decode(b"".join(data.split()), validate=True)
        return data.decode("utf-8")
    except (binascii.Error, UnicodeDecodeError):
        loader.fail("the file is not UTF-8 text", (name, 1, sealed))


def load(directory, outside=None):
    """Read every content file in a directory. Raises ContentError."""
    loader = _Loader(outside or Outside())
    try:
        names = sorted(os.listdir(directory), key=lambda n: n.encode("utf-8"))
    except OSError as error:
        raise ContentError("cannot read %s: %s"
                           % (directory, error.strerror)) from None
    names = [n for n in names if n.endswith(".txt")
             or (n.startswith("sealed") and n.endswith(".b64"))]
    files = []
    for name in names:
        try:
            files.append((name, _read(loader, directory, name)))
        except OSError as error:
            raise ContentError("cannot read %s: %s"
                               % (name, error.strerror)) from None
    if not files:
        raise ContentError("there are no content files in %s" % directory)
    # Open files first, so that a clash is always the sealed file's error.
    for sealed in (False, True):
        for name, text in files:
            if name.endswith(".b64") == sealed:
                loader.read_file(name, text, sealed)
    content = loader.content
    for name in ("world", "city"):
        if name not in content.things or content.things[name].sealed:
            raise ContentError("no content file declares '%s'" % name)
    loader.resolve()
    rules, texts = [], []
    for name, text in files:
        of_file = _split_lines(text)
        rules += of_file[0]
        texts += of_file[1]
    content.rules, content.texts = _hash(rules), _hash(texts)
    return content
