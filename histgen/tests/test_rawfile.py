"""The raw file: its exact form, and the two hashes."""
import json
import os
import subprocess
import sys
import unittest

from histgen import content as content_module
from histgen import rawfile
from histgen.generate import generate
from histgen.model import HistoryError, Record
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
            '{"format":"reborn-city-history","version":1,"rules":"%s",'
            '"texts":"%s","seed":"8841","set":[],"cities":15,"records":['
            % (self.content.rules, self.content.texts)))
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

    def test_comments_do_not_count(self):
        folder = helpers.Folder(self, copy_of=helpers.REAL)
        folder.write("20-roots.txt",
                     "# One more\n\n" + folder.read("20-roots.txt"))
        self.assertEqual(folder.load().rules, self.content.rules)

    def test_unreadable(self):
        good = self.data.decode("utf-8")
        for bad in ("", "{", "[]", "{}", good.replace("-history", ""),
                    good.replace('"version":1', '"version":2'),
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
