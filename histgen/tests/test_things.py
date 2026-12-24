"""Things that a city leaves and later cities find, on small made-up content:
the lines 'called', 'of' and 'part', the names bound for a find, Sources.apart,
and the walk over a find's facts."""
import unittest

from histgen import things
from histgen.content import ContentError
from histgen.generate import Sources, generate
from histgen.tests import helpers, walk
from histgen.tests.test_choose import HEAD, clause

# The walls are left to chance, which is all that these tests need of them.
THINGS = HEAD.replace("trait:walls:city:sym\n",
                      "trait:walls:city:sym\nchance:yes\n") + """\
thing:work:city
fixed:yes
single:yes
trait:what:work:sym
chance:yes
minor:yes
seen:look:What stands about.
seen:play:Padding.
option:slab:1
called:a slab of dark stone
part:one dark stone
text:It left a slab of dark stone.
option:jar:1
called:a sealed jar
part:one great jar
text:It left a sealed jar.
thing:find:city
no:5
""" + clause("came-up", "yes", 8, "last:absent") + clause(
    "still-there", "yes", 8, "last:present") + """\
trait:origin:find:ref:work
fixed:yes
trait:use:find:sym
minor:yes
seen:look:What is done with it.
seen:play:Padding.
option:set-up:0
text:They set it up.
of:jar:They stood it by the door.
option:hidden:0
text:They hid it.
of:slab:They laid it face down under a floor.
of:slab:They put it under the threshold.
option:broken:0
text:They broke it.
""" + clause("in-the-open", "set-up", 6, "old>what:=:slab") + clause(
    "out-of-sight", "hidden", 6, "walls:!=:reed") + clause(
    "after-hiding", "set-up", 9, "last>use:=:hidden") + clause(
    "for-the-pieces", "broken", 3, "arms:=:weak")

SOURCES = Sources(slots=dict(things.SLOTS),
                  fixed={("find", "origin"): things.FIXED[("find", "origin")]},
                  apart=things.APART)


class Lines(unittest.TestCase):
    def load(self, text):
        folder = helpers.Folder(self)
        folder.write("a.txt", text)
        return folder.load()

    def test_they_are_read(self):
        content = self.load(THINGS)
        what = content.trait("work", "what")
        self.assertEqual([(o.called, o.part) for o in what.options], [
            ("a slab of dark stone", "one dark stone"),
            ("a sealed jar", "one great jar")])
        use = content.trait("find", "use")
        self.assertEqual(use.option_for("hidden").of, {"slab": [
            "They laid it face down under a floor.",
            "They put it under the threshold."]})
        self.assertEqual(use.option_for("broken").of, {})

    def test_they_change_the_hash_of_the_texts(self):
        one = self.load(THINGS)
        other = self.load(THINGS.replace("part:one great jar",
                                         "part:two great jars"))
        self.assertEqual(one.rules, other.rules)
        self.assertNotEqual(one.texts, other.texts)

    def test_refused(self):
        for old, new, message in (
                ("called:a sealed jar\n",
                 "called:a sealed jar\ncalled:a pot\n",
                 "'called' is given twice"),
                ("part:one great jar\n", "part:one great jar\npart:a jar\n",
                 "'part' is given twice"),
                ("trait:use:find:sym\n", "trait:use:find:sym\nof:jar:Odd.\n",
                 "'of' belongs under an option"),
                ("of:jar:They stood", "of:Jar Pot:They stood",
                 "is not a name")):
            with self.assertRaises(ContentError) as caught:
                self.load(THINGS.replace(old, new, 1))
            self.assertIn(message, str(caught.exception))


class Finding(unittest.TestCase):
    def setUp(self):
        folder = helpers.Folder(self)
        folder.write("a.txt", THINGS)
        self.content = folder.load()

    def make(self, values, cities=4, seed=3, records=False):
        """A history in which every city has brick walls and a weak army, and
        leaves a slab, unless the values say otherwise."""
        forced = {}
        for n in range(1, cities + 1):
            forced.update({"city/%d/walls" % n: "brick",
                           "city/%d/arms" % n: "weak",
                           "city/%d/work/what" % n: "slab"})
        forced.update(values)
        history = generate(seed, self.content, cities, forced, SOURCES)
        if records:
            return history.records
        return {r.key: r.value for r in history.records}

    def test_what_was_found_and_from_where(self):
        """The last city's finds come first, if they are whole, and then its
        own work. A broken one is gone."""
        found = self.make({
            "city/2/find/1": "yes", "city/2/find/1/use": "hidden",
            "city/3/find/1": "yes", "city/3/find/1/use": "broken",
            "city/3/find/2": "yes", "city/3/find/2/use": "set-up",
            "city/4/find/1": "yes", "city/4/find/1/use": "set-up"})
        self.assertEqual(found["city/2/find/1/origin"], "city/1/work")
        self.assertEqual(found["city/3/find/1/origin"], "city/1/work")
        self.assertEqual(found["city/3/find/2/origin"], "city/2/work")
        self.assertEqual(found["city/4/find/1/origin"], "city/2/work")
        self.assertNotIn("city/4/find/3", found)

    def test_two_older_finds_are_carried_on(self):
        found = self.make({
            "city/2/find/1": "yes", "city/2/find/1/use": "hidden",
            "city/3/find/1": "yes", "city/3/find/1/use": "hidden",
            "city/3/find/2": "yes", "city/3/find/2/use": "set-up",
            "city/4/find/1": "yes", "city/4/find/2": "yes",
            "city/4/find/3": "yes"})
        self.assertEqual(found["city/4/find/1/origin"], "city/1/work")
        self.assertEqual(found["city/4/find/2/origin"], "city/2/work")
        self.assertEqual(found["city/4/find/3/origin"], "city/3/work")

    def test_the_names_bound_for_a_find(self):
        """'last' is what the city before did with it; for its own work there
        is nothing, so 'last:absent' holds."""
        why = {r.key: r.why for r in self.make({
            "city/2/find/1": "yes", "city/2/find/1/use": "hidden",
            "city/3/find/1": "yes", "city/3/find/1/use": "set-up",
            "city/3/find/2": "yes"}, 3, records=True)}
        self.assertEqual(why["city/3/find/1"][0],
                         "still-there city/2/find/1")
        self.assertEqual(why["city/3/find/1/use"][0].split(" ")[0],
                         "after-hiding")
        self.assertEqual(why["city/3/find/2"][0], "came-up city/3")

    def test_two_finds_are_not_put_to_the_same_use(self):
        """Unless nothing else is open: with weak arms, broken is open too."""
        for arms, open_ in (("strong", {"set-up"}),
                            ("weak", {"set-up", "broken"})):
            seen = set()
            for seed in range(40):
                found = self.make({
                    "city/3/arms": arms, "city/2/find/1": "yes",
                    "city/2/find/1/use": "set-up", "city/3/find/1": "yes",
                    "city/3/find/1/use": "hidden", "city/3/find/2": "yes"},
                    3, seed)
                seen.add(found["city/3/find/2/use"])
            # Hidden is taken by the first.
            self.assertEqual(seen, open_, arms)

    def test_the_same_use_when_nothing_else_is_open(self):
        """By reed walls with strong arms a slab can only be set up."""
        found = self.make({
            "city/3/arms": "strong", "city/3/walls": "reed",
            "city/2/find/1": "yes",
            "city/2/find/1/use": "hidden", "city/3/find/1": "yes",
            "city/3/find/1/use": "set-up", "city/3/find/2": "yes"}, 3)
        self.assertEqual(found["city/3/find/2/origin"], "city/2/work")
        self.assertEqual(found["city/3/find/2/use"], "set-up")


class Walking(unittest.TestCase):
    def test_the_walk_follows_old_and_last(self):
        """It reads the kind of the old thing and the last use, and tries
        'last' both bound and not: with nothing there, a thing that needs
        last:present can't be hidden or set up after hiding."""
        folder = helpers.Folder(self)
        folder.write("a.txt", THINGS)
        content = folder.load()
        use = content.trait("find", "use")
        read = [(far, kind, trait.name)
                for far, kind, trait in walk.facts_read(content, use)]
        self.assertEqual(read, [
            (True, "work", "what"), (False, "city", "walls"),
            (True, "find", "use"), (False, "city", "arms")])
        self.assertEqual(walk._bindings(content, use), [
            {"old": "city/1/work", "last": "city/1/find/1"}])
        found = walk.tally(content, use)
        # A jar, by reed walls, with strong arms, after anything but hiding.
        self.assertGreater(found.none, 0)
        self.assertEqual(found.example[:2], ("jar", "reed"))

    def test_a_bare_name_is_tried_unbound(self):
        text = THINGS + "trait:mood:find:sym\nminor:yes\nseen:look:Glum.\n" \
            "seen:play:Padding.\noption:glum:0\n" + clause(
                "seen-it-before", "glum", 5, "last:present")
        folder = helpers.Folder(self)
        folder.write("a.txt", text)
        content = folder.load()
        mood = content.trait("find", "mood")
        self.assertEqual(walk._bindings(content, mood), [
            {"old": "city/1/work", "last": "city/1/find/1"},
            {"old": "city/1/work", "last": ""}])
        found = walk.tally(content, mood)
        self.assertEqual((found.combinations, found.none), (2, 1))


if __name__ == "__main__":
    unittest.main()
