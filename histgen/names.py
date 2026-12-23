"""Tongues, and the names that are made in them.

A history makes up its own words for each stock of tongues. A city speaks a
stock's tongue with a list of changes of sound since. Every word goes through
the same changes, so kin sound alike without being the same.

The words are not in the history: World works them out from the seed and
words.txt, and the facts of a city's tongue say which changes to put them
through. So whoever has the seed, the content files and the records has the
words. No stream used here is the key of a record.

For other parts of the generator: tongue_of(), coin_name(), names_so_far(),
carry_name() and unlike(). A name is a tuple of letters there; words.spell()
writes it.
"""
from dataclasses import dataclass
from functools import cached_property

from histgen.choose import State
from histgen.model import HistoryError
from histgen.rng import stream
from histgen.words import (ENDINGS, change, close, echoes, heavy, mend,
                           sayable, spell, split, vowel, well_formed)

LONGEST = 14            # letters of a name as written
LONGEST_SET = 23        # the same, if it comes from a name set by hand
ALIKE = 40              # a name this unlike another, or less, sounds like kin
TRIES = 200             # to find a root that is fit
TONGUE = "tongue"       # the kind of thing that a city's tongue is
KEPT = "kept"           # what 'named-for' is if the old city's name was kept
RULER = "king/name"     # the fact of a city that names the ruler it quotes
PLAIN = "none"          # what 'epithet' is if there is none
# The facts of a city that are about its name.
OF_THE_NAME = ("old-name", "named-for", "epithet", "name")


class World:
    """The words of one history. Nothing here depends on its facts."""

    def __init__(self, words, seed):
        self.words, self.seed = words, seed
        self.palettes, self.known, self.tongues = {}, {}, {}
        self.found = {}

    def once(self, work, *given):
        """What a function gives, worked out only the first time. For speed
        only: whoever checks or tells a history asks again what its maker
        asked. What is given must be all that the answer rests on."""
        key = (work.__name__,) + given
        if key not in self.found:
            self.found[key] = work(*given)
        return self.found[key]

    def tongue(self, name, laws=()):
        """The Tongue of a stock after these changes, made only once."""
        key = (name, tuple(laws))
        if key not in self.tongues:
            self.tongues[key] = Tongue(self, name, laws)
        return self.tongues[key]

    def palette(self, name):
        """The stock as this history has it: some of its sounds and endings,
        with one sound that words like to begin with and one to end with."""
        if name not in self.palettes:
            stock = dict(self.words.stocks[name])
            r = stream(self.seed, "tongue/" + name)
            for part, drop in (("start", 2), ("end", 1)):
                old = stock[part]
                loved = old[r.below(len(old))][0]
                new = [(x, n * 3 if x == loved else n) for x, n in old]
                for _ in range(drop):
                    i = r.below(len(new))
                    if new[i][0] != loved:
                        new.pop(i)
                stock[part] = new
            for part in ENDINGS:
                gone = r.below(len(stock[part]))
                stock[part] = [e for i, e in enumerate(stock[part])
                               if i != gone]
            self.palettes[name] = stock
        return self.palettes[name]

    def coin(self, name, sense, seen):
        """A new root. seen has the roots of the tongue so far. Two words can
        only be close if they begin or end alike: looking at those is quicker.
        """
        stock = self.palette(name)
        r = stream(self.seed, "tongue/%s/%s" % (name, sense))
        joins = [j for j in stock["join"] if j != "double"]
        for _ in range(TRIES):
            word = self._root(stock, joins, r)
            alike = [s for s in seen
                     if s[0] == word[0] or s[-1] == word[-1]]
            if not (echoes(word) or any(close(word, s) for s in alike)
                    or self.words.unfit(word)):
                return word
        raise HistoryError("no word for %s can be made in the tongue of the %s"
                           % (sense, name))

    @staticmethod
    def _root(stock, joins, r):
        word, shape, i = [], r.weighted(stock["shape"]), 0
        while i < len(shape):
            if shape[i] == "V":
                word.append(r.weighted(stock["vowel"]))
            elif shape[i + 1:i + 2] == "C":
                if len(joins) < len(stock["join"]) and r.below(3) == 0:
                    x = r.weighted(stock["end"])
                    word += [x if len(x) == 1 else "n"] * 2
                else:
                    word += split(r.pick(joins))
                i += 1
            elif i + 1 < len(shape):
                word.append(r.weighted(stock["start"]))
            else:
                word.append(r.weighted(stock["end"]))
            i += 1
        return tuple(word)

    def lexicon(self, name, laws, more=False):
        """sense -> word, in the stock's tongue after these changes: of the
        core, or of the other senses. The others look at the core, and never
        the other way round, so they can wait until somebody asks."""
        key = (name, tuple(laws), more)
        if key not in self.known:
            core = list(self.lexicon(name, laws).values()) if more else []
            if laws:
                old = self.lexicon(name, laws[:-1], more)
                was = self.lexicon(name, laws[:-1])
                new = self.shifted(old, list(was.values()) + core, laws[-1],
                                   self.palette(name), more)
            else:
                new = {}
                for sense in self.words.more if more else self.words.core:
                    new[sense] = self.coin(name, sense,
                                           core + list(new.values()))
            self.known[key] = new
        return self.known[key]

    def shifted(self, old, others, law, stock, in_order=False):
        """The words of old after one more change. It passes by any word that
        it would spoil: that would be unsayable, unfit, too short, or the same
        as another. others holds more words that none may become. in_order: a
        word gives way only to those before it, so that senses may be added at
        the end and change no older word."""
        taken, new = set(others) | set(() if in_order else old.values()), {}
        for sense, word in old.items():
            taken.add(word)
            to = change(word, self.words.shifts[law])
            if to != word:
                to = mend(to, stock)
                if (not sayable(to) or len(to) < min(3, len(word))
                        or to in taken or self.words.unfit(to)):
                    to = word
            new[sense] = to
            taken.add(to)
        return new


class StandIn(str):
    """A letter put in the place of another, was."""

    def __new__(cls, letter, was):
        self = super().__new__(cls, letter)
        self.was = was
        return self


class Tongue:
    """A stock's tongue, with every change since the oldest one known."""

    def __init__(self, world, name, laws=()):
        self.world, self.name, self.laws = world, name, tuple(laws)
        self.table = world.words
        self.stock = world.palette(name)
        self.words = world.lexicon(name, self.laws)
        self.letters = []       # of the core words, in the order met
        for sense in self.table.core:
            for x in self.words[sense]:
                if x not in self.letters:
                    self.letters.append(x)
        self.tails = {}         # ending -> what tail() gave

    @cached_property
    def sounds(self):
        """The letters, and those of the endings."""
        sounds = self.letters[:]
        for kind in ENDINGS:
            for ending in self.stock[kind]:
                for x in self.tail(ending):
                    if x not in sounds:
                        sounds.append(x)
        return sounds

    def word(self, sense):
        if sense in self.words:
            return self.words[sense]
        return self.world.lexicon(self.name, self.laws, True)[sense]

    def possible(self, bar=()):
        """The changes that could come next, in file order: those that alter
        12 to 70% of the core words, are not in the line already, undo nothing
        in it and leave the tongue enough sounds. bar holds more that may not
        come. If there is none, any that is new; and if there is none, any."""
        shifts = self.table.shifts
        words = [self.words[sense] for sense in self.table.core]
        vowels = len([x for x in self.letters if vowel(x)])
        others = len(self.letters) - vowels
        good_, new, any_ = [], [], []
        for id_, shift in shifts.items():
            a, b = shift[:2]
            if a != "V" and a not in self.letters:
                continue
            hit = 100 * len([w for w in words if (a == "V" or a in w)
                             and change(w, shift) != w])
            if hit:
                any_.append(id_)
            if not hit or id_ in self.laws or id_ in bar:
                continue
            new.append(id_)
            if (12 * len(words) <= hit <= 70 * len(words)
                    and not (b in self.letters and (
                        vowels <= 3 if vowel(b) else others <= 8))
                    and not any(shifts[x][:2] == (b, a) for x in self.laws)):
                good_.append(id_)
        return good_ or new or any_

    def worn(self, name, laws):
        """A name after these changes. One that would spoil it passes by."""
        for law in laws:
            to = change(name, self.table.shifts[law])
            if to != name:
                to = mend(to, self.stock)
                if (sayable(to) and len(to) >= 3
                        and (not self.table.unfit(to)
                             or self.table.unfit(name))):
                    name = to
        return name

    def swapped(self, name):
        """A name from another stock, with this tongue's nearest letter for
        each that it lacks. Gives the name and the swaps, as (from, to); to
        is "" if mend() then left none of those letters in the name."""
        out, swaps = [], []
        for x in name:
            if x not in self.sounds:
                y = ([y for y in self.table.near.get(x, ())
                      if y in self.sounds] + [x])[0]
                if y != x:
                    if (x, y) not in swaps:
                        swaps.append((x, y))
                    x = StandIn(y, x)
            out.append(x)
        if not swaps:
            return name, []
        out = mend(out, self.stock)
        left = [x.was for x in out if isinstance(x, StandIn)]
        return (tuple(str(x) for x in out),
                [(x, y if x in left else "") for x, y in swaps])

    def join(self, senses, ending=""):
        """One name from the words for these senses, then an ending."""
        return self.end([x for sense in senses for x in self.word(sense)],
                        ending)

    def tail(self, ending):
        """An ending after this tongue's changes. One that would spoil it
        passes by."""
        if ending not in self.tails:
            tail = split(ending)
            for law in self.laws:
                to = change(tail, self.table.shifts[law])
                if (len(to) > 1 and any(vowel(x) for x in to)
                        and not self.table.ends_badly(to)):
                    tail = to
            self.tails[ending] = tail
        return self.tails[ending]

    def end(self, letters, ending=""):
        """The letters, and an ending that has been through the changes."""
        out, tail = list(letters), self.tail(ending)
        if tail and out and vowel(out[-1]) and vowel(tail[0]):
            out.pop()
        return mend(out + list(tail), self.stock)

    def both(self, head, other):
        """Two senses, or two words, in the order of this tongue."""
        return ([head, other] if self.stock["order"] == "head-first"
                else [other, head])


def fresh(table, name, used, low=5, high=9):
    """good(), but for whether it is a real name, which takes the longest."""
    return (low <= len(name) <= high and len("".join(name)) <= LONGEST
            and sayable(name) and name not in used and not echoes(name)
            and not heavy(name) and not table.unfit(name))


def good(table, name, used, low=5, high=9):
    """Whether a new name may be given. used has every name so far, and table
    is the Words that say what is blocked."""
    return (fresh(table, name, used, low, high) and not table.real(name))


def clear(name, others):
    """Whether it is more than one letter away from each of the others."""
    return not any(close(name, other) for other in others)


def distance(a, b):
    """The fewest letters to change, add or drop."""
    row = list(range(len(b) + 1))
    for i, x in enumerate(a, 1):
        new = [i]
        for j, y in enumerate(b, 1):
            new.append(min(row[j] + 1, new[-1] + 1, row[j - 1] + (x != y)))
        row = new
    return row[-1]


def unlike(a, b):
    """0 for the same name, 100 for nothing in common."""
    return distance(a, b) * 100 // max(len(a), len(b))


def alike(a, b):
    """Whether one sounds like kin of the other. Letters that a longer name
    has more than a shorter one all have to be added: often that says it."""
    long = max(len(a), len(b))
    return (abs(len(a) - len(b)) * 100 // long <= ALIKE
            and unlike(a, b) <= ALIKE)


def carry_name(name, old, new, laws):
    """A name of the tongue old as the tongue new says it, and the swaps.

    laws are the newest changes of new. Within a stock, the name goes through
    every change of new that is not in the part of its line shared with old.
    From another stock it goes through laws alone, and sounds are swapped.
    """
    if old.name == new.name:
        same = 0
        while (same < min(len(old.laws), len(new.laws))
               and old.laws[same] == new.laws[same]):
            same += 1
        return new.worn(name, new.laws[same:]), []
    return new.swapped(new.worn(name, laws))


def wearable(table, name, old, used):
    """Whether a worn form of the name old may be given. It may be longer than
    others, or blocked, if old was: that can only be a name set by hand."""
    def long(x):
        return len("".join(x)) > LONGEST

    return (len(name) >= 3 and len("".join(name)) <= LONGEST_SET
            and sayable(name) and name not in used
            and (not long(name) or long(old))
            and (not table.unfit(name) and not table.real(name)
                 or table.unfit(old) or table.real(old)))


def coin_name(tongue, senses, kind, used, apart_from=(), clear_of=()):
    """A new name for a 'place', 'man', 'woman' or 'god', or None.

    Each sense is tried in order: with every ending of the kind, then beside
    every epithet. Then every other core sense, with the endings. used has all
    names so far; the name will sound like none of apart_from (unlike() over
    ALIKE), and be more than one letter away from each of clear_of. It gives
    the name and its first sense, so that the caller can see whether it is one
    of those asked for. The caller must have an answer to None: ask again with
    more senses, or leave the thing without a name.
    """
    def tries():
        for sense in senses:
            for ending in tongue.stock[kind]:
                yield tongue.join([sense], ending), sense
            for epithet in tongue.table.epithet:
                if epithet != sense:
                    yield tongue.join(tongue.both(sense, epithet)), sense
        for sense in tongue.table.core:
            if sense not in senses:
                for ending in tongue.stock[kind]:
                    yield tongue.join([sense], ending), sense

    for name, sense in tries():
        # What is quickly asked is asked first.
        if (fresh(tongue.table, name, used) and clear(name, clear_of)
                and not any(alike(name, other) for other in apart_from)
                and not tongue.table.real(name)):
            return name, sense
    return None


# What the records say of tongues and names. state is a choose.State.


def _fact(state, key):
    return state.by_key[key].value if key in state.by_key else None


def world_of(state):
    """The World of a history, made when first asked for. It rests on the seed
    and the files alone, so whoever goes through the same history next, such
    as the checker, may have the last one again."""
    if state.world is None:
        words = state.content.words
        if words.last is None or words.last.seed != state.seed:
            words.last = World(words, state.seed)
        state.world = words.last
    return state.world


def own_laws(state, key):
    """The newest changes of the tongue with this key."""
    found = [_fact(state, key + "/law"), _fact(state, key + "/law2")]
    return tuple(law for law in found if law)


def line(state, key):
    """Every change since the stock's oldest tongue. A cousin has not been
    through those of the tongue it is a cousin of."""
    kin, own = _fact(state, key + "/kin"), own_laws(state, key)
    if not kin:
        return own
    laws = line(state, kin)
    if _fact(state, key + "/speech") == "cousin":
        laws = laws[:len(laws) - len(own_laws(state, kin))]
    return laws + own


def tongue_of(state, key):
    """The Tongue that the records under this key describe."""
    return world_of(state).tongue(state.value(key + "/stock"),
                                  line(state, key))


def _of_city(city):
    return "city/%d/%s" % (city, TONGUE)


def _country(state, asking):
    """What the villages round about go on speaking under foreigners."""
    if _fact(state, asking.own + "/speech") != "foreign":
        return []
    old = _of_city(asking.city - 1)
    return [_fact(state, old + "/country") or old]


def _kin(state, asking):
    speech = _fact(state, asking.own + "/speech")
    old = _of_city(asking.city - 1)
    if speech in ("same", "cousin"):
        return [old]
    if speech == "country":
        return [state.value(old + "/country")]
    if speech == "foreign":
        stock = state.value(asking.own + "/stock")
        for city in range(asking.city - 1, 0, -1):
            if _fact(state, _of_city(city) + "/stock") == stock:
                return [_of_city(city)]
    return []


def _laws(state, asking):
    bar = ()
    if _fact(state, asking.own + "/speech") == "cousin":
        bar = own_laws(state, _of_city(asking.city - 1))
    tongue = tongue_of(state, asking.own)
    return [(law, 1) for law in tongue.world.once(Tongue.possible, tongue,
                                                  tuple(bar))]


def _names_before(state, city):
    """The names of every city before this one, and of the ruler whom each
    went on quoting."""
    found = []
    for n in range(1, city):
        found.append(split(state.value("city/%d/name" % n)))
        ruler = _fact(state, "city/%d/%s" % (n, RULER))
        if ruler:
            found.append(split(ruler))
    return found


def names_so_far(state, city):
    """The same, and the name of this city."""
    return _names_before(state, city) + [
        split(state.value("city/%d/name" % city))]


@dataclass
class Carried:
    """What became of the old city's name among those who built on it."""
    name: tuple             # None if there is no form of it to be used
    swaps: list             # what Tongue.swapped() gave, if anything
    added: str = ""         # the sense of a word that was added, or ""


def carried(state, city):
    """The old city's name as those who built this one say it, or None if
    they never heard it."""
    own = "city/%d" % city
    settlers = _fact(state, own + "/settlers")
    if settlers in (None, "newcomers"):
        return None
    old = split(state.value("city/%d/name" % (city - 1)))
    tongue = tongue_of(state, _of_city(city))
    name, swaps = carry_name(old, tongue_of(state, _of_city(city - 1)),
                             tongue, own_laws(state, _of_city(city)))
    used = _names_before(state, city)
    if wearable(tongue.table, name, old, used):
        return Carried(name, swaps)
    word = "old" if settlers == "returned" else "new"
    longer = tongue.end([x for part in tongue.both(name, tongue.word(word))
                         for x in part])
    if wearable(tongue.table, longer, old, used) and (
            not echoes(longer) or echoes(old)):
        return Carried(longer, swaps, word)
    return Carried(None, [])


def _old_name(state, asking):
    found = carried(state, asking.city)
    return [spell(found.name)] if found and found.name else []


def candidates(state, city):
    """[(name, its senses)] for a city: none for a name that it kept, and one
    or two for a new one, the thing it is named for first. If any name with
    the epithet will do, there are no others."""
    own = "city/%d" % city
    named_for = state.value(own + "/named-for")
    if named_for == KEPT:
        return [(split(state.value(own + "/old-name")), ())]
    tongue = tongue_of(state, _of_city(city))
    return tongue.world.once(
        _new_names, tongue, named_for, state.value("%s/%s" % (own, named_for)),
        state.value(own + "/epithet"), tuple(_names_before(state, city)))


def _new_names(tongue, named_for, value, epithet, used):
    """The candidates for a city with these facts. used has the names before
    it."""
    table, out = tongue.table, []

    def offer(name, senses, *limits):
        """A new name must not look like kin of an old one."""
        if (good(table, name, used, *limits) and clear(name, used)
                and name not in [n for n, _ in out]):
            out.append((name, senses))
            return True
        return False

    heads = table.heads[named_for, value]
    if epithet != PLAIN:
        for head in heads:
            offer(tongue.join(tongue.both(head, epithet)), (head, epithet),
                  5, 10)
    if not out:
        for head in heads:
            for ending in tongue.stock["place"]:
                if offer(tongue.join([head], ending), (head,)):
                    break
    if not out:
        for other in table.core:
            if other not in heads and offer(
                    tongue.join(tongue.both(heads[0], other)),
                    (heads[0], other), 5, 11):
                break
    if not out:
        found = (coin_name(tongue, heads, "place", used, clear_of=used)
                 or coin_name(tongue, heads, "place", used))
        out = [(found[0], (found[1],))] if found else []
    return out


def _city_names(state, asking):
    return [(spell(name), 1) for name, _ in candidates(state, asking.city)]


def _may_be_set(state, asking, value):
    """A name set by hand need not be one that code offers."""
    return well_formed(value) and split(value) not in _names_before(
        state, asking.city)


def gloss(state, city):
    """The senses in a city's name: one, two, or none if it was kept. This is
    worked out and not recorded. For a name that is not a candidate they are
    those of the first one."""
    found = candidates(state, city)
    name = state.value("city/%d/name" % city)
    return ([senses for n, senses in found if spell(n) == name]
            or [found[0][1]])[0]


def state_of(history, content):
    """A State with the records of a finished history. history has the open
    records only."""
    state = State(content, history.seed)
    for record in history.records:
        state.add(record)
    return state


def goes_untold(state, record):
    """Whether a fact of a tongue or a name is not worth a sentence, or would
    make a false one: a stock that came with a tongue spoken here before; the
    lack of an epithet where the name took a second word to be sayable; and
    that the old name was kept, where another was set by hand."""
    if record.key == _of_city(record.city) + "/stock":
        return _fact(state, record.of + "/speech") in ("same", "cousin",
                                                       "country")
    if record.key == "city/%d/named-for" % record.city:
        return record.value == KEPT and explained(state, record.city) is None
    return (record.key == "city/%d/epithet" % record.city
            and record.value == PLAIN and len(gloss(state, record.city)) > 1)


def of_making(state, city):
    """What the facts behind a new name don't tell of it, in sentences."""
    own, senses = "city/%d/" % city, gloss(state, city)
    named_for, told = state.value(own + "named-for"), []
    if senses[0] not in state.content.words.heads[
            named_for, state.value(own + named_for)]:
        told.append("No name could be made of that, so it took another word.")
    if len(senses) == 2 and not says_epithet(state, city):
        told.append("It took a second word, since the first would not do "
                    "alone.")
    if (state.value(own + "epithet") != PLAIN
            and not says_epithet(state, city)):
        told.append("The epithet would not go into the name.")
    return told


def says_epithet(state, city):
    """Whether the epithet found its way into the name."""
    return _fact(state, "city/%d/epithet" % city) in gloss(state, city)[1:]


def has_tongue(state, city):
    return _of_city(city) in state.by_key


def meaning(state, city):
    """gloss() in English: "new grain", or "" for a name that was kept. What
    the epithet says of the thing goes before it."""
    senses = gloss(state, city)
    if len(senses) == 2 and senses[1] == _fact(state,
                                               "city/%d/epithet" % city):
        senses = senses[::-1]
    return " ".join(senses)


def explained(state, city):
    """carried(), if the city's name is what became of the old one's."""
    own = "city/%d" % city
    if state.value(own + "/named-for") != KEPT:
        return None
    found = carried(state, city)
    if found is None or found.name != split(state.value(own + "/name")):
        return None
    return found


def called(state, city):
    """A city's name, with what it meant or what it was before."""
    name = state.value("city/%d/name" % city)
    if not has_tongue(state, city):
        return name
    if explained(state, city):
        return "%s (once %s)" % (name, state.value(
            "city/%d/name" % (city - 1)))
    meant = meaning(state, city)
    return '%s ("%s")' % (name, meant) if meant else name


def of_carrying(found):
    """What was done to a kept name beside the changes, in sentences."""
    told = []
    said = ["%s for the %s" % (to, was) for was, to in found.swaps if to]
    lost = ["the " + was for was, to in found.swaps if not to]
    if said:
        said[0] = "said " + said[0]
    if lost:
        lost[0] = "left out " + lost[0]
    if said or lost:
        first, *others = said + lost
        told.append("They %s, which came easier to them." % " and ".join(
            [first + " in it"] + others))
    if found.added:
        told.append("They added their word for '%s'." % found.added)
    return told


# For generate.Sources.
OPTIONS = {("city", "name"): _city_names, (TONGUE, "law"): _laws,
           (TONGUE, "law2"): _laws}
OTHERS = {("city", "name"): _may_be_set}
FIXED = {(TONGUE, "country"): _country, (TONGUE, "kin"): _kin,
         ("city", "old-name"): _old_name}


# What can be shown of a tongue without a record of it.

def samples(tongue, city, used, each=4):
    """Names as people of this tongue might have them: up to so many men, women
    and gods, as a list for each kind. They are added to used."""
    table, found = tongue.table, []
    for kind in ("man", "woman", "god"):
        r = stream(tongue.world.seed, "sample/%d/%s" % (city, kind))
        names = []
        for _ in range(100 * each):
            if kind == "god":
                name = tongue.join([r.pick(table.sample)],
                                   r.pick(tongue.stock[kind]))
            elif r.below(4):
                name = tongue.join([r.pick(table.person)],
                                   r.pick(tongue.stock[kind]))
            else:
                name = tongue.join([r.pick(table.person),
                                    r.pick(table.person2)])
            if good(table, name, used):
                used.append(name)
                names.append(name)
                if len(names) == each:
                    break
        found.append(names)
    return found


WORDS_LISTED = 24


def listing(history, content):
    """For each city its name, its tongue and its kin, words of the tongue in
    the order of words.txt, and names that people there might have had."""
    state, cities = state_of(history, content), []
    used = _names_before(state, history.cities + 1)
    for city in range(1, history.cities + 1):
        key = _of_city(city)
        tongue, speech = tongue_of(state, key), _fact(state, key + "/speech")
        kin = _fact(state, key + "/kin")
        lines = ["%s, layer %d" % (called(state, city),
                                   history.cities + 1 - city)]
        lines.append("Tongue: %s%s. Kin: %s." % (
            tongue.name, ", " + speech if speech else "",
            state.value(state.by_key[kin].of + "/name") if kin else "none"))
        changes = [state.by_key[key + "/" + law].value for law in (
            "law", "law2") if key + "/" + law in state.by_key]
        if changes:
            lines.append("Changes: %s." % ", ".join(changes))
        lines.append("Words: %s." % ", ".join(
            "%s %s" % (sense, "".join(tongue.word(sense)))
            for sense in tongue.table.core[:WORDS_LISTED]))
        lines += ["%s: %s." % (kind, ", ".join(map(spell, some)))
                  for kind, some in zip(("Men", "Women", "Gods"),
                                        samples(tongue, city, used))]
        cities.append(lines)
    return cities


def bare(history, content):
    """For each city its name and the same samples, and nothing else."""
    state = state_of(history, content)
    used = _names_before(state, history.cities + 1)
    return [[state.value("city/%d/name" % city)] + [
        spell(name) for some in samples(
            tongue_of(state, _of_city(city)), city, used) for name in some]
        for city in range(1, history.cities + 1)]


def is_about_names(record):
    """Whether a record is part of a city's tongue or about its name."""
    parts = record.key.split("/")
    return parts[0] == "city" and len(parts) > 2 and (
        parts[2] == TONGUE or parts[2] in OF_THE_NAME)
