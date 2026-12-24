"""What a city left that lasts, what later cities found of it, and where a
city's signs came from.

Each city leaves one 'work'. The next city is offered, as its 'find's, the
things that the last one had and did not break, the oldest first, and then the
last one's own work. A find is bound to two names: 'old', the work it is, and
'last', what the city before did with it ("" if it was that city's own).
"""
WORK = "work"
FIND = "find"
KEPT = 2                # finds carried on from the last city, at most
# Which of its maker's facts a thing is marked with, the best first.
SHOWS = {"idol": ("charge", "heart", "livelihood"),
         "duck": ("livelihood", "heart", "charge")}
USUAL_SHOWS = ("heart", "livelihood", "charge")
BROKEN = "broken"       # the use that ends a thing
FROM_ABROAD = "from-abroad"


def _find_slots(state, parent):
    """The last city's finds that are still whole, then what it left."""
    city = state.by_key[parent].city
    if city == 1:
        return []
    before = "city/%d" % (city - 1)
    slots = [{"old": state.value(key + "/origin"), "last": key}
             for key in state.things(before, FIND)
             if state.value(key + "/use") != BROKEN][:KEPT]
    work = before + "/" + WORK
    if work in state.by_key:
        slots.append({"old": work, "last": ""})
    return [(n + 1, bound) for n, bound in enumerate(slots)]


def _origin(state, asking):
    return [asking.names["old"]]


def _maker(state, city):
    own = "city/%d/" % city
    charge = state.by_key.get(own + "god/1/domain")
    return {"heart": state.value(own + "heart"),
            "livelihood": state.value(own + "livelihood"),
            "charge": charge.value if charge else None}


def _mark(state, asking):
    """A fact of the city that made it: the first that no older thing of its
    kind is marked with, or else the first."""
    what = state.value(asking.own + "/what")
    had = []
    for n in range(1, asking.city):
        work = "city/%d/%s" % (n, WORK)
        if (work + "/mark" in state.by_key
                and state.value(work + "/what") == what):
            had.append(state.value(work + "/mark"))
    facts = _maker(state, asking.city)
    marks = [facts[f] for f in SHOWS.get(what, USUAL_SHOWS) if facts[f]]
    fresh = [m for m in marks if m not in had]
    return (fresh or marks)[:1]


def _signs_from(state, asking):
    """The last city, or, for signs from abroad, the latest older city with
    the same signs, whose cousins they are. None if nothing is related."""
    how = state.by_key.get(asking.own + "/learned")
    if how is None:
        return []
    if how.value != FROM_ABROAD:
        return ["city/%d" % (asking.city - 1)]
    signs = state.value(asking.own + "/signs")
    for n in range(asking.city - 1, 0, -1):
        found = state.by_key.get("city/%d/signs" % n)
        if found is not None and found.value == signs:
            return ["city/%d" % n]
    return []


# For generate.Sources.
SLOTS = {FIND: _find_slots}
FIXED = {(FIND, "origin"): _origin, (WORK, "mark"): _mark,
         ("city", "signs-from"): _signs_from}
APART = ((FIND, "use"),)
NAMES = {FIND: {"old": WORK, "last": FIND}}
