"""The walk over combinations: that its short cut loses nothing."""
import unittest

from histgen import content as content_module
from histgen.tests import helpers, walk
from histgen.tests.test_choose import HEAD, clause

SMALL = HEAD + clause("a", "brick", 4, "water:=:canal") + clause(
    "b", "brick", -9, "arms:=:weak", "water:=:canal") + clause(
    "c", "stone", 4, "water:=:wells")

CRAFTS = HEAD[:HEAD.index("trait:walls")] + (
    "trait:craft:city:sym\nrepeats:2:2\nminor:yes\n"
    "seen:look:Pots.\nseen:play:Padding.\n"
    "option:pots:2\noption:nets:2\noption:bricks:1\n"
    + clause("a", "pots", 4, "water:=:canal")
    + clause("b", "nets", 5, "arms:=:weak")
    + clause("c", "bricks", 6, "craft/1:=:nets"))


def outcome(draw):
    return None if draw is None else [
        (row.option.id, row.weight, [f.clause.id for f in row.fired])
        for row in draw.rows]


class ShortCut(unittest.TestCase):
    def compare(self, content, trait):
        """Each combination of the full walk must come out as the one that
        stands for it. Gives how many each walk tried, and the empty ones."""
        facts = walk.facts_read(content, trait)
        here = [f for f in facts if not f[0]]
        stands = {}
        for chosen in (here, facts):
            stands[len(chosen)] = [
                {value: alike[0] for alike in group for value in alike}
                for group in walk.groups(content, trait, chosen)]
        short = {(len(v), v): outcome(d) for v, d
                 in walk.draws(content, trait)}
        used, full, empty = set(), 0, []
        for values, draw in walk.draws(content, trait, whole=True):
            full += 1
            by = stands.get(len(values), stands[len(here)])
            key = (len(values), tuple(
                by[i][value] for i, value in enumerate(values[:len(by)]))
                + values[len(by):])
            self.assertEqual(outcome(draw), short[key], values)
            used.add(key)
            if draw is None:
                empty.append(values)
        self.assertEqual(used, set(short))
        return full, len(short), empty

    def small(self, text):
        folder = helpers.Folder(self)
        folder.write("a.txt", text)
        content = folder.load()
        return content, content.things["city"].traits[-1]

    def test_real_traits(self):
        content = content_module.load(helpers.REAL)
        for kind, name in (("city", "walls"), ("city", "guards"),
                           ("city", "archive"), ("god", "domain")):
            full, short, empty = self.compare(content,
                                              content.trait(kind, name))
            self.assertLessEqual(short, full)
            self.assertEqual(empty, [])

    def test_an_empty_draw_is_found(self):
        """Canals with a weak army leave nothing: 3 + 4 - 9."""
        self.assertEqual(self.compare(*self.small(SMALL))[2],
                         [("canal", "weak")])

    def test_it_is_shorter(self):
        text = SMALL.replace("option:weak:5\n", "option:weak:5\n"
                             "option:fair:5\noption:good:5\n")
        # Nothing tells fair, good and strong apart.
        self.assertEqual(self.compare(*self.small(text))[:2], (8, 4))

    def test_facts_compared_with_each_other_stay_whole(self):
        text = SMALL + clause("d", "reed", 4, "water:!=:@prev>water")
        full, short, _ = self.compare(*self.small(text))
        self.assertEqual((full, short), (4 + 8, 4 + 8))

    def test_a_missing_fact_is_tried(self):
        """Walls stand only by canals; a gate in their absence has nothing."""
        text = SMALL.replace("seen:look:Bricks.", "when:water:=:canal\n"
                             "seen:look:Bricks.").replace(":-9", ":-5")
        text += ("trait:gate:city:sym\nminor:yes\nseen:look:Posts.\n"
                 "seen:play:Padding.\noption:wide:1\n"
                 + clause("e", "wide", 4, "walls:!=:reed"))
        content, gate = self.small(text)
        self.assertEqual(self.compare(content, gate)[2],
                         [("reed", "canal"), (None, "wells")])

    def test_repeated_facts(self):
        """Two crafts, the second with or without nets as the first."""
        full, short, empty = self.compare(*self.small(CRAFTS))
        # With canals, pots and then nothing unless the army is weak too.
        self.assertEqual(empty, [("canal", "strong", "pots"),
                                 ("wells", "strong")])
        self.assertEqual((full, short), (3 + 2 + 2 + 1, 3 + 2 + 2 + 1))

    def test_a_later_city_is_walked_for_prev_absent(self):
        """Both reasons hold only in the first city, so the second has none,
        though no fact of the city before is read."""
        text = HEAD + clause("a", "brick", 4, "prev:absent") + clause(
            "b", "stone", 4, "prev:absent")
        content, trait = self.small(text)
        for whole in (False, True):
            found = [outcome(d) for _, d in walk.draws(content, trait, whole)]
            self.assertEqual(len(found), 2)
            self.assertIsNotNone(found[0])
            self.assertIsNone(found[1])

    def test_the_tally_counts_what_the_walk_finds(self):
        """The parts are walked alone and added; the rest is one by one."""
        content = content_module.load(helpers.REAL)
        cases = [(content, content.trait("city", name)) for name in (
            "settlers", "livelihood", "old-heart", "turned-to", "lesson",
            "burial", "walls", "guards", "archive", "money")]
        cases += [(content, walk.made_loud(content, content.trait(
            "city", "burial")))]
        # An empty draw, a reason that is always true, a 'when' and a fact
        # that may be missing.
        cases.append(self.small(SMALL))
        cases.append(self.small(SMALL + clause("d", "reed", 4,
                                               "arms:=:@arms")))
        cases.append(self.small(SMALL.replace(
            "trait:walls:city:sym\n", "trait:walls:city:sym\n"
            "when:prev:present\nwhen:arms:=:weak\n")))
        cases.append(self.small(
            SMALL.replace("trait:walls:city:sym\n", "trait:walls:city:sym\n"
                          "when:water:=:canal\n").replace(":-9", ":-5")
            + "trait:gate:city:sym\nminor:yes\nseen:look:Posts.\n"
            "seen:play:Padding.\noption:wide:1\noption:shut:2\n"
            + clause("e", "wide", 4, "walls:!=:reed")
            + clause("f", "shut", 4, "arms:=:weak")))
        # Facts that come twice: the loud roots, and two crafts, of which the
        # second may lean on the first or have nothing left.
        small = helpers.odd_content()
        cases.append((small, small.loud))
        cases.append(self.small(CRAFTS))
        empty = 0
        for where, trait in cases:
            found = [d for _, d in walk.draws(where, trait)]
            live = [0 if d is None else sum(r.weight > 0 for r in d.rows)
                    for d in found]
            always = {c.id for c in trait.clauses}
            for draw in found:
                if draw is not None:
                    always &= {f.clause.id for r in draw.rows
                               for f in r.fired}
            tally = walk.tally(where, trait)
            self.assertEqual((tally.combinations, tally.single, tally.none),
                             (len(live), live.count(1), live.count(0)),
                             trait.name)
            if not tally.none:
                self.assertEqual(tally.always, always, trait.name)
            self.assertEqual(tally.example is None, not tally.none)
            empty += tally.none > 0
        self.assertGreaterEqual(empty, 3)

    def test_made_loud(self):
        """3 + 4 - 2 leaves brick; 3 + 4 - 6 still does; 3 + 4 - 9 does not."""
        for weight, left in (("-2", True), ("-3", False)):
            content, trait = self.small(SMALL.replace(":-9", ":" + weight))
            self.assertEqual(self.compare(content, trait)[2], [])
            loud = walk.made_loud(content, trait)
            found = [d for _, d in walk.draws(content, loud)]
            self.assertEqual(all(found), left)
            self.assertEqual(trait.clauses[1].weight, int(weight))


if __name__ == "__main__":
    unittest.main()
