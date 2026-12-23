"""The ruler whom a city went on quoting: whether there is one, what he was
called, and which reasons for his deed have been given too lately."""
from histgen import names
from histgen.model import split_reason
from histgen.words import spell, split, well_formed

KING = "king"           # the kind of thing that he is
RESTED = 4              # rulers in a row who have different reasons
# What a ruler's name speaks of, by who ruled. City by city, another of the
# three is tried first.
NAMED = {"temple": ("servant", "gift", "heard"),
         "palace": ("lion", "bull", "king"),
         "elders": ("son", "guards", "hand"),
         "merchants": ("gave", "light", "star")}


def _slots(state, parent):
    """A village has nobody whose name would be cut into anything."""
    return [] if state.value(parent + "/size") == "village" else [(1, {})]


def _name(state, asking):
    """One that sounds like no name so far; if there is none, one that is only
    not the same."""
    city = asking.city
    senses = NAMED[state.value("city/%d/ruler" % city)]
    turn = city % len(senses)
    senses = senses[turn:] + senses[:turn]
    tongue = names.tongue_of(state, "city/%d/%s" % (city, names.TONGUE))
    found = tongue.world.once(_coined, tongue, senses,
                              tuple(names.names_so_far(state, city)))
    return [(spell(found[0]), 1)] if found else []


def _coined(tongue, senses, used):
    return (names.coin_name(tongue, senses, "man", used, used)
            or names.coin_name(tongue, senses, "man", used))


def _may_be_set(state, asking, value):
    """As for a city: any that can be said, and is not in use."""
    return well_formed(value) and split(value) not in (
        names.names_so_far(state, asking.city))


def _told_lately(state, asking):
    """The reasons first given for the deeds of the last few rulers."""
    deeds = [state.by_key.get("city/%d/%s/deed" % (n, KING))
             for n in range(asking.city - 1, 0, -1)]
    return [split_reason(deed.why[0])[0]
            for deed in [d for d in deeds if d is not None][:RESTED]]


# For generate.Sources.
SLOTS = {KING: _slots}
OPTIONS = {(KING, "name"): _name}
OTHERS = {(KING, "name"): _may_be_set}
TIRED = {(KING, "deed"): _told_lately}
