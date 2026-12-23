"""The tasks for readers: that the answers are right, and not in the text."""
import re
import unittest

from histgen.model import MAX_CITIES
from histgen.names import RULER, state_of
from histgen.tests import helpers, readers, time_marks

FIRST = 40              # any seeds will do here
FALLS = {"flood", "fire", "famine", "invasion", "plague"}


class Tasks(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.content = helpers.real_content()

    def facts(self, seed, layer):
        state = state_of(helpers.history(self.content, seed), self.content)
        return helpers.city_facts(state, MAX_CITIES + 1 - int(layer))

    def shows(self, text, facts):
        """Whether the text is about the city with these facts, by the lines
        for its age and its ruler."""
        for name in ("metal", "stood"):
            option = self.content.trait("city", name).option_for(facts[name])
            if option.seen not in text:
                return False
        return RULER not in facts or facts[RULER] + "." in text

    def no_answers(self, text):
        self.assertNotRegex(text, r"\bBC\b|layer \d|seed")

    def test_order(self):
        shown, keys = readers.order(self.content, FIRST)
        self.assertEqual((len(shown), len(keys)), (1 + 3 * 12, 12))
        letters = set()
        for n, key in enumerate(keys, 1):
            pair, letter, seed, one, two = re.fullmatch(
                r"Pair (\d+): (.) \(seed (\d+), layers (\d+) and (\d+)\)",
                key).groups()
            self.assertEqual(int(pair), n)
            self.assertTrue(3 <= abs(int(one) - int(two)) <= 6)
            self.assertLessEqual(max(int(one), int(two)), 13)
            self.assertEqual(letter, "A" if int(one) > int(two) else "B")
            letters.add(letter)
            for text, layer in zip(shown[3 * n - 1:3 * n + 1], (one, two)):
                self.assertTrue(self.shows(text, self.facts(int(seed),
                                                            layer)))
                self.no_answers(text)
        self.assertEqual(letters, {"A", "B"})

    def test_warning(self):
        shown, keys = readers.warning(self.content, FIRST)
        self.assertEqual((len(shown), len(keys)), (1 + 2 * 8, 8))
        lessons = [o.seen for o in self.content.trait("city",
                                                      "lesson").options]
        for n, key in enumerate(keys, 1):
            fall, deed, seed, layer = re.fullmatch(
                r"City \d+: (\w+); the ruler's deed: ([\w-]+) "
                r"\(seed (\d+), layer (\d+)\)", key).groups()
            facts = self.facts(int(seed), layer)
            text = shown[2 * n]
            self.assertTrue(self.shows(text, facts))
            self.assertEqual(facts[time_marks.DEED], deed)
            deeds = self.content.trait("king", "deed")
            lines = [deeds.option_for(deed).seen] + [
                clause.seen for clause in deeds.clauses
                if clause.option == deed and clause.seen]
            self.assertTrue(any(line in text for line in lines), text)
            self.assertIn(fall, FALLS)
            self.assertEqual(self.facts(int(seed), int(layer) + 1)[
                "fall/kind"], fall)
            for line in lessons:
                self.assertNotIn(line, text)
            self.no_answers(text)

    def test_surprise(self):
        shown, keys = readers.surprise(self.content, FIRST)
        self.assertEqual(len(shown), 1 + 3 * (1 + 2 * 13))
        for text in shown[1:]:
            self.no_answers(text)
        self.assertEqual(sum(key.startswith("Mound") for key in keys), 3)
        worse = [key for key in keys if "has worse" in key]
        self.assertGreater(len(worse), 0)
        # Whether a city writes is a root, and may be chance.
        self.assertEqual([key for key in worse if key.endswith("no reason")
                          and "worse writing" not in key], [])

    def test_the_files(self):
        folder = helpers.Folder(self)
        readers.main(["order", str(FIRST), "--out", folder.file("out"),
                      "--keys", folder.file("keys")])
        out, keys = folder.read("out"), folder.read("keys")
        self.assertEqual(out.count("## Pair"), 12)
        self.assertEqual(keys.count("Pair"), 12)
        self.assertNotIn("seed", out)
        self.assertLessEqual(max(map(len, out.split("\n"))), 79)


if __name__ == "__main__":
    unittest.main()
