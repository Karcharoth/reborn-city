"""The years: what they are worked out from, and the calendar behind them.

The expected years were worked out by hand from the rules, which are: city n is
due 235 years after the last one up to the tenth and 178 after that, from 3490
BC; a year is drawn from one third of its band, the outermost at 40 years off;
more than 100 years off, the band that would add to it is shut.
"""
import unittest

from histgen import years
from histgen.check import check
from histgen.choose import Asking, State
from histgen.content import Option
from histgen.generate import Sources, generate
from histgen.model import HistoryError, Record
from histgen.tests import helpers
from histgen.tests.test_choose import HEAD, Making, clause

SHORT = Option("short", 2, (), low=60, high=99)
MIDDLING = Option("middling", 2, (), low=100, high=199)
LONG = Option("long", 2, (), low=200, high=300)
WORLD = {"first-year": -3500, "signs": -3200, "bronze": -2700,
         "horses": -2000, "iron": -1200, "letters": -900, "coin": -600}


def state_with(**facts):
    """A State with the world's years and other facts, by key."""
    state = State(helpers.real_content(), 0)
    values = {"world/" + name: year for name, year in WORLD.items()}
    values.update({"city/" + key.replace("_", "/"): value
                   for key, value in facts.items()})
    for key, value in values.items():
        parts = key.split("/")
        city = int(parts[1]) if parts[0] == "city" else 0
        state.add(Record(key, city, "fact", parts[-1], "fixed",
                         "/".join(parts[:-1]), str(value)))
    return state


def asking(city, trait):
    own = "city/%d" % city
    return Asking(own + "/" + trait, own, "world", "city", trait, city)


class Calendar(unittest.TestCase):
    def test_when_each_city_is_due(self):
        for city, year in ((1, -3490), (2, -3255), (10, -1375), (11, -1197),
                           (15, -485)):
            self.assertEqual(years.due(city), year)

    def test_the_third_of_a_band(self):
        """Middling is 100 to 199: 99 wide, a third is 33, and its lowest year
        goes from 100 to 166."""
        for late, low in ((0, 133), (20, 116), (40, 100), (400, 100),
                          (-20, 149), (-40, 166), (-400, 166)):
            self.assertEqual(years.leaning(MIDDLING, late), (low, low + 33),
                             late)

    def test_a_narrow_band_is_left_whole(self):
        for low, high in ((0, 2), (3, 20)):
            self.assertEqual(years.leaning(
                Option("any", 1, (), low=low, high=high), 400), (low, high))

    def stood(self, city, founded, option):
        return years.stood_range(state_with(**{
            "%d_founded" % city: founded}), asking(city, "stood"), option)

    def test_what_a_calendar_shuts(self):
        """City 2 is due in 3255 BC."""
        for founded, short, long in ((-3255, True, True),
                                     (-3155, True, True),
                                     (-3154, True, False),
                                     (-3355, True, True),
                                     (-3356, False, True)):
            self.assertEqual(self.stood(2, founded, SHORT)[2], short)
            self.assertEqual(self.stood(2, founded, LONG)[2], long)
            self.assertTrue(self.stood(2, founded, MIDDLING)[2])

    def test_the_last_city_falls_by_200_bc_if_its_band_lets_it(self):
        """The fifteenth is due in 485 BC. On time, middling is 133 to 166."""
        self.assertEqual(self.stood(15, -485, MIDDLING), (133, 166, True))
        self.assertEqual(self.stood(14, -350, MIDDLING)[:2], (100, 133))
        self.assertEqual(self.stood(15, -350, MIDDLING), (100, 133, True))
        self.assertEqual(self.stood(15, -320, MIDDLING), (100, 120, True))
        self.assertEqual(self.stood(15, -290, MIDDLING), (100, 100, True))
        self.assertEqual(self.stood(15, -240, SHORT), (60, 60, True))

    def test_how_long_the_mound_lies_empty(self):
        """City 3 is due in 3020 BC, 65 years after a fall in 3085 BC. Ages are
        60 to 260 years, a third of which is 66."""
        ages = Option("ages", 0, (), low=60, high=260)
        for fell, band in ((-3085, (127, 193)), (-3045, (60, 126)),
                           (-3125, (194, 260))):
            state = state_with(**{"2_fell": fell})
            self.assertEqual(years.empty_range(
                state, asking(3, "empty"), ages), band + (True,))


class Ages(unittest.TestCase):
    def age(self, founded):
        return years.age(state_with(**{"4_founded": founded}),
                         asking(4, "age"))

    def test_sixty_years_before_and_sixty_one(self):
        self.assertEqual(self.age(-2760), ["bronze"])
        self.assertEqual(self.age(-2761), ["signs"])

    def test_every_age(self):
        for founded, age in ((-3500, "early"), (-3200, "signs"),
                             (-2700, "bronze"), (-1500, "horses"),
                             (-1200, "iron"), (-700, "letters"),
                             (-600, "coin")):
            self.assertEqual(self.age(founded), [age])

    def test_three_cities_by_hand(self):
        """The last of them, once its years are set."""
        content = helpers.real_content()
        forced = {"world/" + name: str(year) for name, year in WORLD.items()}
        history = generate(3, content, 3, forced)
        facts = {r.key: r.value for r in history.records}
        fell = -3500
        for city in (1, 2, 3):
            own = "city/%d/" % city
            founded = fell + int(facts.get(own + "empty", 0))
            fell = founded + int(facts[own + "stood"])
            self.assertEqual(int(facts[own + "founded"]), founded)
            self.assertEqual(int(facts[own + "fell"]), fell)
            self.assertEqual(facts[own + "age"], "early" if founded < -3260
                             else "signs" if founded < -2760 else "bronze")
        self.assertNotIn("city/1/empty", facts)
        self.assertEqual(facts["city/1/age"], "early")

    def test_the_ages_are_the_worlds_years_in_order(self):
        content = helpers.real_content()
        world = content.things["world"].traits
        self.assertEqual([t.name for t in world],
                         ["first-year"] + list(years.AGES))
        bands = [t.options[0] for t in world]
        for before, after in zip(bands, bands[1:]):
            self.assertLess(before.high, after.low)
        self.assertEqual([o.id for o in content.trait("city", "age").options],
                         ["early"] + list(years.AGES))

    def test_the_world_gives_no_reason(self):
        for record in helpers.history(helpers.real_content(), 1).records:
            if record.of == "world" and record.what == "fact":
                self.assertEqual((record.how, record.why), ("roll", []))


class SetByHand(unittest.TestCase):
    def test_a_year_outside_the_calendars_third(self):
        """Any year of the band will do, and the checker takes it too."""
        content = helpers.real_content()
        for seed in range(12):
            plain = generate(seed, content, 3)
            facts = {r.key: r.value for r in plain.records}
            key = "city/3/stood"
            band = content.trait("city", "stood").option_for(facts[key])
            for year in (band.low, band.high):
                history = generate(seed, content, 3, {key: str(year)})
                history.set = ["%s=%d" % (key, year)]
                self.assertEqual(check(history, [], content).open, [])
                self.assertIn(str(year), [r.value for r in history.records
                                          if r.key == key])

    def test_ages_and_founding_cannot_be_set(self):
        for key in ("city/2/age", "city/2/founded", "city/2/fell"):
            with self.assertRaisesRegex(HistoryError, "not a choice"):
                generate(1, helpers.real_content(), 2, {key: "early"})


NUMBER = HEAD.replace("option:brick:3", "option:clay:3") + """\
trait:height:city:int
minor:yes
seen:look:Steps.
seen:play:Padding.
option:low:3
range:1:9
option:tall:2
range:10:30
""" + clause("wet", "low", 4, "water:=:canal") + clause(
    "dry", "tall", 6, "water:=:canal")


class Limits(Making):
    """Sources.ranges and Sources.tired, on a small world."""

    def height(self, ranges, values=None):
        sources = Sources(ranges={("city", "height"): ranges})
        return self.make([], values, sources=sources, head=NUMBER.replace(
            "trait:height", clause("w", "clay", 4, "water:=:canal")
            + "trait:height"))["city/1/height"]

    def test_a_range_is_narrowed(self):
        found = self.height(lambda state, asking, option:
                            (option.low + 2, option.low + 2, True))
        self.assertIn(found.value, ("3", "12"))
        self.assertEqual(found.total, 3 + 4 + 2 + 6)

    def test_an_option_is_shut(self):
        found = self.height(lambda state, asking, option:
                            (option.low, option.low, option.id == "tall"))
        self.assertEqual((found.value, found.won, found.total),
                         ("10", 8, 8))

    def test_what_is_shut_opens_if_nothing_else_is_left(self):
        found = self.height(lambda state, asking, option: (2, 2, False))
        self.assertEqual((found.value, found.total), ("2", 15))

    def test_a_value_set_by_hand_may_lie_outside(self):
        def lowest(state, asking, option):
            return option.low, option.low, option.id == "low"

        found = self.height(lowest, {"city/1/height": "9"})
        self.assertEqual((found.value, found.won), ("9", 7))
        with self.assertRaisesRegex(HistoryError, "cannot be"):
            self.height(lowest, {"city/1/height": "10"})

    def walls(self, tired):
        return self.make([clause("a", "brick", 4, "water:=:canal"),
                          clause("b", "brick", 6, "arms:=:weak"),
                          clause("c", "stone", 5, "water:=:canal")],
                         {"city/1/walls": "brick"}, sources=Sources(
                             tired={("city", "walls"): lambda state, asking:
                                    tired}))["city/1/walls"]

    def test_a_tired_reason_is_not_in_the_draw(self):
        found = self.walls(["b", "c"])
        self.assertEqual((found.won, found.total, found.why),
                         (7, 7, ["a city/1/water"]))

    def test_tired_reasons_come_back_if_nothing_else_is_left(self):
        found = self.walls(["a", "b", "c"])
        self.assertEqual((found.won, found.total), (13, 20))
        self.assertEqual(found.why, ["b city/1/arms", "a city/1/water"])


if __name__ == "__main__":
    unittest.main()
