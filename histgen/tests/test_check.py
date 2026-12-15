"""The checker: every field of every kind of record damaged in turn, then one
fault for each thing it promises to look at."""
import copy
import unittest

from histgen import content as content_module
from histgen.check import check, record_faults
from histgen.generate import generate
from histgen.model import MAX_RECORDS, History, Record
from histgen.tests import helpers


class Checking(unittest.TestCase):
    def setUp(self):
        self.content = helpers.two_content()
        self.history = helpers.two_cities(self.content)

    def faults(self, history=None):
        return check(history or self.history, [], self.content).open

    def record(self, key, history=None):
        return [r for r in (history or self.history).records
                if r.key == key][0]

    def damaged(self, key, **changes):
        """Faults after changing fields of one record."""
        history = copy.deepcopy(self.history)
        for name, value in changes.items():
            self.assertNotEqual(getattr(self.record(key, history), name),
                                value)
            setattr(self.record(key, history), name, value)
        return self.faults(history)


class EveryField(Checking):
    KEYS = {"fixed thing": "city/3/fall", "fixed": "city/3/fell",
            "roll": "city/3/livelihood", "derived": "city/3/money",
            "derived root": "city/3/ruler", "number": "city/3/stood"}
    # Each is wrong, though of the right type, for all of the records above.
    CHANGES = [
        ("key", "city/3/nonsense"), ("key", "city/2/burial"),
        ("key", "x/city/3/burial"), ("key", "city/3/god/1"), ("key", ""),
        ("city", 2), ("city", 0), ("city", -3), ("city", 99),
        ("what", "idea"), ("of", ""), ("of", "city/2"), ("of", "city/3/god/1"),
        ("trait", "burial"), ("trait", ""),
        ("value", "nonsense"), ("value", "x" * 80), ("value", "a\nb"),
        ("how", "guessed"), ("how", "anomaly"),
        ("won", -1), ("won", 1000), ("total", 1000), ("total", -1),
        ("why", ["nonsense city/3/water"]), ("why", ["canal-rota"]),
        ("why", ["canal-rota city/4/water"]),
        ("why", ["canal-rota city/2/water"]),
        ("expected", "barley"), ("against", ["canal-rota city/3/water"]),
        ("sealed", 1), ("sealed", 2)]

    def test_every_field(self):
        for what, key in self.KEYS.items():
            for name, value in self.CHANGES:
                faults = check(self.changed(key, name, value), [],
                               self.content)
                self.assertTrue(faults.open or faults.sealed,
                                (what, name, value))

    def changed(self, key, name, value):
        history = copy.deepcopy(self.history)
        setattr(self.record(key, history), name, value)
        return history

    def test_what(self):
        for key in self.KEYS.values():
            other = {"thing": "fact", "fact": "thing"}
            self.assertTrue(self.damaged(
                key, what=other[self.record(key).what]))

    def test_how(self):
        for key, how in (("city/3/fall", "roll"), ("city/3/fell", "derived"),
                         ("city/3/livelihood", "derived"),
                         ("city/3/livelihood", "fixed"),
                         ("city/3/money", "roll"), ("city/3/ruler", "roll"),
                         ("city/3/money", "fixed")):
            self.assertTrue(self.damaged(key, how=how), (key, how))

    def test_weights_off_by_one(self):
        for key in ("city/3/livelihood", "city/3/money", "city/3/stood"):
            record = self.record(key)
            for step in (1, -1):
                self.assertEqual(
                    self.damaged(key, won=record.won + step),
                    [(key, "'won' is not what the content files give")])
                self.assertEqual(
                    self.damaged(key, total=record.total + step),
                    [(key, "'total' is not what the content files give")])

    def test_reasons(self):
        key = "city/3/money"
        both = self.record(key).why
        self.assertEqual(len(both), 2)
        for wrong in (both[:1], both[1:], both[::-1], both + both[:1], []):
            self.assertTrue(self.damaged(key, why=wrong), wrong)

    def test_a_possible_value_that_had_no_chance(self):
        """City 3 has no flocks, though nothing in the record shows it."""
        self.assertEqual(
            self.damaged("city/3/money", value="wool",
                         why=["shearing-day city/3/livelihood"]),
            [("city/3/money", "its value had no chance")])

    def test_fixed_facts_are_worked_out_again(self):
        self.assertTrue(self.damaged("city/3/fell", value="-2907"))
        self.assertTrue(self.damaged("city/3/founded", value="-3030"))


class HandMade(Checking):
    """A record of each 'how' has a form that the checker accepts."""

    def earlier(self, stop):
        found = {}
        for record in self.history.records:
            if record.key == stop:
                break
            found[record.key] = record
        return found

    ANOMALY = dict(key="city/3/guards", city=3, what="fact", of="city/3",
                   trait="guards", value="hired", how="anomaly", won=6,
                   total=6, why=["no-cousins city/3/ruler city/3/openness"],
                   expected="porters", against=["porters-keys city/3/ruler"])

    def test_accepted(self):
        for record in (
                Record(key="city/3/fall", city=3, what="thing", of="city/3",
                       trait="fall", how="fixed"),
                Record(key="city/3/founded", city=3, what="fact", of="city/3",
                       trait="founded", value="-3031", how="fixed"),
                Record(key="city/3/death", city=3, what="fact", of="city/3",
                       trait="death", value="feared", how="roll", won=4,
                       total=11),
                Record(key="city/3/walls", city=3, what="fact", of="city/3",
                       trait="walls", value="mudbrick", how="derived",
                       won=12, total=19, why=["canal-clay city/3/water"]),
                Record(**self.ANOMALY)):
            self.assertEqual(record_faults(record, self.content,
                                           self.earlier(record.key)), [])

    def test_anomaly_fields(self):
        for name, value in (("expected", ""), ("expected", "nobody"),
                            ("against", []), ("why", []), ("how", "derived"),
                            ("against", ["gate-contract city/3/arms"]),
                            ("against", ["porters-keys city/4/ruler"]),
                            ("won", 7)):
            record = Record(**dict(self.ANOMALY, **{name: value}))
            self.assertTrue(record_faults(record, self.content,
                                          self.earlier(record.key)), name)


class EachPromise(Checking):
    def test_undamaged(self):
        self.assertEqual(self.faults(), [])

    def test_missing_records(self):
        for key in ("city/3/death", "city/3/burial", "city/4/fell",
                    "city/4/fall", "city/2"):
            history = copy.deepcopy(self.history)
            history.records.remove(self.record(key, history))
            self.assertTrue(self.faults(history), key)

    def test_a_record_with_no_place(self):
        """City 4 writes nothing, so it can have no archive."""
        history = copy.deepcopy(self.history)
        extra = copy.deepcopy(self.record("city/3/archive"))
        extra.key, extra.of, extra.city = "city/4/archive", "city/4", 4
        extra.why = ["ration-lists city/4/ruler"]
        at = history.records.index(self.record("city/4/guards", history))
        history.records.insert(at + 1, extra)
        self.assertEqual(self.faults(history), [
            ("city/4/archive", "nothing calls for it in this city")])

    def test_a_key_used_twice(self):
        history = copy.deepcopy(self.history)
        history.records.append(copy.deepcopy(history.records[-1]))
        self.assertIn((history.records[-1].key, "the key is used twice"),
                      self.faults(history))

    def test_order(self):
        history = copy.deepcopy(self.history)
        at = history.records.index(self.record("city/3/death", history))
        records = history.records
        records[at], records[at + 1] = records[at + 1], records[at]
        self.assertEqual(self.faults(history),
                         [("city/3/writing", "it is out of order")])

    def test_header(self):
        for name, value in (("cities", 3), ("cities", 5), ("cities", 0),
                            ("cities", 16)):
            history = copy.deepcopy(self.history)
            setattr(history, name, value)
            self.assertTrue(self.faults(history), (name, value))

    def test_set(self):
        """It may name only what was chosen, with what came of it."""
        for wrong in (["city/3/water=river"], ["city/3/nonsense=1"],
                      ["city/3/water=canal"] * 2, ["nonsense=no"], ["=no"],
                      ["city/99/god/7=no"], ["city/3=yes"], ["city/3"], [""],
                      ["city/3/founded=-3031"], ["city/4/archive=no"],
                      ["city/3/god/1=yes"], ["city/3/stood=long"]):
            self.history.set = wrong
            self.assertEqual(self.faults(), [
                ("header", "'set' does not match the records")], wrong)
        self.history.set = ["city/3/water=canal", "city/3/stood=123"]
        self.assertEqual(self.faults(), [])

    def test_set_for_things(self):
        folder = helpers.Folder(self, helpers.DATA + "/two-cities")
        folder.write("z.txt", "thing:oath:city\nsingle:yes\nno:3\n"
                     "clause:oath:yes:9\nif:water:=:canal\ntext:These words "
                     "are only here to fill the line.\n")
        content = folder.load()
        values = helpers.chosen_values("two-cities")
        values.update({"city/1/oath": "yes", "city/2/oath": "no",
                       "city/3/oath": "no", "city/4/oath": "no"})
        history = generate(1, content, 4, values)
        history.set = ["city/1/oath=yes", "city/4/oath=no"]
        self.assertEqual(check(history, [], content).open, [])
        for wrong in ("city/1/oath=no", "city/4/oath=yes", "city/5/oath=no"):
            history.set = [wrong]
            self.assertTrue(check(history, [], content).open, wrong)

    def test_a_reason_whose_condition_is_not_true(self):
        """The clause and the key both exist, but city 4 has no canals."""
        self.assertTrue(self.damaged(
            "city/4/walls", value="mudbrick", won=12,
            why=["canal-clay city/4/water"]))

    def test_references(self):
        content, history = helpers.later_content(), helpers.later_history()
        earlier = {r.key: r for r in history.records}
        item = copy.deepcopy(earlier["city/7/reuse/1/item"])
        self.assertEqual(record_faults(item, content, earlier), [])
        for wrong in ("city/4/object/2", "city/4/god/1",
                      "city/4/object/1/form"):
            item.value = wrong
            self.assertTrue(record_faults(item, content, earlier), wrong)

    def test_limits(self):
        empty = History(1, "", "", 1, [], 1, [])
        empty.records = [Record("world", 0, "thing", "world", "fixed")
                         ] * (MAX_RECORDS + 1)
        report = check(empty, [], self.content)
        self.assertIn(("file", "it has more than 16384 records"), report.open)
        self.assertIn(("city/0", "it has 16385 records"), report.warnings)

    def test_number_of_a_repeated_fact(self):
        history = helpers.later_history()
        content = helpers.later_content()
        earlier = {r.key: r for r in history.records}
        record = copy.deepcopy(earlier["city/4/god/1/keeps/3"])
        self.assertEqual(record_faults(record, content, earlier), [])
        record.key = "city/4/god/1/keeps/4"
        self.assertTrue(record_faults(record, content, earlier))


class WholeHistory(unittest.TestCase):
    def test_damage_anywhere_is_found(self):
        """Take each record out of a real history in turn."""
        content = content_module.load(helpers.REAL)
        history = generate(4, content, 2)
        self.assertEqual(check(history, [], content).open, [])
        for i in range(len(history.records)):
            less = copy.copy(history)
            less.records = history.records[:i] + history.records[i + 1:]
            self.assertTrue(check(less, [], content).open,
                            history.records[i].key)


if __name__ == "__main__":
    unittest.main()
