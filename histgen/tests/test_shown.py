"""What a person sees of the tongues and the names, in every command."""
import functools
import re
import unittest

from histgen import names, rawfile
from histgen.check import check
from histgen.chronicle import chronicle
from histgen.generate import generate
from histgen.names import candidates, gloss, state_of, tongue_of
from histgen.tests import helpers
from histgen.tests.helpers import city_facts as facts
from histgen.words import spell, split, well_formed


def setUpModule():
    global CONTENT
    CONTENT = helpers.real_content()


@functools.lru_cache(maxsize=None)
def english():
    """Every word of the sentences, for a tongue may have 'let' too."""
    found = set()
    for name in sorted(helpers.os.listdir(helpers.REAL)):
        if name.endswith(".txt") and name not in ("words.txt", "blocked.txt"):
            with open(helpers.os.path.join(helpers.REAL, name)) as f:
                found.update(re.findall("[a-z]+", f.read().lower()))
    return found


class Shown(unittest.TestCase):
    """What a person sees, for two stories that are set by hand."""

    # One people wearing its name smooth, until others come. Layers 6 to 1 are
    # cities 10 to 15.
    SMOOTH = [(10, "newcomers", "foreign", None, "Zushabul"),
              (11, "returned", "same", ("u-to-o",), "Zoshabul"),
              (12, "neighbours", "cousin", ("z-to-s", "k-to-kh"), "Soshabul"),
              (13, "neighbours", "cousin", ("sh-to-s", "a-to-o"), "Sosobul"),
              (14, "newcomers", "foreign", ("p-to-f", "i-to-e"), "Nafetenk"),
              (15, "returned", "same", ("t-to-th",), "Nafethenk")]
    # A tongue under a tongue. Layers 10 to 7 are cities 6 to 9.
    UNDER = [(6, "newcomers", "foreign", None, "Ranadur"),
             (7, "returned", "same", ("a-to-o",), "Rikodur"),
             (8, "newcomers", "foreign", ("s-to-sh", "y-to-z"), "Ribalshud"),
             (9, "neighbours", "country", ("i-to-e", "k-to-kh"), "Revarzud")]
    MORE = {
        2: {"city/1/water": "marsh", "city/1/livelihood": "fishing",
            "city/1/tongue/stock": "marsh", "city/9/settlers": "newcomers",
            "city/9/livelihood": "trade", "city/9/tongue/stock": "sands",
            "city/9/fall/kind": "plague",
            "city/10/tongue/stock": "river",
            "city/10/livelihood": "barley", "city/10/epithet": "new",
            "city/10/named-for": "livelihood",
            "city/10/fall/kind": "fire",
            "city/14/tongue/stock": "hills", "city/14/water": "canal",
            "city/14/livelihood": "barley", "city/14/ruler": "temple",
            "city/14/openness": "closed",
            "city/14/heart": "tower",
            "city/14/named-for": "heart", "city/14/epithet": "shut",
            "city/14/fall/kind": "fire"},
        99: {"city/1/livelihood": "herds", "city/1/tongue/stock": "grass",
             "city/5/settlers": "neighbours", "city/5/water": "river",
             "city/5/livelihood": "fishing",
             "city/5/fall/kind": "plague",
             "city/6/livelihood": "herds", "city/6/tongue/stock": "sands",
             "city/6/heart": "fold", "city/6/named-for": "heart",
             "city/6/epithet": "none", "city/6/fall/kind": "fire",
             "city/7/water": "wells", "city/7/openness": "open",
             "city/7/named-for": "water",
             "city/7/epithet": "none", "city/7/fall/kind": "plague",
             "city/8/water": "river", "city/8/livelihood": "trade",
             "city/8/tongue/stock": "grass", "city/8/heart": "landing",
             "city/8/named-for": "heart", "city/8/epithet": "silver"}}

    @classmethod
    def setUpClass(cls):
        cls.told = {}
        for seed, story in ((2, cls.SMOOTH), (99, cls.UNDER)):
            values = dict(cls.MORE[seed])
            for n, settlers, speech, laws, name in story:
                own = "city/%d/" % n
                values.update({own + "settlers": settlers,
                               own + "tongue/speech": speech,
                               own + "name": name})
                if own + "named-for" not in values:
                    values[own + "named-for"] = "kept"
                if laws:
                    values[own + "tongue/law"] = laws[0]
                if laws and len(laws) > 1:
                    values[own + "tongue/law2"] = laws[1]
            cls.told[seed] = values

    def run_main(self, *args):
        code, out, err = helpers.run_main(*args)
        self.assertEqual((code, err), (0, ""), args)
        return out

    def file(self, seed):
        folder = helpers.Folder(self)
        path = folder.file("h.json")
        sets = [part for key, value in self.told[seed].items()
                for part in ("--set", "%s=%s" % (key, value))]
        self.run_main("gen", str(seed), "--out", path, *sets)
        self.assertEqual(self.run_main("check", path), "")
        return path

    def test_one_people_wearing_its_name_smooth(self):
        path = self.file(2)
        expected = ['Zushabul ("new grain"), layer 6',
                    "Zoshabul (once Zushabul), layer 5",
                    "Soshabul (once Zoshabul), layer 4",
                    "Sosobul (once Soshabul), layer 3",
                    'Nafetenk ("shut tower"), layer 2',
                    "Nafethenk (once Nafetenk), layer 1"]
        text = self.run_main("chronicle", path)
        listed = self.run_main("names", path)
        for heading in expected:
            self.assertIn("\n" + heading + ". Founded ", text)
            self.assertIn("\n" + heading + "\n", listed)
        soshabul = " ".join(text.split("Soshabul (once")[1].split())
        self.assertIn("They spoke a cousin of the old city's tongue. ",
                      soshabul)
        self.assertIn(" z became s. k became kh. It kept the old city's "
                      "name, as they now said it. ", soshabul)
        why = self.run_main("why", path, "city/12/name", "--depth", "1")
        for part in ("Zoshabul", "z became s.", "k became kh.",
                     "city/12/named-for = kept"):
            self.assertIn(part, why)
        self.assertIn("Kin: Zoshabul.\nChanges: z-to-s, k-to-kh.\n", listed)
        # What layer 6 is read by: the words for grain and new, joined.
        block = listed.split('Zushabul ("new grain")')[1].split("\n\n")[0]
        self.assertIn("grain zush,", " ".join(block.split()))

    def test_a_tongue_under_a_tongue(self):
        path = self.file(99)
        expected = ['Ranadur ("goat"), layer 10',
                    'Rikodur ("well"), layer 9',
                    'Ribalshud ("silver boat"), layer 8',
                    "Revarzud (once Ribalshud), layer 7"]
        text = self.run_main("chronicle", path)
        listed = self.run_main("names", path)
        for heading in expected:
            self.assertIn("\n" + heading + ". Founded ", text)
            self.assertIn("\n" + heading + "\n", listed)
        last = " ".join(text.split("Revarzud (once")[1].split())
        why = " ".join(self.run_main("why", path, "city/9/name", "--depth",
                                     "1").split())
        for shown in (last, why):
            self.assertIn("They said v for the b in it and r for the l and z for "
                          "the sh, which came easier to them.", shown)
        self.assertIn("They spoke the tongue of the villages round about, "
                      "which the old city had never made its own.", last)
        self.assertIn("Tongue: sands, country. Kin: Rikodur.", listed)

    def test_two_sounds_swapped_are_told_in_one_sentence(self):
        self.assertEqual(names.of_carrying(names.Carried(
            split("Pirtuna"), [("b", "p"), ("d", "t")], "new")),
            ["They said p for the b in it and t for the d, which came easier "
             "to them.", "They added their word for 'new'."])

    def test_a_sound_that_fell_away_is_not_told_as_swapped(self):
        for swaps, told in (
                ([("y", "")], "left out the y in it"),
                ([("w", ""), ("y", "")], "left out the w in it and the y"),
                ([("y", ""), ("z", "d")],
                 "said d for the z in it and left out the y")):
            self.assertEqual(
                names.of_carrying(names.Carried(split("Logudeg"), swaps)),
                ["They %s, which came easier to them." % told])

    def test_why_shows_the_facts_and_no_word(self):
        history = helpers.history(CONTENT, 1)
        state = state_of(history, CONTENT)
        folder = helpers.Folder(self)
        path = folder.file("h.json")
        self.run_main("gen", "1", "--out", path)
        self.assertEqual(rawfile.load(path).records, history.records)
        for n in range(1, 16):
            text = self.run_main("why", path, "city/%d/name" % n, "--odds")
            shown = {word.strip('".,()').lower() for word in text.split()}
            tongue = tongue_of(state, "city/%d/tongue" % n)
            shown -= english() | {state.value("city/%d/name" % m).lower()
                                  for m in range(1, 16)}
            for sense in CONTENT.words.core:
                self.assertNotIn("".join(tongue.word(sense)), shown)
            self.assertIn("city/%d/named-for = " % n, text)
            if gloss(state, n):
                self.assertIn('It meant "%s".' % names.meaning(state, n),
                              text)
                self.assertIn("city/%d/epithet = " % n, text)
            else:
                self.assertIn("city/%d/name = " % (n - 1), text)

    def test_what_names_prints(self):
        path = self.file(2)
        listed = self.run_main("names", path).split("\n\n")
        blind = self.run_main("names", path, "--blind").split("\n")
        self.assertEqual((len(listed), len(blind)), (15, 16))
        for city, line_ in zip(listed, blind):
            city = " ".join(city.split())
            some = line_.split(", ")
            self.assertTrue(city.startswith(some[0] + " ("), some[0])
            self.assertTrue(all(well_formed(name) for name in some), some)
            self.assertLessEqual(10, len(some))
            self.assertLessEqual(len(some), 13)
            for name in some[1:]:
                self.assertIn(name, city)
            words = city.split("Words: ")[1].split(".")[0].split(", ")
            self.assertEqual([word.split()[0] for word in words],
                             CONTENT.words.core[:24])
        every = [name for line_ in blind for name in line_.split(", ")]
        self.assertEqual(len(set(every)), len(every))

    def test_a_name_is_told_by_its_facts(self):
        """'why' and the chronicle give the facts behind a name, the same for
        any name, and no word of the tongue: those are for 'names'."""
        for seed in range(6):
            offered = candidates(state_of(generate(seed, CONTENT, 1),
                                          CONTENT), 1)
            plain = generate(seed, CONTENT, forced={
                "city/1/name": spell(offered[0][0])})
            other = generate(seed, CONTENT, forced={"city/1/name": "Omrel"})
            self.assertEqual(other.set, [])
            self.assertEqual(check(other, [], CONTENT).open, [])
            texts = []
            for history in (plain, other):
                state = state_of(history, CONTENT)
                name = state.value("city/1/name")
                folder = helpers.Folder(self)
                path = folder.file("h.json")
                with open(path, "wb") as f:
                    f.write(rawfile.write(history))
                shown = [self.run_main(*command) for command in (
                    ["why", path, "city/1/name", "--odds"],
                    ["why", path, "city/1"],
                    ["chronicle", path], ["names", path])]
                shown[2] = shown[2].split("\n\n\n")[0]
                shown[3] = shown[3].split("\n\n")[0].split("\nMen:")[0]
                tongue = tongue_of(state, "city/1/tongue")
                heard = " ".join(shown[:3]).replace(name, "").lower()
                heard = heard.replace('"', " ").replace(",", " ")
                for sense in CONTENT.words.core + CONTENT.words.more:
                    self.assertNotIn("".join(tongue.word(sense)),
                                     set(heard.split()) - english())
                texts.append([" ".join(s.replace(name, "NAME").split())
                              for s in shown])
            self.assertEqual(*texts)

    def test_the_chronicle_says_nothing_false_of_an_epithet(self):
        """One that would not go into the name is not said to be in it."""
        left_out = 0
        for seed in range(20):
            history = helpers.history(CONTENT, seed)
            state, shown = state_of(history, CONTENT), self.chronicle_of(
                history)
            for n in range(1, 16):
                city = facts(state, n)
                if city.get("epithet", "none") == "none":
                    continue
                inside = city["epithet"] in gloss(state, n)[1:]
                left_out += not inside
                self.assertEqual("The name called it %s." % city["epithet"]
                                 in shown[n - 1], inside)
                self.assertEqual("People called it %s, though its name did "
                                 "not say so." % city["epithet"]
                                 in shown[n - 1], not inside)
        self.assertGreater(left_out, 0)

    @staticmethod
    def chronicle_of(history):
        return [" ".join(text.split()) for text in chronicle(
            history, CONTENT).split("\n\n\n")]

    def test_a_name_set_where_the_old_one_was_kept(self):
        """Then nobody says that this is what became of the old one."""
        n, state = next(
            (n, state) for seed in range(60) for state, n, city, _
            in helpers.neighbours(state_of(helpers.history(
                CONTENT, seed), CONTENT)) if city["named-for"] == "kept")
        history = generate(state.seed, CONTENT, forced={
            "city/%d/name" % n: "Omrel", "city/%d/named-for" % n: "kept"})
        self.assertEqual(check(history, [], CONTENT).open, [])
        text = self.chronicle_of(history)[n - 1]
        self.assertTrue(text.startswith("Omrel, layer %d." % (16 - n)))
        self.assertNotIn("It kept the old city's name", text)

    def test_other_content_has_no_names_to_list(self):
        folder = helpers.Folder(self)
        path = folder.file("h.json")
        history = helpers.two_cities()
        with open(path, "wb") as f:
            f.write(rawfile.write(history))
        data = helpers.os.path.join(helpers.DATA, "two-cities")
        code, _, err = helpers.run_main("names", path, "--data", data)
        self.assertEqual(code, 2)
        self.assertIn("no tongues", err)


if __name__ == "__main__":
    unittest.main()
