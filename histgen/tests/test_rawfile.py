"""The raw file: its exact form, and the two hashes."""
import json
import os
import subprocess
import sys
import unittest
from collections import Counter

from histgen import content as content_module
from histgen import rawfile
from histgen.content import Outside
from histgen.generate import Sources, generate
from histgen.model import CODE, HistoryError, Record
from histgen.rng import _fnv1a
from histgen.tests import helpers


class RawFile(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.content = content_module.load(helpers.REAL)
        cls.history = generate(8841, cls.content)
        cls.data = rawfile.write(cls.history)

    def save(self, data):
        path = helpers.Folder(self).file("h.json")
        with open(path, "wb") as f:
            f.write(data)
        return path

    def test_form(self):
        lines = self.data.decode("utf-8").split("\n")
        self.assertEqual(lines[0], (
            '{"format":"reborn-city-history","version":1,"code":%d,'
            '"rules":"%s","texts":"%s","seed":"8841","set":[],'
            '"cities":15,"records":['
            % (CODE, self.content.rules, self.content.texts)))
        self.assertRegex(self.content.rules, r"^[0-9a-f]{16}$")
        self.assertEqual(
            lines[1], '{"key":"world","city":0,"what":"thing",'
            '"trait":"world","how":"fixed"},')
        self.assertEqual(lines[-2:], ["]}", ""])
        self.assertEqual(len(lines), len(self.history.records) + 3)
        self.assertNotIn(b"\r", self.data)

    def test_json_reads_it(self):
        raw = json.loads(self.data)
        self.assertEqual(raw["seed"], "8841")
        self.assertEqual(len(raw["records"]), len(self.history.records))
        for item, record in zip(raw["records"], self.history.records):
            self.assertEqual(Record(**item), record)

    def test_lines_are_short_enough_for_c(self):
        for line in self.data.split(b"\n"):
            self.assertLess(len(line), 2048)

    def test_load_then_write(self):
        history, faults = rawfile.load_all(self.save(self.data))
        self.assertEqual(faults, [])
        self.assertEqual(rawfile.write(history), self.data)

    def test_escapes(self):
        record = Record("city/1/name", 1, "fact", "name", "roll", "city/1",
                        'a"b\\c/é', 1, 1)
        line = rawfile.write_record(record)
        self.assertIn('"value":"a\\"b\\\\c/é"', line)
        self.assertEqual(json.loads(line)["value"], 'a"b\\c/é')

    def test_same_bytes_in_another_process(self):
        folder = helpers.Folder(self)
        results = []
        for number in ("0", "77"):
            out = folder.file("h%s.json" % number)
            subprocess.run(
                [sys.executable, "-m", "histgen", "gen", "8841", "--out", out,
                 "--set", "city/3/water=marsh"], cwd=helpers.ROOT, check=True,
                stdout=subprocess.DEVNULL,
                env=dict(os.environ, PYTHONHASHSEED=number))
            with open(out, "rb") as f:
                results.append(f.read())
        self.assertEqual(results[0], results[1])
        self.assertIn(b'"set":["city/3/water=marsh"]', results[0])

    def test_changing_a_sentence_warns_and_a_weight_refuses(self):
        folder = helpers.Folder(self, copy_of=helpers.REAL)
        text = folder.read("20-roots.txt")
        folder.write("20-roots.txt", text.replace("It wrote on clay.",
                                                  "It wrote upon clay."))
        changed = folder.load()
        self.assertEqual(changed.rules, self.content.rules)
        self.assertNotEqual(changed.texts, self.content.texts)
        self.assertEqual(rawfile.compare_content(self.history, self.content),
                         "")
        self.assertIn("sentences",
                      rawfile.compare_content(self.history, changed))
        folder.write("20-roots.txt", text.replace("option:river:4",
                                                  "option:river:5"))
        with self.assertRaisesRegex(HistoryError, "other content"):
            rawfile.compare_content(self.history, folder.load())

    def test_a_sentence_cannot_move_to_another_option(self):
        folder = helpers.Folder(self, copy_of=helpers.REAL)
        text = folder.read("30-derived.txt")
        line = "text:It was built of mudbrick.\n"
        stone = "option:stone:2\ntext:It was built of stone.\n"
        self.assertIn(line + stone, text)
        found = []
        for new in ("%soption:stone:2\n", "option:stone:2\n%s"):
            folder.write("30-derived.txt", text.replace(line + stone,
                                                        new % line))
            found.append(folder.load())
        self.assertEqual(found[0].rules, found[1].rules)
        self.assertNotEqual(found[0].texts, found[1].texts)

    def test_hashes_cover_the_lines_they_should(self):
        """The whole rule, spelled out on the smallest content there is."""
        folder = helpers.Folder(self)
        folder.write("a.txt", "# Not this\n\nthing:world:-\nfixed:yes\n"
                     "thing:city:world\nfixed:yes\ntrait:water:city:sym\n"
                     "root:yes\nseen:look:Wells.\nseen:play:Jars.\nminor:yes\n"
                     "option:wells:1\nseen:look:Ropes.\ntext:It had wells.\n"
                     "same:look:Older ropes.\n"
                     "trait:heart:city:sym\nroot:yes\nseen:look:Streets.\n"
                     "seen:play:Crowds.\noption:well:1\nruin:A ring.\n"
                     "inside:In it,\n"
                     "seen:look:Jars.\n")
        content = folder.load()
        self.assertEqual(content.rules, "%016x" % _fnv1a(
            b"thing:world:-\nfixed:yes\nthing:city:world\nfixed:yes\n"
            b"trait:water:city:sym\nroot:yes\nminor:yes\noption:wells:1\n"
            b"trait:heart:city:sym\nroot:yes\noption:well:1\n"))
        self.assertEqual(content.texts, "%016x" % _fnv1a(
            b"water:seen:look:Wells.\nwater:seen:play:Jars.\n"
            b"water/wells:seen:look:Ropes.\nwells:text:It had wells.\n"
            b"water/wells:same:look:Older ropes.\n"
            b"heart:seen:look:Streets.\nheart:seen:play:Crowds.\n"
            b"heart/well:ruin:A ring.\nheart/well:inside:In it,\n"
            b"heart/well:seen:look:Jars.\n"))

    def test_another_generator_is_refused(self):
        other = self.data.replace(b'"code":%d,' % CODE, b'"code":%d,'
                                  % (CODE + 1))
        self.assertNotEqual(other, self.data)
        history = rawfile.load(self.save(other))
        with self.assertRaisesRegex(HistoryError, "another version"):
            rawfile.compare_content(history, self.content)

    # What CODE 4 makes of tests/data/frozen, a copy of the content files that
    # is never edited, so that only a change to the code can alter this. (Twice
    # it was: 'seen' lines, which decide nothing, when three became the rule,
    # and the years, when CODE 4 changed what they are worked out from.)
    MADE_BY = (4, ["edcfc0ee265d2174", "a6771fc2926e1aad",
                   "5789c9f30250b709"])

    def test_output_changes_only_with_the_code_number(self):
        content = content_module.load(os.path.join(helpers.DATA, "frozen"))
        made = ["%016x" % _fnv1a("\n".join(helpers.lines(
            generate(seed, content))).encode("utf-8")) for seed in (1, 2, 3)]
        self.assertTrue(
            (CODE, made) == self.MADE_BY,
            "The same seed and content now give other histories, or CODE was "
            "raised. If you meant it, raise CODE in histgen/model.py by one "
            "and set MADE_BY to %r" % ((CODE, made),))

    # The same for tests/data/frozen-kinds, which has what that lacks: things
    # that may be absent, repeated facts and references.
    KINDS_MADE_BY = (4, ["638f65459d580105", "b4fffffda19c964c",
                         "c30876a3c4e6a801"])

    def test_output_of_the_other_kinds_changes_only_with_it(self):
        content = content_module.load(
            os.path.join(helpers.DATA, "frozen-kinds"),
            Outside(listed=(("reuse", "item"),)))
        sources = Sources(
            slots={"object": lambda state, parent: [(1, {}), (2, {}),
                                                    (5, {})]},
            options={("reuse", "item"): lambda state, asking: [
                (r.key, 2) for r in state.records
                if r.trait == "object" and r.city < asking.city]})
        histories = [generate(seed, content, sources=sources)
                     for seed in (1, 2, 3)]
        # All three kinds occur, and a thing that was decided against.
        keys = [r.key for history in histories for r in history.records]
        for part in ("crafts/2", "reuse/item", "reuse/shape"):
            self.assertTrue(any(k.endswith(part) for k in keys), part)
        objects = [r for history in histories for r in history.records
                   if r.trait == "object"]
        self.assertTrue(0 < len(objects) < 3 * 15 * 3)
        made = ["%016x" % _fnv1a("\n".join(helpers.lines(h)).encode("utf-8"))
                for h in histories]
        self.assertTrue((CODE, made) == self.KINDS_MADE_BY,
                        "As above: raise CODE and set KINDS_MADE_BY to %r"
                        % ((CODE, made),))

    # And for tests/data/frozen-odd: loud roots and anomalies.
    ODD_MADE_BY = (4, ["12f5b9773c9856d7", "06314a02862b6164",
                       "67079ccf2097c3ce"])

    def test_output_of_loud_and_odd_changes_only_with_it(self):
        content = content_module.load(
            os.path.join(helpers.DATA, "frozen-odd"), Outside(listed=()))
        histories = [generate(seed, content, sources=Sources())
                     for seed in (1, 2, 3)]
        odd = Counter(r.why[0].split(" ")[0] for h in histories
                      for r in h.records if r.how == "anomaly")
        self.assertEqual(sum(odd.values()), 45)
        self.assertEqual(set(odd), set(content.oddities))
        made = ["%016x" % _fnv1a("\n".join(helpers.lines(h)).encode("utf-8"))
                for h in histories]
        self.assertTrue((CODE, made) == self.ODD_MADE_BY,
                        "As above: raise CODE and set ODD_MADE_BY to %r"
                        % ((CODE, made),))

    def test_comments_do_not_count(self):
        folder = helpers.Folder(self, copy_of=helpers.REAL)
        folder.write("20-roots.txt",
                     "# One more\n\n" + folder.read("20-roots.txt"))
        self.assertEqual(folder.load().rules, self.content.rules)

    def test_unreadable(self):
        good = self.data.decode("utf-8")
        for bad in ("", "{", "[]", "{}", good.replace("-history", ""),
                    good.replace('"version":1', '"version":2'),
                    good.replace('"code":%d,' % CODE, ''),
                    good.replace('"code":%d,' % CODE, '"code":"2",'),
                    good.replace('"seed":"8841"', '"seed":8841'),
                    good.replace('"seed":"8841"', '"seed":"08841"'),
                    good.replace('"seed":"8841"', '"seed":"%d"' % (1 << 64)),
                    good.replace('"cities":15', '"cities":"15"')):
            with self.assertRaises(HistoryError):
                rawfile.load_all(self.save(bad.encode("utf-8")))
        with self.assertRaises(HistoryError):
            rawfile.load_all("/nonexistent/h.json")

    def test_faults_of_form(self):
        good = self.data.decode("utf-8")
        first = '{"key":"world","city":0,'
        for bad in (first.replace("0", '"0"'), '{"key":"world",',
                    first + '"extra":1,', first + '"value":"",',
                    '{"city":0,"key":"world",', '{"key":"world", "city":0,',
                    first.replace("0", "false")):
            path = self.save(good.replace(first, bad).encode("utf-8"))
            self.assertTrue(rawfile.load_all(path)[1], bad)
            with self.assertRaisesRegex(HistoryError, "is damaged"):
                rawfile.load(path)


if __name__ == "__main__":
    unittest.main()
