"""The loader: what it accepts, and a small file for everything it refuses."""
import base64
import unittest

from histgen.content import ContentError, Outside
from histgen.generate import generate
from histgen.model import HistoryError
from histgen.tests import helpers

BASE = """\
thing:world:-
fixed:yes
thing:city:world
fixed:yes
trait:name:city:text
stub:yes
chance:yes
seen:look:Cut over the gate.
option:Somewhere:1
option:Elsewhere:1
trait:water:city:sym
root:yes
minor:yes
seen:look:Wells or canals.
seen:play:Padding.
option:canal:5
option:wells:5
"""

TEXT = "text:Eight words are the least that one reason needs.\n"


# What a trait needs besides one 'seen:look'. See refuse_after().
PAD = "minor:yes\nseen:play:Padding.\n"


def derived(*body, name="walls", type_="sym"):
    """A derived trait to put after BASE; body goes after its options."""
    return ("trait:%s:city:%s\nseen:look:Plain.\n%soption:brick:2\n"
            "option:stone:2\n" % (name, type_, PAD)) + "".join(body)


def clause(*conditions, id_="one", option="brick", weight="8", text=TEXT):
    return ("clause:%s:%s:%s\n" % (id_, option, weight)
            + "".join("if:%s\n" % c for c in conditions) + text)


class Loading(unittest.TestCase):
    def load(self, text, outside=None):
        folder = helpers.Folder(self)
        folder.write("a.txt", text)
        return folder.load(outside)

    def refuse(self, text, message, line=None, outside=None):
        with self.assertRaises(ContentError) as caught:
            self.load(text, outside)
        said = str(caught.exception)
        self.assertIn(message, said)
        self.assertRegex(said, r"^a\.txt:[0-9]+: ")
        if line is not None:
            self.assertEqual(int(said.split(":")[1]), line, said)

    def refuse_after(self, extra, message, offset=None, outside=None):
        """offset is the line at fault, counted from 1 in extra, without the
        two lines of each PAD."""
        line = None
        if offset is not None:
            counted = [i for i, text in enumerate(extra.split("\n"), 1)
                       if text + "\n" not in PAD.splitlines(True)]
            line = BASE.count("\n") + counted[offset - 1]
        self.refuse(BASE + extra, message, line, outside)


class Accepted(Loading):
    def test_base(self):
        content = self.load(BASE + derived(clause("water:=:canal")))
        self.assertEqual([t.name for t in content.things["city"].traits],
                         ["name", "water", "walls"])

    def test_comments_and_blank_lines(self):
        self.load("# First\n\n" + BASE + "\n# Last\n")

    def test_option_may_lack_text(self):
        content = self.load(BASE)
        self.assertEqual(content.trait("city", "water").options[0].text, "")

    def test_files_are_read_in_name_order(self):
        folder = helpers.Folder(self)
        folder.write("b.txt", derived(clause("water:=:canal")))
        folder.write("a.txt", BASE)
        folder.write("notes.md", "not content")
        self.assertEqual(
            [t.name for t in folder.load().things["city"].traits][-1],
            "walls")

    def test_a_path_starts_at_its_own_thing_or_its_city(self):
        content = helpers.later_content()
        clauses = content.clauses
        self.assertEqual(clauses["eats-the-harvest"][1].conditions[0]
                         .path.start, "own")
        self.assertEqual(clauses["eats-the-harvest"][1].conditions[1]
                         .path.start, "city")


class RefusedLines(Loading):
    def test_unknown_line(self):
        self.refuse_after("colour:red\n", "unknown line", 1)

    def test_empty_field(self):
        self.refuse_after("trait::city:sym\n", "empty field", 1)

    def test_empty_text(self):
        self.refuse_after(derived("clause:one:brick:8\ntext:\n"),
                          "empty field", 6)

    def test_indented(self):
        self.refuse_after(" # no\n", "indented", 1)

    def test_tab(self):
        self.refuse_after("option:a\tb:1\n", "control character", 1)

    def test_long_line(self):
        self.refuse_after("seen:look:" + "x" * 889 + "\n", "too long", 1)
        # The game's reader would take the end of a long comment for a line.
        self.refuse_after("# " + "x" * 897 + "\n", "too long", 1)
        self.load(BASE + "# " + "x" * 896 + "\n")
        self.load(BASE + "trait:mood:city:sym\nstub:yes\nseen:look:" + "x" * 888
                  + "\noption:calm:1\n")

    def test_number_of_fields(self):
        self.refuse_after("option:reed\n", "number of fields", 1)
        self.refuse_after("option:reed:1:2\n", "number of fields", 1)

    def test_numbers_have_one_spelling(self):
        for bad in ("010", "8x", "+8", "-0", "1.5", " 8", "٣"):
            self.refuse_after("option:reed:%s\n" % bad, "not a number", 1)

    def test_negative_base(self):
        self.refuse_after("option:reed:-1\n", "out of range", 1)

    def test_lines_in_the_wrong_place(self):
        self.refuse("root:yes\n", "belongs to no thing", 1)
        self.refuse_after("if:water:=:canal\n", "belongs under a clause", 1)
        self.refuse("thing:world:-\nfixed:yes\nseen:look:No.\n",
                    "belongs under a trait", 3)
        self.refuse_after("range:1:2\n", "belongs under an option", 1)

    def test_not_utf8(self):
        folder = helpers.Folder(self)
        with open(folder.file("a.txt"), "wb") as f:
            f.write(b"thing:world:-\n\xff\n")
        with self.assertRaisesRegex(ContentError, "UTF-8"):
            folder.load()

    def test_no_files(self):
        with self.assertRaisesRegex(ContentError, "no content files"):
            helpers.Folder(self).load()


class RefusedNames(Loading):
    def test_unknown_names(self):
        for condition in ("fire:=:canal", "water:=:lake", "walls/1:=:brick",
                          "god/*>domain:=:salt", "old>water:=:canal",
                          "prev>fire:=:canal", "water>name:=:x"):
            self.refuse_after(derived(clause(condition)), "", 6)
        self.refuse_after(derived(clause("water:is:canal")),
                          "unknown operator", 6)
        self.refuse_after(derived(clause("water:=:canal", option="mud")),
                          "no option 'mud'", 5)
        self.refuse_after("trait:walls:town:sym\n", "unknown thing", 1)
        self.refuse_after("trait:walls:city:word\n", "unknown type", 1)
        self.refuse_after("trait:walls:city:ref:town\n", "unknown thing", 1)
        self.refuse_after("seen:smell:Salt.\n", "'look' or 'play'", 1)

    def test_names_too_long(self):
        self.refuse_after("trait:abcdefghijklmnop:city:sym\n", "too long", 1)
        self.refuse_after("thing:abcdefghijklmnop:city\n", "too long", 1)
        self.refuse_after("option:%s:1\n" % ("a" * 24), "too long", 1)
        self.refuse_after(derived(clause("water:=:canal", id_="a" * 24)),
                          "too long", 5)
        self.load(BASE + "option:%s:1\n" % ("a" * 23))

    def test_names_of_the_wrong_form(self):
        for bad in ("Walls", "old_brick", "é"):
            self.refuse_after("trait:%s:city:sym\n" % bad, "not a name", 1)
        for bad in ("own", "prev", "it", "x", "12"):
            self.refuse_after("trait:%s:city:sym\n" % bad, "reserved", 1)

    def test_duplicates(self):
        self.refuse_after("thing:city:world\n", "twice", 1)
        self.refuse_after("trait:water:city:sym\n", "already has", 1)
        self.refuse_after("option:wells:1\n", "twice", 1)
        twice = derived(clause("water:=:canal"),
                        clause("water:=:wells", text="text:Another reason of "
                               "at least eight whole words here.\n"))
        self.refuse_after(twice, "twice", 8)


class RefusedOrder(Loading):
    GOD = ("thing:god:city\nfixed:yes\ntrait:domain:god:sym\n"
           "seen:look:Plain.\n" + PAD + "option:salt:2\noption:grain:2\n"
           + clause("water:=:canal", id_="god-one", option="salt"))
    OTHER = "text:Another reason of at least eight whole words here.\n"

    def test_reading_what_is_declared_later(self):
        later = derived(clause("money:=:brick")) + derived(
            clause("water:=:canal", id_="two", text=self.OTHER), name="money")
        self.refuse_after(later, "decided later", 6)
        self.refuse_after(later.replace("if:money", "if:city>money"),
                          "decided later", 6)

    def test_when_reading_what_is_declared_later(self):
        text = derived("when:money:=:brick\n", clause("water:=:canal"))
        text += derived(clause("water:=:canal", id_="two", text=self.OTHER),
                        name="money")
        self.refuse_after(text, "decided later", 5)

    def test_reading_a_later_thing(self):
        self.refuse_after(derived(clause("god/*>domain:=:salt",
                                         text=self.OTHER)) + self.GOD,
                          "decided later", 6)
        self.load(BASE + self.GOD + derived(clause("god/*>domain:=:salt",
                                                   text=self.OTHER)))

    def test_reading_itself(self):
        self.refuse_after(derived(clause("walls:=:brick")),
                          "decided later", 6)

    def test_two_ways_to_ask_about_the_other_gods(self):
        for path in ("city>god/*>domain", "own>city>god/*>domain"):
            self.load(BASE + self.GOD.replace("if:water:=:canal",
                                              "if:%s:=:grain" % path))
        # Its own domain is still too early to ask for.
        self.refuse_after(self.GOD.replace(
            "if:water:=:canal", "if:own>domain:=:grain"), "decided later", 8)

    def test_the_city_before_may_be_read_anywhere(self):
        self.load(BASE + derived(clause("prev>walls:=:brick")))

    def test_a_god_sees_lower_gods(self):
        self.load(BASE + self.GOD.replace("if:water:=:canal",
                                          "if:god/*>domain:=:grain"))

    def test_objects_form_cannot_read_the_fall(self):
        """The example in the rules: the form is decided before the fall."""
        folder = helpers.Folder(self, helpers.DATA + "/later-packages")
        text = folder.read("later-packages.txt")
        old = "clause:sworn-at:boundary-stone:8\nif:god/*>domain:=:boundaries"
        self.assertIn(old, text)
        folder.write("later-packages.txt", text.replace(
            old, "clause:sworn-at:boundary-stone:8\nif:fall/kind:=:fire"))
        with self.assertRaisesRegex(ContentError, "'fall' is decided later"):
            folder.load(helpers.LATER_OUTSIDE)

    def test_the_same_through_a_reference_stops_generation(self):
        folder = helpers.Folder(self, helpers.DATA + "/later-packages")
        text = folder.read("later-packages.txt")
        old = "if:keeper>trade:=:ploughing\ntext:He had a niche"
        self.assertIn(old, text)
        folder.write("later-packages.txt", text.replace(
            old, "if:keeper>city>fall/kind:=:fire\ntext:He had a niche"))
        content = folder.load(helpers.LATER_OUTSIDE)
        values = dict(helpers.chosen_values("later-packages"))
        values["city/4/reuse/1"] = "no"
        with self.assertRaisesRegex(HistoryError, "before it is decided"):
            generate(1, content, [4, 7], values, helpers.LATER_SOURCES)


class RefusedPaths(Loading):
    GOD = RefusedOrder.GOD

    def test_the_numbers_of_things_mean_nothing(self):
        for path in ("god/1>domain", "god>domain"):
            self.refuse_after(self.GOD + derived(clause(
                path + ":=:salt", text=RefusedOrder.OTHER)), "'/*'", 15)

    def test_one_kind_of_star(self):
        text = self.GOD + derived(clause(
            "god/*>domain:=:salt", "prev>god/*>domain:=:salt",
            text=RefusedOrder.OTHER))
        self.refuse_after(text, "two different kinds", 14)

    def test_unequal_with_a_repeated_fact(self):
        text = derived(clause("water:=:canal")).replace(
            "seen:look", "repeats:2:2\nseen:look")
        for condition, message in (("walls/*:!=:brick", "'!='"),
                                   ("walls/*:absent", "'*'"),
                                   ("walls/*:present", "'*'")):
            self.refuse_after(text + derived(clause(
                condition, id_="two", text=RefusedOrder.OTHER),
                name="money"), message, 14)

    def test_absent_and_present_have_no_right_side(self):
        for word in ("absent", "present"):
            self.refuse_after(derived(clause("prev:%s:yes" % word)),
                              "'%s' has no right side" % word, 6)

    def test_comparisons_need_numbers(self):
        self.refuse_after(derived(clause("water:<=:canal")),
                          "needs a number", 6)
        self.refuse_after(derived(clause("water:=:@name")),
                          "different types", 6)

    def test_it_needs_candidates(self):
        self.refuse_after(derived(clause("it>water:=:canal")), "'it'", 6)
        self.refuse_after(derived(clause("water:=:canal", option="*")),
                          "'it'", 5)

    def test_following_something_that_is_no_reference(self):
        self.refuse_after(derived(clause("water>name:=:Somewhere")),
                          "not a reference", 6)

    def test_too_many_keys(self):
        more = "".join(derived(
            clause("water:=:canal", id_="c" + n, text="text:Reason number %s "
                   "has enough words in it to pass.\n" % n), name="t" + n)
            for n in "123")
        four = ("water:=:canal", "t1:=:brick", "t2:=:brick", "t3:=:brick")
        self.load(BASE + more + derived(clause(*four[:3])))
        self.refuse_after(more + derived(clause(*four)), "more than 3 keys",
                          26)
        # An option taken from a fact needs a key too.
        self.refuse_after(more + derived(clause(*four[:3],
                                                option="@prev>walls")),
                          "more than 3 keys", 26)

    def test_the_same_fact_twice_is_one_key(self):
        self.load(BASE + derived(clause("water:=:canal", "water:!=:wells",
                                        "prev>water:=:canal",
                                        "prev>walls:=:brick")))


class RefusedSeen(Loading):
    """Three ways to notice a main fact, and two a detail."""
    LOOK, MORE = "seen:look:Plain.\n", "seen:look:Plainer.\n"
    PLAY = "seen:play:Plainest.\n"

    def trait(self, *seen, bricks="", stones="", name="walls"):
        return ("trait:%s:city:sym\n" % name + "".join(seen)
                + "option:brick:2\n" + bricks + "option:stone:2\n" + stones
                + clause("water:=:canal"))

    def test_main_facts(self):
        look, more, play = self.LOOK, self.MORE, self.PLAY
        self.load(BASE + self.trait(look, more, play))
        self.load(BASE + self.trait(play, play, play))
        self.refuse_after(self.trait(look, play), "needs 3 ways", 1)
        self.refuse_after(self.trait(look, more, look), "no 'seen:play'", 1)
        self.refuse_after(self.trait(), "no 'seen'", 1)

    def test_a_line_under_every_option_is_one_way(self):
        both = {"bricks": "seen:look:Red.\n", "stones": "seen:look:Grey.\n"}
        self.load(BASE + self.trait(self.LOOK, self.PLAY, **both))
        self.refuse_after(self.trait(self.PLAY, **both), "needs 3 ways", 1)
        self.refuse_after(self.trait(self.LOOK, self.MORE, **both),
                          "no 'seen:play'", 1)
        self.load(BASE + self.trait("minor:yes\n", self.PLAY, **both))

    def test_all_options_or_none(self):
        self.refuse_after(self.trait(self.LOOK, self.MORE, self.PLAY,
                                     bricks="seen:look:Red.\n"),
                          "'stone' has no 'seen', and others have", 7)

    def test_lines_under_an_option(self):
        head = (self.LOOK, self.MORE, self.PLAY)
        self.refuse_after(self.trait(*head, bricks="seen:play:Red.\n"),
                          "only have 'seen:look'", 6)
        self.refuse_after(self.trait(*head, bricks="seen:look:Red.\n" * 2),
                          "given twice", 7)

    def test_lines_under_a_clause(self):
        """One in place of the option's, and one of what was lost, if the
        options have an order."""
        head = self.LOOK, self.MORE, self.PLAY
        ranks = {"bricks": "rank:0\n", "stones": "rank:1\n"}
        plain, ranked = self.trait(*head), self.trait(*head, **ranks)
        self.load(BASE + plain + "seen:look:Red.\n")
        content = self.load(BASE + ranked + "lost:look:Old stones.\n")
        walls = content.things["city"].traits[-1]
        self.assertEqual(walls.clauses[0].lost, "Old stones.")
        self.assertTrue(walls.is_loss("brick", "stone"))
        self.assertFalse(walls.is_loss("stone", "brick"))
        self.assertFalse(walls.is_loss("brick", "brick"))
        for extra, message in (
                (plain + "seen:play:Red.\n", "only have 'seen:look'"),
                (plain + "seen:look:Red.\n" * 2, "given twice"),
                (plain + "lost:look:Old.\n", "no option a 'rank'"),
                (ranked + "lost:look:Old.\n" * 2, "given twice"),
                (ranked + "lost:play:Old.\n", "needs 'look'"),
                (self.trait(*head, bricks="lost:look:Old.\n"),
                 "belongs under a clause"),
                (self.trait(*head, bricks="rank:0\n"), "others don't"),
                (self.trait(*head, bricks="rank:0\nrank:1\n"),
                 "given twice"),
                (self.trait("rank:0\n", *head), "is for the options")):
            self.refuse_after(extra, message)

    def test_minor(self):
        self.load(BASE + self.trait("minor:yes\n", self.LOOK, self.PLAY))
        for line, missing in ((self.PLAY, "look"), (self.LOOK, "play")):
            self.refuse_after("trait:mood:city:sym\nroot:yes\n" + line
                              + "minor:yes\noption:calm:1\n",
                              "no 'seen:%s'" % missing, 1)

    def test_placeholders_need_one(self):
        self.load(BASE + self.trait("stub:yes\n", self.LOOK))
        self.refuse_after(self.trait("stub:yes\n"), "no 'seen'", 1)

    def test_ruins(self):
        head = (self.LOOK, self.MORE, self.PLAY)
        ruins = {"bricks": "ruin:A heap.\n", "stones": "ruin:A ring.\n"}
        content = self.load(BASE + self.trait(*head, name="heart", **ruins))
        self.assertEqual([o.ruin for o in content.trait(
            "city", "heart").options], ["A heap.", "A ring."])
        self.refuse_after(self.trait(*head, **ruins),
                          "under an option of 'heart'", 6)
        self.refuse_after(self.trait("ruin:No.\n", *head, name="heart"),
                          "under an option of 'heart'", 2)
        self.refuse_after(self.trait(*head, name="heart",
                                     stones="ruin:A ring.\n"),
                          "'brick' has no 'ruin', and others have", 5)
        self.refuse_after(self.trait(*head, name="heart",
                                     bricks="ruin:A heap.\n" * 2),
                          "given twice", 7)

    def test_where_things_are_kept(self):
        head = (self.LOOK, self.MORE, self.PLAY)
        lines = {"bricks": "inside:Under it,\n", "stones": "inside:In it,\n"}
        content = self.load(BASE + self.trait(*head, name="heart", **lines))
        self.assertEqual([o.inside for o in content.trait(
            "city", "heart").options], ["Under it,", "In it,"])
        self.refuse_after(self.trait(*head, **lines),
                          "'inside' belongs under an option of 'heart'", 6)
        self.refuse_after(self.trait(*head, name="heart",
                                     stones="inside:In it,\n"),
                          "'brick' has no 'inside', and others have", 5)
        self.refuse_after(self.trait(*head, name="heart",
                                     bricks="inside:In it,\n" * 2),
                          "'inside' is given twice", 7)

    def test_what_is_the_same_as_in_the_city_before(self):
        head = (self.LOOK, self.MORE, self.PLAY)
        same = "same:look:Old bricks.\n"
        trait = self.load(BASE + self.trait(
            *head, "same:look:Old walls.\n", bricks=same)).trait(
                "city", "walls")
        self.assertEqual([trait.same_for(v) for v in ("brick", "stone")],
                         ["Old bricks.", "Old walls."])
        trait = self.load(BASE + self.trait(*head, bricks=same)).trait(
            "city", "walls")
        self.assertEqual([trait.same_for(v) for v in ("brick", "stone")],
                         ["Old bricks.", ""])
        self.refuse_after(self.trait(*head, bricks=same * 2), "given twice",
                          7)
        self.refuse_after(self.trait(*head, bricks="same:play:Old.\n"),
                          "needs 'look'", 6)
        self.refuse_after(self.trait(*head) + same,
                          "under a trait or an option", 10)
        for line in ("trait:stood:city:int\n",
                     "thing:god:city\nno:1\ntrait:mood:god:sym\n",
                     "trait:loud:city:sym\nrepeats:2:2\n"):
            self.refuse_after(line + same, "single 'sym' facts of a city",
                              line.count("\n") + 1)


class RefusedTraits(Loading):
    def test_no_seen(self):
        text = derived(clause("water:=:canal")).replace(
            "seen:look:Plain.\n" + PAD, "")
        self.refuse_after(text, "no 'seen'", 1)

    def test_clause_without_text(self):
        self.refuse_after(derived(clause("water:=:canal", text="")),
                          "no text", 5)

    def test_clause_without_condition(self):
        self.refuse_after(derived(clause()), "no condition", 5)

    def test_overlapping_ranges(self):
        head = "trait:stood:city:int\nstub:yes\nchance:yes\nseen:look:Yes.\n"
        self.refuse_after(head + "option:a:1\nrange:1:10\noption:b:1\n"
                          "range:10:20\n", "overlaps", 8)
        self.refuse_after(head + "option:a:1\nrange:9:1\n", "empty", 6)
        self.refuse_after(head + "option:a:1\n", "no range", 5)
        self.load(BASE + head + "option:a:1\nrange:1:10\noption:b:1\n"
                  "range:11:20\n")

    def test_chance_may_decide_for_good(self):
        """Not only a placeholder: some things no fact here can decide."""
        content = self.load(BASE + "trait:first:world:int\nminor:yes\n"
                            "chance:yes\nseen:look:Dust.\nseen:play:Depth.\n"
                            "option:any:1\nrange:1:10\n")
        trait = content.trait("world", "first")
        self.assertTrue(trait.free)
        self.assertFalse(trait.stub)

    def test_only_one_way_to_decide(self):
        self.refuse_after(derived("root:yes\nfixed:yes\n"), "only one of", 1)

    def test_root_options_need_a_base(self):
        self.refuse_after("option:reed:0\n", "at least 1", 1)
        self.load(BASE + derived(clause("water:=:canal")).replace(
            "stone:2", "stone:0"))

    def test_repeats(self):
        body = clause("water:=:canal")
        self.refuse_after(derived("repeats:1:2\n", body), "may vary", 1)
        self.refuse_after(derived("repeats:3:3\n", body), "more often", 1)
        self.load(BASE + derived("repeats:2:2\n", body))

    def test_single(self):
        self.load(BASE + "thing:fall:city\nsingle:yes\nno:3\n")
        self.refuse_after(derived("single:yes\n"), "does not belong", 5)
        content = self.load(BASE + "thing:fall:city\nsingle:yes\nno:3\n"
                            "thing:god:city\nno:3\n")
        for key, good in (("city/1/fall", True), ("city/1/fall/1", False),
                          ("city/1/god", False), ("city/1/god/1", True)):
            self.assertEqual(content.locate(key) is not None, good, key)

    def test_things(self):
        self.refuse_after("thing:god:city\n", "'fixed' or 'no'", 1)
        self.refuse_after("thing:god:city\nno:0\n", "out of range", 2)
        self.refuse_after("thing:god:city\nno:3\n" + clause(
            "water:=:canal", option="no"), "is 'yes'", 3)


class ReasonsMustMatter(Loading):
    def root_clause(self, weight):
        # water: base 5 in 10. 2*(5+w)*10 >= 3*5*(10+w) gives 5w >= 50.
        return BASE + clause("prev>water:=:canal", option="canal",
                             weight=weight)

    def test_a_root_clause_must_raise_the_share_by_half(self):
        self.load(self.root_clause("10"))
        self.refuse(self.root_clause("9"), "hardly matters",
                    BASE.count("\n") + 1)

    def test_a_derived_clause_needs_a_quarter_of_the_heaviest(self):
        def text(weight):
            return derived(clause("water:=:canal", weight="12"),
                           clause("water:=:wells", id_="two", weight=weight,
                                  text=RefusedOrder.OTHER))
        self.load(BASE + text("3"))
        self.refuse_after(text("2"), "hardly matters", 8)
        self.load(BASE + text("-1"))

    def test_sure_is_left_out_of_the_quarter_rule(self):
        self.load(BASE + derived(
            clause("water:=:canal", weight="sure"),
            clause("water:=:wells", id_="two", weight="1",
                   text=RefusedOrder.OTHER)))

    def test_short_text(self):
        self.refuse_after(derived(clause(
            "water:=:canal", text="text:Only seven words are in this one.\n")),
            "at least 8 words", 7)

    def test_the_same_text_twice(self):
        self.refuse_after(derived(clause("water:=:canal"),
                                  clause("water:=:wells", id_="two")),
                          "used twice", 10)


class SealedFiles(Loading):
    OPEN = BASE + derived(clause("water:=:canal"))
    SECRET = "unmistakable"
    GOOD = ("trait:dummy:city:sym\nminor:yes\nseen:look:Nothing.\n"
            "seen:play:Nothing.\noption:unmistakable:1\n"
            + clause("water:=:canal", id_="dummy", option=SECRET,
                     text="text:A dummy reason with rather more than eight "
                     "words.\n"))

    def folder(self, text, name="sealed-dummy.b64"):
        folder = helpers.Folder(self)
        folder.write("zz.txt", self.OPEN)
        folder.write(name, base64.b64encode(text.encode()).decode() + "\n")
        return folder

    def test_is_read_and_marked(self):
        content = self.folder(self.GOOD).load()
        self.assertTrue(content.trait("city", "dummy").sealed)
        self.assertFalse(content.trait("city", "water").sealed)

    def test_open_records_do_not_change(self):
        plain = helpers.Folder(self)
        plain.write("zz.txt", self.OPEN)
        sealed = self.folder(self.GOOD).load()
        self.assertEqual(helpers.lines(generate(1, plain.load(), 1)),
                         helpers.lines(generate(1, sealed, 1)))

    def test_changes_the_hash(self):
        plain = helpers.Folder(self)
        plain.write("zz.txt", self.OPEN)
        self.assertNotEqual(plain.load().rules,
                            self.folder(self.GOOD).load().rules)

    def test_errors_give_only_the_place(self):
        bad = {
            "unknown line": (self.GOOD + "unmistakable:1\n", 9),
            "bad number": (self.GOOD.replace(":8", ":unmistakable"), 6),
            "unknown name": (self.GOOD.replace("if:water", "if:" +
                                               self.SECRET), 7),
            "clash with an open name": (
                self.GOOD.replace("trait:dummy", "trait:walls"), 1),
            "adding to an open trait": ("option:unmistakable:1\n", 1),
            "unknown option": (self.GOOD.replace("option:unmistakable",
                                                 "option:other"), 6),
        }
        for what, (text, line) in bad.items():
            with self.assertRaises(ContentError) as caught:
                self.folder(text).load()
            said = str(caught.exception)
            self.assertTrue(said == "sealed-dummy.b64:%d" % line, what)
            self.assertTrue(caught.exception.__cause__ is None)
            self.assertTrue(caught.exception.__suppress_context__)

    def test_broken_base64(self):
        folder = self.folder(self.GOOD)
        folder.write("sealed-dummy.b64", "unmistakable!\n")
        with self.assertRaises(ContentError) as caught:
            folder.load()
        self.assertTrue(str(caught.exception) == "sealed-dummy.b64:1")

    def test_open_files_cannot_see_it(self):
        folder = self.folder(self.GOOD)
        folder.write("zz.txt", self.OPEN.replace("if:water:=:canal",
                                                 "if:dummy:!=:canal"))
        with self.assertRaisesRegex(ContentError, "zz.txt.*has no 'dummy'"):
            folder.load()


class BoundNames(Loading):
    def test_must_be_known(self):
        text = derived(clause("old>water:=:canal"))
        self.refuse_after(text, "has no 'old'", 6)
        self.load(BASE + text, Outside(names={"city": {"old": "city"}}))


if __name__ == "__main__":
    unittest.main()
