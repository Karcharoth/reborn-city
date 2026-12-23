"""The years of a history, and what had reached the river lands by then.

The first city is founded in the world's 'first-year', and every later one so
many years after the last fall as the mound lay empty. Fifteen such draws would
end anywhere within several centuries, so a calendar has a say in the year
inside a band, and shuts the band that would make things much worse. It never
touches a reason: which band is drawn is a matter of the content files.
"""
from histgen.model import MAX_CITIES

# When the calendar has each city founded: the first one, the years from one
# to the next, and the city after which there are fewer of them.
DUE_FIRST = -3490
APART = 235
LAST_FAR_APART = 10
APART_LATER = 178
USUAL_GAP = 65          # years from a fall to the next founding
LAST_FALL = -200        # the year by which the last city should have fallen
FAR_OUT = 40            # years off at which the outermost third is drawn from
TOO_FAR_OUT = 100       # years off at which a band is shut
NARROW = 20             # a band no wider than this is left whole
HEIGHT = 60             # years from the founding to the city at its best
# What reached the river lands, in the order of the ages named for it.
AGES = ("signs", "bronze", "horses", "iron", "letters", "coin")


def due(city):
    """The year in which the calendar has a city founded."""
    early = min(city, LAST_FAR_APART)
    return (DUE_FIRST + APART * (early - 1) + APART_LATER * (city - early))


def _year(state, key):
    return int(state.value(key))


def _fell_before(state, asking):
    return _year(state, "city/%d/fell" % (asking.city - 1))


def leaning(option, late):
    """The third of a band that brings a history back to the calendar, as
    (low, high). late is how many years behind it the history is."""
    width = option.high - option.low
    if width <= NARROW:
        return option.low, option.high
    third = width // 3
    # 0 for the lowest third, 100 for the middle one, 200 for the highest.
    lean = min(100, abs(late) * 100 // FAR_OUT)
    place = 100 - lean if late > 0 else 100 + lean
    low = option.low + (width - third) * place // 200
    return low, low + third


def stood_range(state, asking, option):
    """For Sources.ranges: how long a city may stand."""
    founded = _year(state, asking.own + "/founded")
    late = founded - due(asking.city)
    low, high = leaning(option, late)
    if asking.city == MAX_CITIES:
        high = max(option.low, min(high, LAST_FALL - founded))
        low = min(low, high)
    shut = (option.id == "long" and late > TOO_FAR_OUT
            or option.id == "short" and late < -TOO_FAR_OUT)
    return low, high, not shut


def empty_range(state, asking, option):
    """For Sources.ranges: how long the mound may lie empty."""
    late = _fell_before(state, asking) + USUAL_GAP - due(asking.city)
    return leaning(option, late) + (True,)


def founded(state, asking):
    if asking.city == 1:
        return [state.value("world/first-year")]
    return [str(_fell_before(state, asking)
                + _year(state, asking.own + "/empty"))]


def fell(state, asking):
    return [str(_year(state, asking.own + "/founded")
                + _year(state, asking.own + "/stood"))]


def age(state, asking):
    """The newest thing to arrive by the time the city was at its best."""
    height = _year(state, asking.own + "/founded") + HEIGHT
    come = [name for name in AGES if _year(state, "world/" + name) <= height]
    return [come[-1] if come else "early"]


# For generate.Sources.
RANGES = {("city", "stood"): stood_range, ("city", "empty"): empty_range}
FIXED = {("city", "founded"): founded, ("city", "fell"): fell,
         ("city", "age"): age}
