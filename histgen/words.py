"""Letters and words, and the two files that words are made from.

A word is a tuple of letters; sh, kh and th are one letter each. words.txt has
the sounds of each stock of tongues, what there are words for, and how sounds
change; blocked.txt has what may never be a name. Both are name:value lines in
the format src/parser.c reads, and content.load() reads them with the rest.

Every loop here runs in file order. Sets and patterns are only asked whether
they hold something, and going through the lists would give the same answer.
"""
import re

FILES = ("words.txt", "blocked.txt")
VOWELS = "aeiou"
SMOOTH = "lmnrwy"
PAIRS = ("sh", "kh", "th")
# By class, as the 'letters' lines of words.txt must have them.
LETTERS = {"v": tuple(VOWELS), "s": tuple(SMOOTH),
           "c": tuple("bdfghkpstvz") + PAIRS}
EVERY = LETTERS["v"] + LETTERS["s"] + LETTERS["c"]
# Two vowels that may stand together. Any others are made into one.
GLIDES = ("ai", "ei", "eo", "ia", "oi", "ie", "io", "ea", "ua", "au")
# The kinds of name that a stock has endings for.
ENDINGS = ("place", "man", "woman", "god")
SOUNDS = ("start", "vowel", "end", "shape")     # lists with weights
ORDERS = ("head-first", "head-last")
BLOCKED = ("near", "part", "start", "whole", "end")
NEAR = 5                # from this many letters, a likeness is too near

_CHANGE = re.compile(r"([a-z]+|V)>([a-z]+|-)\Z")
_PLACE = re.compile(r"([VC#]*)_([VC#]*)\Z")
_WEIGHTED = re.compile(r"([A-Za-z]+)([1-9][0-9]{0,3})\Z")
_ID = re.compile(r"[a-z0-9-]+\Z")
_PLAIN = re.compile(r"[a-z]+\Z")
_NAME = re.compile(r"[A-Z][a-z]{2,22}\Z")


def split(text):
    """The letters of a name or a word as written."""
    out, i, text = [], 0, text.lower()
    while i < len(text):
        n = 2 if text[i:i + 2] in PAIRS else 1
        out.append(text[i:i + n])
        i += n
    return tuple(out)


def spell(word):
    """A word as a name is written."""
    return "".join(word).capitalize()


def vowel(x):
    return x in VOWELS


def well_formed(text):
    """Whether text can be a name at all: a capital and 2 to 22 small letters,
    with a vowel among them."""
    return _NAME.match(text) is not None and any(map(vowel, text.lower()))


def close(a, b):
    """Whether one letter changed, added or dropped is all that differs."""
    if abs(len(a) - len(b)) > 1:
        return False
    short = min(len(a), len(b))
    i = j = 0
    while i < short and a[i] == b[i]:
        i += 1
    while j < short - i and a[-1 - j] == b[-1 - j]:
        j += 1
    return max(len(a), len(b)) - i - j <= 1


def _may_meet(a, b, joins):
    """Whether two consonants can stand side by side."""
    if a == b:
        return "double" in joins and len(a) == 1
    return b != "h" and (a + b in joins or a in "lr" and b not in SMOOTH)


def mend(letters, stock):
    """Make a string of letters sayable.

    The later of two vowels wins, unless they may stand together. Consonants
    that can't be said together are parted by the stock's 'link' vowel.
    """
    out = []
    for x in letters:
        if out and vowel(x) and vowel(out[-1]):
            if x == out[-1]:
                continue
            if (len(out) > 1 and vowel(out[-2])
                    or out[-1] + x not in GLIDES):
                out[-1] = x
                if len(out) > 1 and out[-2] == x:
                    out.pop()
                continue
        elif out and not vowel(x) and not vowel(out[-1]):
            if (len(out) == 1 or not vowel(out[-2])
                    or not _may_meet(out[-1], x, stock["join"])):
                if x == out[-1]:
                    continue
                out.append(stock["link"])
        out.append(x)
    while len(out) > 1 and out[-1] == out[-2]:
        out.pop()
    if len(out) > 1 and not vowel(out[-1]) and not vowel(out[-2]) and (
            out[-1] in SMOOTH or out[-2] in "wy"):
        out.insert(len(out) - 1, stock["link"])
    return tuple(out)


def sayable(word):
    """No two consonants at the start, never three, and a vowel somewhere."""
    run = 0
    for x in word:
        run = 0 if vowel(x) else run + 1
        if run > 2:
            return False
    return (len(word) > 1 and any(vowel(x) for x in word)
            and (vowel(word[0]) or vowel(word[1])))


def echoes(word):
    """One consonant twice running with a vowel between, or three times."""
    c = [x for x in word if not vowel(x)]
    doubled = [a for a, b in zip(word, word[1:]) if a == b]
    return (any(a == b and a not in doubled for a, b in zip(c, c[1:]))
            or any(c.count(x) > 2 for x in c))


def heavy(name):
    """Hard to say: more than two of sh, kh and th, or more than one kh."""
    return len([x for x in name if x in PAIRS]) > 2 or name.count("kh") > 1


def change(word, shift):
    """Put a word through a change of sound, all its letters at once.

    shift is (from, to, before, after). Each letter is tested against the word
    as it was. A vowel between b and l at the end of a word never changes, so
    that -bal does not become -bol. The result may need mend().
    """
    a, b, before, after = shift
    if a != "V" and a not in word:
        return word
    stays = (len(word) - 2 if len(word) > 2 and word[-3] == "b"
             and word[-1] == "l" else -1)
    if not before and not after and (stays < 0 or word[stays] != a):
        return tuple(y for y in (b if x == a else x for x in word) if y)

    def fits(pattern, k):
        for p in pattern:
            inside = 0 <= k < len(word)
            if p == "#" and inside or p != "#" and not (
                    inside and vowel(word[k]) == (p == "V")):
                return False
            k += 1
        return True

    out = []
    for i, x in enumerate(word):
        if (i != stays and (vowel(x) if a == "V" else x == a)
                and fits(before, i - len(before)) and fits(after, i + 1)):
            x = b
        if x:
            out.append(x)
    return tuple(out)


class Words:
    """What words.txt and blocked.txt say.

    stocks  id -> {what: a list, or (letter, weight) pairs, or a word}
    core    what a city can be named for; more: all else there are words for
    heads   (fact, value) -> the senses a city can be named for because of it
    shifts  id -> (from, to, before, after)
    near    letter -> what stands in for it where it is lacking
    person, person2, epithet    senses that names of people and gods may have
    sample  what the gods are gods of whose names are only shown as samples
    blocked what may not be a name, in five lists; see blocked.txt
    """

    def __init__(self):
        self.stocks, self.shifts, self.near, self.heads = {}, {}, {}, {}
        self.core, self.more = [], []
        self.person, self.person2, self.epithet = [], [], []
        self.sample = []
        self.blocked = {name: [] for name in BLOCKED}
        self.last = None        # the World made last; names.world_of() asks

    def finish(self):
        """For speed only: what unfit() and real() look things up in."""
        near = self.blocked["near"]
        self._whole = frozenset(self.blocked["whole"])
        self._names = frozenset(near)
        self._starts = tuple(self.blocked["start"])
        self._tails = tuple(self.blocked["end"])
        self._parts = re.compile("|".join(self.blocked["part"]) or r"(?!)")
        long = [word for word in map(split, near) if len(word) >= NEAR]
        self._inside = re.compile("|".join(map("".join, long)) or r"(?!)")
        # Two names can be close only if they begin or end alike, and if their
        # lengths are at most one apart.
        self._ends = {}
        for word in long:
            for size in (len(word) - 1, len(word), len(word) + 1):
                for end in ((0, word[0], size), (1, word[-1], size)):
                    self._ends.setdefault(end, []).append(word)

    def unfit(self, word):
        """Unfortunate in English, whatever it is the name of."""
        text = "".join(word)
        return (text.endswith(self._tails) or text in self._whole
                or self._parts.search(text) is not None)

    def ends_badly(self, word):
        """Whether it ends as no name may."""
        return "".join(word).endswith(self._tails)

    def real(self, word):
        """A real name; or one letter from a real name of five letters or more,
        or with one inside it; or one that starts like a famous short one."""
        text = "".join(word)
        return (text in self._names or text.startswith(self._starts)
                or self._inside.search(text) is not None
                or any(close(word, name)
                       for end in ((0, word[0], len(word)),
                                   (1, word[-1], len(word)))
                       for name in self._ends.get(end, ())))


class Reader:
    """Fills a Words from the lines of the two files.

    fail(message, where=None) must raise. where() gives the file and line now
    being read, to blame later for what only the end can show.
    """

    def __init__(self, fail, where):
        self.words, self.fail, self.where = Words(), fail, where
        self.stock = None           # the one that lines now add to
        self.at = {}                # what was given -> where
        self.first = {}             # file -> its first line

    def line(self, file, line):
        self.first.setdefault(file, self.where())
        name, colon, rest = line.partition(":")
        if not colon or not rest.strip():
            self.fail("empty field")
        if file == "blocked.txt":
            if name not in BLOCKED:
                self.fail("unknown line '%s'" % name)
            for word in rest.split():
                if not _PLAIN.match(word):
                    self.fail("'%s' is not in small letters a to z" % word)
            self.words.blocked[name] += rest.split()
            return
        if name in SOUNDS + ENDINGS + ("join", "link", "order"):
            self.of_stock(name, rest)
        elif name in ("stock", "sense", "more", "head", "shift", "near",
                      "letters", "person", "person2", "epithet", "sample"):
            self.stock = None
            getattr(self, "line_" + name)(rest)
        else:
            self.fail("unknown line '%s'" % name)

    def once(self, what, id_):
        if (what, id_) in self.at:
            self.fail("%s '%s' is given twice" % (what, id_))
        self.at[what, id_] = self.where()

    def fields(self, rest, number):
        fields = rest.split(":")
        if len(fields) != number or any(f.strip() == "" for f in fields):
            self.fail("the line has the wrong number of fields")
        return fields

    def id(self, what, text):
        if not _ID.match(text):
            self.fail("'%s' is not a name" % text)
        self.once(what, text)

    def known(self, letters, allowed=EVERY):
        for x in letters:
            if x not in allowed:
                self.fail("unknown letter '%s'" % x if x not in EVERY
                          else "'%s' cannot stand here" % x)

    def line_letters(self, rest):
        class_, letters = self.fields(rest, 2)
        self.once("letters", class_)
        self.known(letters.split(), LETTERS.get(class_, ()))
        if len(letters.split()) != len(LETTERS.get(class_, ())):
            self.fail("some of the letters '%s' are missing" % class_)

    def line_stock(self, id_):
        self.id("stock", id_)
        self.stock = self.words.stocks[id_] = {}

    def of_stock(self, name, rest):
        if self.stock is None:
            self.fail("'%s' belongs under a stock" % name)
        if name in self.stock:
            self.fail("'%s' is given twice" % name)
        parts = rest.split()
        if name in SOUNDS:
            self.stock[name] = [self.weighted(name, part) for part in parts]
            parts = [x for x, _ in self.stock[name]]
        elif name in ("link", "order"):
            self.stock[name] = rest
        else:
            self.stock[name] = parts
        if len(set(parts)) != len(parts):
            self.fail("'%s' names something twice" % name)
        if name == "link":
            self.known([rest], LETTERS["v"])
        elif name == "order" and rest not in ORDERS:
            self.fail("the order is '%s' or '%s'" % ORDERS)
        elif name in ENDINGS:
            if len(parts) < 2:
                self.fail("a history does without one ending of each kind, "
                          "so there must be two")
            for ending in parts:
                self.known(split(ending))
                if not any(vowel(x) for x in ending):
                    self.fail("the ending '%s' has no vowel" % ending)
        elif name == "join":
            for pair in parts:
                if pair != "double":
                    self.known(split(pair), LETTERS["s"] + LETTERS["c"])
                    if len(split(pair)) != 2:
                        self.fail("'%s' is not two letters" % pair)
            if all(pair == "double" for pair in parts):
                self.fail("'join' needs two letters that may meet")

    def weighted(self, name, part):
        match = _WEIGHTED.match(part)
        if match is None:
            self.fail("'%s' is not something and its weight" % part)
        what = match.group(1)
        if name == "shape":
            if any(x not in "VC" for x in what) or "V" not in what:
                self.fail("'%s' is not a shape" % what)
        else:
            self.known([what], LETTERS["v"] if name == "vowel"
                       else LETTERS["s"] + LETTERS["c"])
        return what, int(match.group(2))

    def line_sense(self, rest, to="core"):
        for sense in rest.split():
            self.id("sense", sense)
            getattr(self.words, to).append(sense)

    def line_more(self, rest):
        self.line_sense(rest, "more")

    def senses(self, rest, core=False):
        for sense in rest.split():
            if sense not in self.words.core and (
                    core or sense not in self.words.more):
                self.fail("there is no %ssense '%s' above"
                          % ("core " if core else "", sense))
        return rest.split()

    def line_head(self, rest):
        fact, value, senses = self.fields(rest, 3)
        self.once("head", fact + ":" + value)
        self.words.heads[fact, value] = self.senses(senses, core=True)

    def line_person(self, rest):
        self.words.person += self.senses(rest)

    def line_person2(self, rest):
        self.words.person2 += self.senses(rest)

    def line_epithet(self, rest):
        self.words.epithet += self.senses(rest)

    def line_sample(self, rest):
        self.words.sample += self.senses(rest)

    def line_near(self, rest):
        letter, others = self.fields(rest, 2)
        self.known([letter] + others.split())
        self.once("near", letter)
        self.words.near[letter] = others.split()

    def line_shift(self, rest):
        fields = rest.split(":")
        what = _CHANGE.match(fields[1]) if len(fields) == 3 else None
        place = _PLACE.match(fields[2]) if len(fields) == 3 else None
        if what is None or place is None:
            self.fail("a change is written id:from>to:before_after")
        self.id("shift", fields[0])
        a, b = what.groups()
        if a != "V":
            self.known([a])
        if b != "-":
            self.known([b])
        if a == "V" and place.group(1) + place.group(2) == "":
            self.fail("a change of every vowel needs a place")
        self.words.shifts[fields[0]] = (a, "" if b == "-" else b,
                                        place.group(1), place.group(2))

    def end(self):
        """The Words, or None if there was no words.txt."""
        words = self.words
        if not self.first:
            return None
        for file, other in (FILES, FILES[::-1]):
            if file not in self.first:
                self.fail("there is no %s beside it" % file,
                          self.first[other])
        first = self.first["words.txt"]
        for class_ in LETTERS:
            if ("letters", class_) not in self.at:
                self.fail("there are no letters '%s'" % class_, first)
        for id_, stock in words.stocks.items():
            for name in SOUNDS + ("join", "link", "order") + ENDINGS:
                if name not in stock:
                    self.fail("the stock '%s' has no '%s'" % (id_, name),
                              self.at["stock", id_])
        if not words.stocks or not words.core or not words.shifts:
            self.fail("there must be stocks, senses and shifts", first)
        if not words.sample:
            self.fail("there is no 'sample'", first)
        words.finish()
        return words
