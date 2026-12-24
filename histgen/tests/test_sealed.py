"""Sealed records leave no trace in what the owner may see.

The records here are dummies and mean nothing. Nothing that a test prints may
show a sealed text, so compare those with assertTrue(a == b).
"""
import ast
import base64
import contextlib
import io
import os
import unittest

from histgen import content as content_module
from histgen import rawfile
from histgen.__main__ import main
from histgen.chronicle import chronicle
from histgen.generate import generate
from histgen.model import HistoryError, Record
from histgen.tests import helpers
from histgen.why import why

DUMMY = """\
trait:dummy:city:sym
minor:yes
seen:look:Nothing at all.
seen:play:Padding.
option:one:1
option:two:1
trait:link:city:ref:god
fixed:yes
trait:other:fall:sym
minor:yes
seen:look:Nothing here either.
seen:play:Padding.
option:one:1
option:two:1
"""


class Sealed(unittest.TestCase):
    def setUp(self):
        self.folder = helpers.Folder(self, copy_of=helpers.REAL)
        self.folder.write("sealed-dummy.b64",
                          base64.b64encode(DUMMY.encode()).decode())
        self.content = self.folder.load()
        self.history = generate(6, self.content, 3)
        self.plain = self.save("plain.json")

    def save(self, name, *extra):
        history = generate(6, self.content, 3)
        history.records += extra
        path = os.path.join(self.folder.path, name)
        with open(path, "wb") as f:
            f.write(rawfile.write(history))
        return path

    @staticmethod
    def dummy(key="x/city/2/dummy", **changes):
        fields = dict(key=key, city=2, what="fact", of="city/2",
                      trait="dummy", value="two", how="fixed", sealed=1)
        fields.update(changes)
        return Record(**fields)

    def run_main(self, *args):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = main(list(args) + ["--data", self.folder.path])
        return code, out.getvalue(), err.getvalue()

    def test_generation_makes_none(self):
        self.assertFalse(any(r.sealed for r in self.history.records))

    def test_a_good_one_passes_in_silence(self):
        path = self.save("more.json", self.dummy())
        self.assertEqual(self.run_main("check", path), (0, "", ""))
        self.assertEqual(self.run_main("check", path, "--sealed-detail"),
                         (0, "", ""))

    def test_one_may_belong_to_another(self):
        first = self.dummy("x/city/2/fall/other", of="city/2/fall",
                           trait="other")
        thing = Record(key="x/city/2/god/2", city=2, what="thing", of="city/2",
                       trait="god", how="fixed", sealed=1)
        fact = self.dummy("x/city/2/god/2/domain", of="x/city/2/god/2",
                          trait="domain", value="wind")
        path = self.save("more.json", first, thing, fact)
        self.assertEqual(self.run_main("check", path), (0, "", ""))

    def test_a_reference_may_name_any_earlier_thing(self):
        def check(value):
            link = self.dummy("x/city/2/link", trait="link", value=value)
            return self.run_main("check", self.save("more.json", link))
        for value in ("city/2/god/1", "city/2/fall"):
            self.assertEqual(check(value), (0, "", ""))
        for value in ("city/2/god/9", "city/2/water"):
            self.assertEqual(check(value)[0], 1)

    def test_same_output_with_and_without(self):
        path = self.save("more.json", self.dummy(), self.dummy(
            "x/city/2/fall/other", of="city/2/fall", trait="other"))
        with_, without = rawfile.load(path), rawfile.load(self.plain)
        self.assertTrue(with_ == without)
        self.assertEqual(chronicle(with_, self.content),
                         chronicle(without, self.content))
        for record in without.records:
            for odds in (False, True):
                self.assertEqual(
                    why(with_, self.content, record.key, odds=odds),
                    why(without, self.content, record.key, odds=odds))
        for command in (["chronicle", path], ["why", path, "city/2"]):
            plain = [self.plain if a == path else a for a in command]
            self.assertEqual(self.run_main(*command), self.run_main(*plain))

    def test_why_gives_nothing_away(self):
        path = self.save("more.json", self.dummy())
        real = self.run_main("why", path, "x/city/2/dummy")
        fake = self.run_main("why", self.plain, "x/city/2/dummy")
        other = self.run_main("why", path, "x/city/3/dummy")
        self.assertEqual(real, fake)
        self.assertEqual(real[0], 2)
        self.assertEqual(real[2].replace("city/2", "city/3"), other[2])

    def test_faults_are_only_counted(self):
        bad = {
            "key": self.dummy("x/city/2/dummy/1"),
            "length": self.dummy("x/city/2/" + "d" * 50),
            "city": self.dummy(city=1),
            "trait": self.dummy(trait="water"),
            "value": self.dummy(value="three"),
            "of": self.dummy(of="city/1"),
            "mark": self.dummy(sealed=0),
            "prefix": self.dummy("city/2/dummy"),
            "reason": self.dummy(why=["nothing city/2/water"], how="derived",
                                 won=1, total=1),
        }
        for what, record in bad.items():
            path = self.save("bad.json", record)
            code, out, err = self.run_main("check", path)
            self.assertTrue(code == 1, what)
            self.assertTrue(err == "", what)
            self.assertRegex(out, r"\Afaults in sealed records: [0-9]+\n\Z")
            code, out, _ = self.run_main("check", path, "--sealed-detail")
            self.assertTrue(code == 1 and record.key in out, what)

    def test_form_faults_are_only_counted(self):
        path = self.save("bad.json", self.dummy())
        with open(path, encoding="utf-8") as f:
            text = f.read()
        for old, new in (('"sealed":1', '"sealed":"unmistakable"'),
                         ('"value":"two"', '"unmistakable":1'),
                         ('"value":"two"', '"value":["unmistakable"]')):
            with open(path, "w", encoding="utf-8") as f:
                f.write(text.replace(old, new))
            code, out, err = self.run_main("check", path)
            self.assertTrue(code == 1)
            self.assertTrue(out.startswith("faults in sealed records: "))
            self.assertTrue("unmistakable" not in out + err)
            code, out, err = self.run_main("chronicle", path)
            self.assertTrue("unmistakable" not in out + err)

    def test_an_open_record_may_not_name_one(self):
        for field, value in (("of", "x/city/2/dummy"),
                             ("value", "x/city/2/dummy"),
                             ("why", ["salt x/city/2/dummy"]),
                             ("against", ["salt x/city/2/dummy"])):
            path = self.save("bad.json", self.dummy())
            history, _ = rawfile.load_all(path)
            for record in history.records:
                if record.key == "city/3/walls":
                    setattr(record, field, value)
            with open(path, "wb") as f:
                f.write(rawfile.write(history))
            code, out, err = self.run_main("check", path)
            self.assertTrue(code == 1, field)
            self.assertTrue("city/3/walls" in out, field)
            self.assertTrue("x/" not in out + err, field)

    def test_open_records_come_first(self):
        history = generate(6, self.content, 3)
        last = history.records[-1].key     # the record after the sealed one
        history.records.insert(-1, self.dummy())
        path = self.folder.file("bad.json")
        with open(path, "wb") as f:
            f.write(rawfile.write(history))
        code, out, _ = self.run_main("check", path)
        self.assertEqual((code, out), (1, "%s: it is out of order\n" % last))

    def test_gen_prints_only_the_path(self):
        out = self.folder.file("new.json")
        self.assertEqual(self.run_main("gen", "1", "--out", out),
                         (0, out + "\n", ""))

    def test_sealed_keys_cannot_be_set(self):
        out = self.folder.file("new.json")
        known = self.run_main("gen", "1", "--out", out, "--set",
                              "x/city/2/dummy=one")
        unknown = self.run_main("gen", "1", "--out", out, "--set",
                                "x/city/2/other=one")
        self.assertEqual(known[0], 2)
        self.assertEqual(known[2].replace("dummy", "other"), unknown[2])

    def test_content_of_the_repository_loads(self):
        content_module.load(helpers.REAL)

    def test_who_reads_sealed_records(self):
        """Only the command line's check may call load_all()."""
        users = []
        folder = os.path.dirname(helpers.REAL)
        for name in sorted(os.listdir(folder)):
            if not name.endswith(".py"):
                continue
            with open(os.path.join(folder, name), encoding="utf-8") as f:
                tree = ast.parse(f.read())
            for top in tree.body:
                for node in ast.walk(top):
                    called = getattr(node, "attr", getattr(node, "id", None))
                    if called == "load_all":
                        users.append((name, getattr(top, "name", None)))
        self.assertEqual(users, [("__main__.py", "_check"),
                                 ("rawfile.py", "load")])

    def test_damage_is_not_described(self):
        path = self.save("bad.json", self.dummy())
        with open(path, "ab") as f:
            f.write(b"unmistakable")
        with self.assertRaises(HistoryError) as caught:
            rawfile.load(path)
        self.assertNotIn("unmistakable", str(caught.exception))


if __name__ == "__main__":
    unittest.main()
