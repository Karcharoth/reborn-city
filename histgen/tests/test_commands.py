"""The command line, why and the chronicle."""
import copy
import functools
import os
import unittest

from histgen import content as content_module
from histgen import rawfile
from histgen.chronicle import chronicle, seen
from histgen.generate import generate
from histgen.model import CODE, History, HistoryError, Record
from histgen.tests import helpers
from histgen.why import why


class Commands(unittest.TestCase):
    def setUp(self):
        self.folder = helpers.Folder(self)
        self.file = self.folder.file("h.json")

    def run_main(self, *args):
        return helpers.run_main(*args)

    def test_good_use(self):
        """Each command loads the content itself here."""
        run_main = functools.partial(helpers.run_main, fresh=True)
        self.assertEqual(run_main("gen", "7", "--out", self.file),
                         (0, self.file + "\n", ""))
        self.assertEqual(run_main("check", self.file), (0, "", ""))
        code, out, err = run_main("chronicle", self.file)
        self.assertEqual((code, err, out.count(", layer ")), (0, "", 15))
        code, out, err = run_main("names", self.file)
        self.assertEqual((code, err, out.count(", layer ")), (0, "", 15))
        code, out, err = run_main("why", self.file, "city/4/walls",
                                  "--depth", "1", "--odds")
        self.assertEqual((code, err), (0, ""))
        self.assertTrue(out.startswith("city/4/walls = "))

    def test_seen_on_the_command_line(self):
        self.run_main("gen", "7", "--out", self.file)
        history = rawfile.load(self.file)
        code, out, err = self.run_main("chronicle", self.file, "--seen")
        self.assertEqual((code, out, err), (
            0, seen(history, helpers.real_content()), ""))

    def test_cities(self):
        for number in ("1", "15"):
            self.assertEqual(self.run_main(
                "gen", "7", "--out", self.file, "--cities", number)[0], 0)
            out = self.run_main("chronicle", self.file)[1]
            self.assertIn(", layer %s. " % number, out)

    def test_other_content(self):
        data = os.path.join(helpers.DATA, "two-cities")
        # That content covers only its own cities, so ask for one of those.
        values = []
        for key, value in helpers.chosen_values("two-cities").items():
            if key.startswith("city/1/"):
                values += ["--set", "%s=%s" % (key, value)]
        self.assertEqual(self.run_main("gen", "7", "--out", self.file,
                                       "--cities", "1", "--data", data,
                                       *values)[0], 0)
        self.assertEqual(self.run_main("check", self.file, "--data", data),
                         (0, "", ""))
        code, out, err = self.run_main("check", self.file)
        self.assertEqual((code, out), (2, ""))
        self.assertIn("other content files", err)

    def test_bad_use(self):
        self.run_main("gen", "7", "--out", self.file)
        for args in ([], ["dig"], ["gen"], ["gen", "7"],
                     ["gen", "-1", "--out", self.file],
                     ["gen", "x", "--out", self.file],
                     ["gen", str(1 << 64), "--out", self.file],
                     ["gen", "7", "--out", self.file, "--cities", "0"],
                     ["gen", "7", "--out", self.file, "--cities", "16"],
                     ["gen", "7", "--out", "/nonexistent/h.json"],
                     ["gen", "7", "--out", self.file, "--set", "city/1/water"],
                     ["gen", "7", "--out", self.file, "--data",
                      "/nonexistent"],
                     ["check"], ["check", "/nonexistent/h.json"],
                     ["chronicle", "/nonexistent/h.json"],
                     ["why", self.file], ["why", self.file, "city/99/water"],
                     ["why", self.file, "city/1/water", "--depth", "-1"]):
            code, out, err = self.run_main(*args)
            self.assertEqual((code, out), (2, ""), args)
            self.assertTrue(err, args)

    def test_faults_give_1(self):
        self.run_main("gen", "7", "--out", self.file)
        text = self.folder.read("h.json")
        self.assertIn('"won":', text)
        self.folder.write("h.json", text.replace('"won":', '"won":1', 1))
        code, out, _ = self.run_main("check", self.file)
        self.assertEqual(code, 1)
        self.assertTrue(out.startswith("world/first-year: "), out)

    def test_set(self):
        good = ["--set", "city/1/water=marsh", "--set", "city/1/stood=220"]
        code, _, err = self.run_main("gen", "7", "--out", self.file, *good)
        self.assertEqual((code, err), (0, ""))
        self.assertIn('"set":["city/1/water=marsh","city/1/stood=220"]',
                      self.folder.read("h.json"))
        self.assertEqual(self.run_main("check", self.file), (0, "", ""))
        out = self.run_main("why", self.file, "city/1/water")[1]
        self.assertEqual(out, "city/1/water = marsh  (chance, 4 in 16) "
                         "(set by hand)\n")
        for bad in ("city/1/nonsense=1", "city/16/water=river",
                    "city/1/founded=-3500", "city/1/water=lake",
                    "city/1/walls=old-brick", "city/1/god/1=no",
                    "city/1/water=", "=river"):
            code, out, err = self.run_main("gen", "7", "--out", self.file,
                                           "--set", bad)
            self.assertEqual((code, out), (2, ""), bad)
            self.assertTrue(err.startswith("error: "), bad)
        self.assertEqual(self.run_main(
            "gen", "7", "--out", self.file, "--set", "city/1/water=marsh",
            "--set", "city/1/water=river")[0], 2)

    def test_very_long_number(self):
        for value in ("9" * 5000, "-" + "9" * 5000):
            code, out, err = self.run_main(
                "gen", "7", "--out", self.file, "--set",
                "city/1/stood=" + value)
            self.assertEqual((code, out), (2, ""))
            self.assertTrue(err.startswith("error: "))

    def test_damage_that_is_well_formed(self):
        """Readers say so and point to 'check', which finds it."""
        self.run_main("gen", "7", "--out", self.file)
        history = rawfile.load(self.file)

        def a_derived(records):
            return [r for r in records if r.how == "derived"][0]

        def clause(records):
            record = a_derived(records)
            record.why[0] = "nonsense " + record.why[0].split(" ", 1)[1]

        def key(records):
            record = a_derived(records)
            record.why[0] = record.why[0].split(" ")[0] + " city/9/nonsense"

        def unknown(records):
            a_derived(records).key = "city/1/nonsense"

        def no_reason(records):
            a_derived(records).why = []

        def value(records):
            a_derived(records).value = "nonsense"

        def cities(records):
            bad.cities = 10 ** 9

        for damage in (clause, key, unknown, no_reason, value, cities):
            bad = copy.deepcopy(history)
            damage(bad.records)
            with open(self.file, "wb") as f:
                f.write(rawfile.write(bad))
            for command in (["chronicle", self.file],
                            ["why", self.file, "city/1"]):
                code, out, err = self.run_main(*command)
                self.assertEqual((code, out), (2, ""), damage.__name__)
                self.assertIn("'check' says where", err)
            self.assertEqual(self.run_main("check", self.file)[0], 1,
                             damage.__name__)

    def test_changed_sentence_warns(self):
        self.run_main("gen", "7", "--out", self.file)
        data = helpers.Folder(self, copy_of=helpers.REAL)
        data.write("20-roots.txt", data.read("20-roots.txt").replace(
            "It wrote on clay.", "It wrote upon clay."))
        for command in (["check", self.file], ["chronicle", self.file],
                        ["why", self.file, "city/1/water"]):
            code, _, err = self.run_main(*command, "--data", data.path)
            self.assertEqual(code, 0)
            self.assertIn("the sentences have changed", err)


class Why(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.content = helpers.two_content()
        cls.history = helpers.two_cities(cls.content)

    def test_every_record_of_20_seeds(self):
        content = content_module.load(helpers.REAL)
        for seed in range(20):
            history = generate(seed, content)
            for record in history.records:
                text = why(history, content, record.key)
                self.assertTrue(text.startswith(record.key))

    def test_depth(self):
        def lines(depth):
            return why(self.history, self.content, "city/4/walls",
                       depth).splitlines()
        self.assertEqual(lines(0), ["city/4/walls = old-brick  (9 in 21)"])
        self.assertEqual(lines(1)[-1], "    city/3/walls = mudbrick, in "
                         "Eshkalum  (12 in 19)")
        self.assertEqual(len(lines(1)), 3)
        self.assertEqual(len(lines(2)), 6)

    def test_above(self):
        """Water leads to its own ruler, so the second time is short."""
        text = why(self.history, self.content, "city/3/money")
        self.assertIn("city/3/ruler = temple  (17 in 30)", text)
        text = why(self.history, self.content, "city/4/water")
        self.assertIn(
            "    city/3/water = canal, in Eshkalum  (chance, 5 in 15)\n"
            "    city/3/fall/kind = famine, in Eshkalum  (10 in 18)\n", text)
        self.assertIn("        city/3/water = canal, in Eshkalum  "
                      "(chance, 5 in 15) (above)\n", text)

    def test_a_thing_lists_its_facts(self):
        self.assertEqual(why(self.history, self.content, "city/4/fall"),
                         "city/4/fall  (not a choice)\n  Its facts:\n"
                         "    city/4/fall/kind\n")

    def test_odds_of_something_fixed(self):
        self.assertIn("no odds", why(self.history, self.content,
                                     "city/4/fell", odds=True))

    def test_odds_of_every_choice_add_up(self):
        for record in self.history.records:
            if record.how != "fixed":
                text = why(self.history, self.content, record.key, odds=True)
                self.assertIn("The odds, out of %d:" % record.total, text)


class Chronicle(unittest.TestCase):
    def test_seen(self):
        """What a walk through a city shows: a line for each fact, with what
        is left of the old city's heart, and none of the rest. What lies in
        the heart comes straight after it, and what is middling is left out."""
        content = helpers.real_content()
        records = [Record("world", 0, "thing", "world", "fixed")]
        for city, facts in ((1, {"heart": "landing"}), (2, {
                "name": "Zarriqat", "empty": "80", "settlers": "newcomers",
                "livelihood": "barley", "loud/1": "livelihood",
                "heart": "tower", "old-heart": "turned",
                "openness": "wary", "wealth": "middling", "arms": "middling",
                "turned-to": "graves", "steps": "washed", "prize": "silver",
                "stood": "80"})):
            own = "city/%d" % city
            records.append(Record(own, city, "thing", "city", "fixed",
                                  "world"))
            records += [Record(own + "/" + name, city, "fact", name.split(
                "/")[0], "roll", own, value) for name, value in facts.items()]
            records.append(Record(own + "/fall", city, "thing", "fall",
                                  "fixed", own))
            records.append(Record(own + "/fall/kind", city, "fact", "kind",
                                  "derived", own + "/fall", "invasion"))
        history = History(CODE, content.rules, content.texts, 0, [], 2,
                          records)
        words = " ".join(seen(history, content).split())
        self.assertEqual(words, (
            "City 1 Masts or bundled prows above the roofs, and a street that "
            "ends in water. It was sacked. "
            "City 2 The old floors lie deep down under dust, and there are "
            "grass roots all the way through it. Houses are built straight "
            "across the old streets, but most of what stood in the open has "
            "been left standing, since nobody knows whose it is. It lived on "
            "barley. A stepped tower of brick over the roofs, with smoke at "
            "the top. Anyone might climb the tower who had washed first. "
            "Up in the temple's tower, silver is kept bowl inside bowl, and "
            "somebody counts the bowls at dusk. A long sloped quay with "
            "mooring stones, whatever the water has done since. That is the "
            "old city's heart, and it is in use, though it was plainly built "
            "for something else. "
            "The first families buried their dead in the old heart. The "
            "doorsteps are hardly worn. It was sacked."))

    def test_a_missing_sentence_stops_it(self):
        folder = helpers.Folder(self, helpers.DATA + "/two-cities")
        text = folder.read("two-cities.txt")
        self.assertIn("text:It burned.\n", text)
        folder.write("two-cities.txt", text.replace("text:It burned.\n", ""))
        content = folder.load()
        with self.assertRaisesRegex(HistoryError,
                                    "no sentence for city/4/fall/kind = fire"):
            chronicle(helpers.two_cities(content), content)

    def test_uses_no_generator_code(self):
        path = os.path.join(helpers.ROOT, "histgen", "chronicle.py")
        with open(path, encoding="utf-8") as f:
            text = f.read()
        for name in ("generate", "choose", "rng"):
            self.assertNotIn("histgen." + name, text)


if __name__ == "__main__":
    unittest.main()
