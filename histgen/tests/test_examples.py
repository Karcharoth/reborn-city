"""The worked examples: their values were worked out apart from this code."""
import unittest

from histgen.check import check
from histgen.chronicle import chronicle
from histgen.model import HistoryError
from histgen.tests import helpers
from histgen.why import why

ESHKALUM = """
Eshkalum, layer 2. Founded 3031 BC, fell 2908 BC.

The mound had lain empty for a time. It drew its water from canals. It lived
on barley.
The temple ruled it. The canals had to be dug out every spring, and the temple
kept the list of who owed days.
It did not want strangers. Its people feared their dead. It wrote on clay. It
was neither rich nor poor. Its soldiers were few.
It buried its dead in clay coffins with sealed lids. People thought the dead
walked home, and that a lid stamped with the family's own seal would turn them
back.
It paid in barley. The temple paid its people in rations, so every house
already owned a measuring jar.
It was built of mudbrick. Dredging left a bank of wet clay at every door, free
to whoever would mould it.
Temple porters kept its gates. The priests never let a key out of the house.
It kept its tablets in the temple storerooms. The ration lists were made up
there, and a list that left the building could be altered.
Its god had charge of the dead. What people feared most, they fed before they
fed themselves.
It outlasted the memory of its founders. A granary with one keeper carried it
through years when heirs would have fought.
It starved. The canal water left its salt in the fields, and each harvest came
up thinner.
"""

TUBARRA = """
Tubarra, layer 1. Founded 2827 BC, fell 2753 BC.

The mound had lain empty for a time.
It drew its water from wells. The old canals only brought more salt, so the
settlers dug.
It lived by its flocks. Barley would not come up through the old city's salt,
but salt-bush did, and sheep will eat salt-bush.
The heads of the old families ruled it. A well waters so many head and no
more, and the old men did the counting.
It welcomed strangers. Drovers came from every valley to sell, and a town that
turned them away would have been left to eat its own wool.
It honoured its dead.
It wrote nothing down. Old men who knew every ewe by sight had no use for marks
on clay.
It was neither rich nor poor.
Its soldiers were many and good. Boys who had kept wolves off with a sling
could keep off men.
It buried its dead under the floors of their houses. The dead were consulted
about every marriage, and nobody cared to walk far to ask.
It paid in wool by weight. A fleece was the one thing every family had at
shearing.
It was built from the bricks of dead houses. The mound under it was a hill of
bricks already made.
Each household manned the wall in turn. A family that sent no slinger lost its
say about the wells.
Its god had charge of boundaries. Every quarrel was over where one flock's
grass stopped, and people needed someone to swear by.
It did not last three generations. The flocks ate the near grass first, and
each summer the young men camped further off.
It burned. Every loft was packed with greasy wool, waiting for the price to
rise.
"""

WHY_WALLS = """\
city/4/walls = old-brick  (9 in 21)
  The mound under it was a hill of bricks already made.
    city/3/walls = mudbrick, in Eshkalum  (12 in 19)
      Dredging left a bank of wet clay at every door, free to whoever would
      mould it.
        city/3/water = canal, in Eshkalum  (chance, 5 in 15)
"""


def words(text):
    return " ".join(text.split())


class TwoCities(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.content = helpers.two_content()
        cls.history = helpers.two_cities(cls.content)

    def test_records(self):
        self.assertEqual(helpers.lines(self.history),
                         helpers.expected_lines("two-cities"))

    def test_passes_its_own_check(self):
        report = check(self.history, [], self.content)
        self.assertEqual((report.open, report.sealed, report.warnings),
                         ([], [], []))

    def test_chronicle(self):
        cities = chronicle(self.history, self.content).split("\n\n\n")
        self.assertEqual(len(cities), 4)
        self.assertEqual(words(cities[2]), words(ESHKALUM))
        self.assertEqual(words(cities[3]), words(TUBARRA))

    def test_why(self):
        self.assertEqual(why(self.history, self.content, "city/4/walls"),
                         WHY_WALLS)

    def test_odds_show_what_spoke_against(self):
        text = why(self.history, self.content, "city/4/fall/kind", odds=True)
        odds = text[text.index("The odds, out of 22"):].splitlines()
        rows = {line.split()[0]: line.split()[1] for line in odds[1:]}
        self.assertEqual(rows, {"flood": "0", "fire": "10", "famine": "0",
                                "invasion": "4", "plague": "8"})
        invasion = [line for line in odds if "invasion" in line][0]
        self.assertIn("good-slings -4", invasion)
        self.assertIn("known-road +6", invasion)


class LaterPackages(unittest.TestCase):
    """Rules that later work will need: descent, reuse, several peoples."""

    def test_records(self):
        self.assertEqual(helpers.lines(helpers.later_history()),
                         helpers.expected_lines("later-packages"))

    def test_the_stone_rests_on_the_fifth_god(self):
        record = [r for r in helpers.later_history().records
                  if r.key == "city/7/object/1"][0]
        self.assertEqual(record.why, ["oath-stone city/7/god/5/domain"])

    def test_numbers_may_have_gaps(self):
        values = {k: "no" if k == "city/7/god/2" else v
                  for k, v in helpers.chosen_values("later-packages").items()
                  if not k.startswith("city/7/god/2/")}
        values["city/4/reuse/1"] = "no"
        history = helpers.generate(1, helpers.later_content(), [4, 7], values,
                                   helpers.LATER_SOURCES)
        expected = [line for line in helpers.expected_lines("later-packages")
                    if '"key":"city/7/god/2' not in line]
        self.assertEqual(helpers.lines(history), expected)

    def test_names_must_be_bound(self):
        with self.assertRaisesRegex(HistoryError, "nothing is bound"):
            helpers.generate(1, helpers.later_content(), [4])


if __name__ == "__main__":
    unittest.main()
