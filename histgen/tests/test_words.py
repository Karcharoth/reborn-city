"""Letters, changes of sound, and what the loader refuses in the two files of
words. The expected words here were worked out by hand from the rules."""
import ast
import os
import unittest

from histgen import words
from histgen.content import ContentError
from histgen.names import World, carry_name, coin_name, unlike
from histgen.tests import helpers
from histgen.words import (change, close, echoes, heavy, mend, sayable, spell,
                           split, well_formed)

STOCK = {"join": ["double", "nd", "rsh"], "link": "a"}
FIXTURE = "words-seed-0.txt"


def fixture():
    with open(os.path.join(helpers.DATA, FIXTURE), encoding="ascii") as f:
        return f.read().split("\n")


def code(name):
    path = os.path.join(os.path.dirname(helpers.REAL), name)
    with open(path, encoding="utf-8") as f:
        return f.read()


class Letters(unittest.TestCase):
    def test_sh_kh_and_th_are_one_letter(self):
        self.assertEqual(split("Shethkha"), ("sh", "e", "th", "kh", "a"))
        self.assertEqual(split("Hassan"), ("h", "a", "s", "s", "a", "n"))
        self.assertEqual(spell(("sh", "e", "th")), "Sheth")

    def test_well_formed(self):
        for good in ("Uru", "Uruk", "A" + "b" * 22):
            self.assertTrue(well_formed(good), good)
        for bad in ("", "Ur", "uruk", "Ur-uk", "Brrr", "URUK", "Uruk ",
                    "Uruk\n", "Ur\u00fak", "A" + "b" * 23):
            self.assertFalse(well_formed(bad), bad)

    def test_close(self):
        for a, b in (("uruk", "uruk"), ("uruk", "urukh"), ("uruk", "uru"),
                     ("uruk", "ruk"), ("uruk", "uruka"), ("sama", "shama")):
            self.assertTrue(close(split(a), split(b)), (a, b))
            self.assertTrue(close(split(b), split(a)), (a, b))
        for a, b in (("uruk", "uraku"), ("sama", "amas"), ("uruk", "ur")):
            self.assertFalse(close(split(a), split(b)), (a, b))
            self.assertFalse(close(split(b), split(a)), (a, b))

    def test_what_can_be_said(self):
        for good in ("urda", "barsh", "ork"):
            self.assertTrue(sayable(split(good)), good)
        for bad in ("brda", "arshtka", "sh", "a", ""):
            self.assertFalse(sayable(split(bad)), bad)
        self.assertTrue(echoes(split("bibal")))
        self.assertTrue(echoes(split("barbub")))
        self.assertFalse(echoes(split("abbal")))
        self.assertTrue(heavy(split("shekhith")))
        self.assertFalse(heavy(split("shekhit")))
        self.assertTrue(heavy(split("khorunekh")))
        self.assertFalse(heavy(split("shorunesh")))

    def test_unlike(self):
        self.assertEqual(unlike(split("uruk"), split("uruk")), 0)
        self.assertEqual(unlike(split("uruk"), split("shemen")), 100)
        # One letter of four; and sh is one letter.
        self.assertEqual(unlike(split("uruk"), split("urukh")), 25)
        self.assertEqual(unlike(split("sama"), split("shama")), 25)


class Changes(unittest.TestCase):
    """change() moves letters; mend() makes the result sayable."""

    def changed(self, word, *shift):
        return "".join(change(split(word), shift))

    def test_places(self):
        # Between vowels, and only there.
        self.assertEqual(self.changed("tatat", "t", "d", "V", "V"), "tadat")
        # At the start, before a vowel.
        self.assertEqual(self.changed("sasas", "s", "h", "#", "V"), "hasas")
        # At the end.
        self.assertEqual(self.changed("rorar", "r", "l", "", "#"), "roral")
        # After a vowel at the end.
        self.assertEqual(self.changed("nanan", "n", "", "V", "#"), "nana")
        # Any vowel at the end, after a consonant.
        self.assertEqual(self.changed("bandu", "V", "", "C", "#"), "band")
        self.assertEqual(self.changed("bandea", "V", "", "C", "#"), "bandea")
        # Everywhere.
        self.assertEqual(self.changed("katak", "k", "kh", "", ""), "khatakh")
        self.assertEqual(self.changed("hahkhah", "h", "", "", ""), "akha")

    def test_all_letters_change_at_once(self):
        """Each is tested against the word as it was: the middle b stands
        between two vowels though both neighbours change too."""
        self.assertEqual(self.changed("abababa", "b", "v", "V", "V"),
                         "avavava")
        self.assertEqual(self.changed("ununu", "u", "o", "", ""), "onono")

    def test_a_vowel_between_b_and_l_at_the_end_never_changes(self):
        """In no word, ending or name; elsewhere it does, and so do others."""
        for shift in (("a", "o"), ("a", "e"), ("u", "o"), ("V", "")):
            self.assertEqual(self.changed("bal", *shift, "", ""), "bal")
            self.assertEqual(self.changed("bul", *shift, "", ""), "bul")
        self.assertEqual(self.changed("naddibal", "a", "o", "", ""),
                         "noddibal")
        self.assertEqual(self.changed("zushabul", "u", "o", "", ""),
                         "zoshabul")
        self.assertEqual(self.changed("dabala", "a", "e", "", ""), "debele")
        self.assertEqual(self.changed("balab", "a", "o", "", ""), "bolob")
        table = helpers.real_content().words
        world = World(table, 0)
        for law, tail, word, name in (
                ("a-to-o", "ibal", "tobal", "Noddibal"),
                ("a-to-e", "ibal", "tebal", "Neddibal")):
            tongue = world.tongue("river", (law,))
            self.assertEqual("".join(tongue.tail("ibal")), tail)
            self.assertEqual("".join(world.shifted(
                {"x": split("tabal")}, [], law, tongue.stock)["x"]), word)
            self.assertEqual(spell(tongue.worn(split("Naddibal"), [law])),
                             name)
        tongue = world.tongue("river", ("u-to-o",))
        self.assertEqual("".join(tongue.tail("abul")), "abul")
        self.assertEqual(spell(tongue.worn(split("Zushabul"), ["u-to-o"])),
                         "Zoshabul")

    def test_an_ending_or_a_name_that_a_change_would_spoil(self):
        world = World(helpers.real_content().words, 0)

        def tail(ending, *laws):
            return "".join(world.tongue("river", laws).tail(ending))

        # One letter; no vowel; and an end that no name may have.
        self.assertEqual(tail("an", "n-falls-at-end"), "an")
        self.assertEqual(tail("itu", "final-vowels-fall"), "it")
        self.assertEqual(tail("uv", "u-to-o"), "uv")
        self.assertEqual(tail("uvan", "u-to-o"), "ovan")

        def worn(name, law):
            return spell(world.tongue("river").worn(split(name), [law]))

        # Unfit, unless it was before: that can only have been set by hand.
        self.assertEqual(worn("Hoter", "r-to-l"), "Hoter")
        self.assertEqual(worn("Hotel", "e-to-i"), "Hotil")
        self.assertEqual(worn("Banana", "a-to-e"), "Benene")
        # Under three letters, or unsayable.
        self.assertEqual(worn("Han", "n-falls-at-end"), "Han")

    def mended(self, word):
        return "".join(mend(split(word), STOCK))

    def test_repairs(self):
        # The later of two vowels wins, unless they may stand together.
        self.assertEqual(self.mended("baed"), "bed")
        self.assertEqual(self.mended("baid"), "baid")
        self.assertEqual(self.mended("baad"), "bad")
        # Three in a row become two.
        self.assertEqual(self.mended("baiud"), "baud")
        # Two consonants that can't be said together are parted by the link.
        self.assertEqual(self.mended("batka"), "bataka")
        self.assertEqual(self.mended("banda"), "banda")
        self.assertEqual(self.mended("balda"), "balda")
        self.assertEqual(self.mended("balma"), "balama")
        # Doubles stand where the stock has them, but not at the end.
        self.assertEqual(self.mended("batta"), "batta")
        self.assertEqual(self.mended("batt"), "bat")
        self.assertEqual("".join(mend(split("batta"), dict(
            STOCK, join=["nd"]))), "bata")
        # Nor three consonants, nor two at the start.
        self.assertEqual(self.mended("barshda"), "barshada")
        self.assertEqual(self.mended("nda"), "nada")

    def test_a_word_that_a_change_would_spoil_is_passed_by(self):
        table = helpers.real_content().words
        world = World(table, 0)

        def shifted(law, old, others=()):
            new = world.shifted({k: split(v) for k, v in old.items()},
                                [split(x) for x in others], law, STOCK)
            return {k: "".join(v) for k, v in new.items()}

        # Another word, before or after it in the list, would be the same.
        self.assertEqual(shifted("k-to-kh", {"a": "bak", "b": "bakh"}),
                         {"a": "bak", "b": "bakh"})
        self.assertEqual(shifted("k-to-kh", {"a": "bakh", "b": "bak"}),
                         {"a": "bakh", "b": "bak"})
        self.assertEqual(shifted("k-to-kh", {"a": "bak"}, ["bakh"]),
                         {"a": "bak"})
        # Too short, or unsayable.
        self.assertEqual(shifted("n-falls-at-end", {"a": "ban", "b": "idan"}),
                         {"a": "ban", "b": "ida"})
        # An English word that is on the list.
        self.assertIn("hotel", table.blocked["whole"])
        self.assertEqual(shifted("r-to-l", {"a": "hoter", "b": "bater"}),
                         {"a": "hoter", "b": "batel"})


class Fixture(unittest.TestCase):
    """The words of seed 0, which rest on no fact of a history."""

    @classmethod
    def setUpClass(cls):
        cls.words = helpers.real_content().words

    def test_it_comes_out_exactly(self):
        self.assertEqual(list(printed(World(self.words, 0))), fixture())

    def test_names_of_one_city_can_be_told_apart(self):
        """In every stock at least a quarter of the starts, by weight, are
        hard, and at most a third hiss."""
        for name, stock in self.words.stocks.items():
            total = sum(n for _, n in stock["start"])
            hard, hiss = (sum(n for x, n in stock["start"] if x in some)
                          for some in ("p t k d g".split(),
                                       "s sh z th".split()))
            self.assertGreaterEqual(4 * hard, total, name)
            self.assertLessEqual(3 * hiss, total, name)

    def test_more_senses_change_no_older_word(self):
        folder = helpers.Folder(self, copy_of=helpers.REAL)
        text = folder.read("words.txt")
        more = ["new%d" % n for n in range(10)]
        last = [line for line in text.split("\n")
                if line.startswith("more:")][-1]
        folder.write("words.txt", text.replace(
            last, last + "\nmore:" + " ".join(more)))
        content = folder.load()
        old, new = helpers.real_content(), content
        self.assertNotEqual(old.rules, new.rules)
        for seed in range(50):
            self.assertEqual(
                helpers.lines(helpers.generate(seed, old)),
                helpers.lines(helpers.generate(seed, new)))
            a, b = World(old.words, seed), World(new.words, seed)
            for stock in old.words.stocks:
                one, other = a.tongue(stock), b.tongue(stock)
                laws = one.possible()[-1:]
                self.assertEqual(laws, other.possible()[-1:])
                for left, right in ((one, other), (a.tongue(stock, laws),
                                                   b.tongue(stock, laws))):
                    for sense in old.words.core + old.words.more:
                        self.assertEqual(left.word(sense), right.word(sense))
                    self.assertTrue(all(right.word(s) for s in more))


def printed(world):
    """The lines of the fixture."""
    table, text, tongues = world.words, "".join, {}
    for name in table.stocks:
        first, laws = world.tongue(name), []
        for _ in range(2):
            laws.append(world.tongue(name, laws).possible()[0])
        last = world.tongue(name, laws)
        other = first.possible(laws)[-1]
        tongues[name] = first, last, world.tongue(name, [other])
        yield "stock %s, places %s" % (name, " ".join(first.stock["place"]))
        yield "  could change: " + " ".join(first.possible())
        yield "  changes: %s; its cousin's: %s" % (" ".join(laws), other)
        for sense in table.core + table.more:
            yield "  %-12s %-8s %s" % (sense, text(first.word(sense)),
                                       text(last.word(sense)))
    yield ""
    yield ("Names coined for a god of wells, then of wells again, unlike the "
           "first")
    for name, (first, last, cousin) in tongues.items():
        one = coin_name(last, ["well"], "god", [])
        two = coin_name(last, ["well"], "god", [one[0]], [one[0]])
        three = coin_name(cousin, ["well"], "god", [one[0]], [one[0]])
        yield "  %-6s %s; %s (%s); in a cousin %s (%s)" % (
            name, spell(one[0]), spell(two[0]), two[1], spell(three[0]),
            three[1])
    yield ""
    yield ("Names carried: to a later tongue, to a cousin of that, to another "
           "stock")
    stocks = list(tongues)
    for i, name in enumerate(stocks):
        first, last, cousin = tongues[name]
        far = tongues[stocks[(i + 1) % len(stocks)]][1]
        old, _ = coin_name(first, ["river"], "god", [])
        line = [spell(old)]
        for a, b in ((first, last), (last, cousin), (last, far)):
            new, swaps = carry_name(old, a, b, b.laws[-1:])
            line.append("%s (%d%s)" % (spell(new), unlike(old, new), "".join(
                ", %s to %s" % s for s in swaps)))
        yield "  %-6s %s" % (name, "; ".join(line))
    one, other = tongues[stocks[0]][1], tongues[stocks[1]][1]
    for old in ("Uruk", "Karabnum", "Zarriqat"):
        yield "  %s in the %s: %s" % (old, stocks[1], spell(carry_name(
            split(old), one, other, other.laws)[0]))
    yield ""


class Refused(unittest.TestCase):
    """A fault in either file is refused with the file and the line."""

    def refuse(self, name, old, new, message, line=None):
        folder = helpers.Folder(self, copy_of=helpers.REAL)
        text = folder.read(name)
        self.assertIn(old, text)
        text = text.replace(old, new, 1)
        folder.write(name, text)
        with self.assertRaisesRegex(ContentError, message) as caught:
            folder.load()
        line = line or text[:text.index(new)].count("\n") + 1
        self.assertTrue(str(caught.exception).startswith("%s:%d: " % (
            name, line)), str(caught.exception))

    def test_letters(self):
        for old, new in (("start:b2", "start:q2"), ("join:double nd",
                                                    "join:double nq"),
                         ("place:um", "place:uq"), ("shift:k-to-kh:k>kh",
                                                    "shift:k-to-kh:k>q"),
                         ("near:p:b", "near:p:q"), ("near:p:", "near:x:"),
                         ("vowel:a5", "vowel:y5"), ("end:b1", "end:a1"),
                         ("link:a", "link:b"),
                         ("letters:v:a e", "letters:v:y e")):
            self.refuse("words.txt", old, new, "letter|cannot stand")
        self.refuse("words.txt", "letters:v:a e i o u", "letters:v:a e i o",
                    "missing")
        self.refuse("blocked.txt", "near:marduk", "near:Marduk",
                    "small letters")

    def test_a_stock_without_a_list(self):
        folder = helpers.Folder(self, copy_of=helpers.REAL)
        text = folder.read("words.txt").split("\n")
        at = text.index("stock:river")
        block = [line.split(":")[0] for line in text[at + 1:at + 12]]
        self.assertEqual(sorted(block), sorted([
            "start", "vowel", "end", "shape", "join", "link", "order",
            "place", "man", "woman", "god"]))
        for i, name in enumerate(block):
            folder.write("words.txt", "\n".join(
                text[:at + 1 + i] + text[at + 2 + i:]))
            with self.assertRaisesRegex(
                    ContentError, "words.txt:%d: the stock 'river' has no '%s'"
                    % (at + 1, name)):
                folder.load()

    def test_a_change_of_the_wrong_form(self):
        for new in ("k-to-kh:k>kh", "k-to-kh:k:_", "k-to-kh:k>kh:V",
                    "k-to-kh:k>kh:X_", "k-to-kh:k>:_", "k-to-kh:>kh:_",
                    "k-to-kh:kkh:_", "k-to-kh:V>-:_", "K to kh:k>kh:_"):
            self.refuse("words.txt", "shift:k-to-kh:k>kh:_", "shift:" + new,
                        "")

    def test_the_same_id_twice(self):
        self.refuse("words.txt", "stock:hills", "stock:river", "given twice",
                    self.line_of("stock:hills"))
        self.refuse("words.txt", "sense:quay tower", "sense:quay quay",
                    "given twice")
        self.refuse("words.txt", "more:gate wall", "more:gate well",
                    "given twice")
        self.refuse("words.txt", "shift:kh-to-h:", "shift:k-to-kh:",
                    "given twice", self.line_of("shift:kh-to-h:"))
        self.refuse("words.txt", "head:heart:tower:", "head:heart:landing:",
                    "given twice", self.line_of("head:heart:tower:"))
        self.refuse("words.txt", "near:b:", "near:p:", "given twice",
                    self.line_of("near:b:"))
        self.refuse("words.txt", "link:a\n", "link:a\nlink:a\n",
                    "given twice", self.line_of("link:a") + 1)
        self.refuse("words.txt", "start:b2 d3", "start:b2 b3", "twice")

    def line_of(self, start):
        with open(os.path.join(helpers.REAL, "words.txt")) as f:
            for number, line in enumerate(f, 1):
                if line.startswith(start):
                    return number
        self.fail(start)

    def test_other_faults(self):
        self.refuse("words.txt", "order:head-first", "order:any", "order")
        self.refuse("words.txt", "shape:CVC4", "shape:CXC4", "shape")
        self.refuse("words.txt", "shape:CVC4", "shape:CVC", "weight")
        self.refuse("words.txt", "head:heart:landing:quay",
                    "head:heart:landing:gate", "core sense")
        self.refuse("words.txt", "person:gift", "person:nobody", "sense")
        self.refuse("words.txt", "sample:river", "sample:nobody", "sense")
        self.refuse("words.txt", "link:a", "lynk:a", "unknown line")
        self.refuse("blocked.txt", "near:", "neer:", "unknown line")

    def test_what_the_other_files_ask_of_them(self):
        self.refuse("39-tongue.txt", "option:k-to-kh:1", "option:k-to-q:1",
                    "no shift 'k-to-q'")
        folder = helpers.Folder(self, copy_of=helpers.REAL)
        text = folder.read("words.txt")
        folder.write("words.txt", text.replace(
            "shift:p-to-f:p>f:_", "shift:p-to-f:p>f:_\nshift:new:p>v:_"))
        with self.assertRaisesRegex(ContentError, "39-tongue.txt:[0-9]+: "
                                    "'law' lacks the shift 'new'"):
            folder.load()
        folder.write("words.txt", text.replace(
            "head:heart:fold:fold goat\n", ""))
        with self.assertRaisesRegex(ContentError, "27-heart.txt:[0-9]+: "
                                    ".*no 'head' for heart = fold"):
            folder.load()

    def test_one_file_without_the_other(self):
        for gone, left in (words.FILES, words.FILES[::-1]):
            folder = helpers.Folder(self, copy_of=helpers.REAL)
            os.remove(folder.file(gone))
            with self.assertRaisesRegex(ContentError, "%s:[0-9]+: there is no "
                                        "%s" % (left, gone)):
                folder.load()

    def test_the_words_are_rules(self):
        """A file made with other words is made with other content."""
        real = helpers.real_content()
        for name, old, new in (
                ("words.txt", "start:b2 d3", "start:b2 d4"),
                ("blocked.txt", "near:marduk", "near:marduq")):
            folder = helpers.Folder(self, copy_of=helpers.REAL)
            text = folder.read(name)
            self.assertIn(old, text)
            folder.write(name, text.replace(old, new, 1))
            self.assertNotEqual(folder.load().rules, real.rules)


class Portable(unittest.TestCase):
    FILES = ("names.py", "words.py", "data/words.txt", "data/blocked.txt",
             "data/39-tongue.txt", "data/45-name.txt", "tests/marks.py",
             "tests/test_names.py", "tests/test_by_hand.py",
             "tests/test_shown.py", "tests/data/" + FIXTURE)

    def test_no_fractions_no_other_chance_and_no_loop_over_a_set(self):
        for name in ("names.py", "words.py"):
            tree = ast.parse(code(name))
            loops = []
            for node in ast.walk(tree):
                if isinstance(node, ast.Constant):
                    self.assertNotIsInstance(node.value, float, name)
                self.assertFalse(isinstance(node, ast.BinOp) and isinstance(
                    node.op, ast.Div), name)
                if isinstance(node, (ast.Import, ast.ImportFrom)):
                    for part in [getattr(node, "module", None)] + [
                            a.name for a in node.names]:
                        self.assertNotIn(part, ("random", "math"))
                if isinstance(node, (ast.For, ast.comprehension)):
                    loops.append(node.iter)
            self.assertGreater(len(loops), 20)
            made = [ast.unparse(node.targets[0]) for node in ast.walk(tree)
                    if isinstance(node, ast.Assign) and any(
                        isinstance(n, (ast.Set, ast.SetComp)) or getattr(
                            n, "id", "") in ("set", "frozenset")
                        for n in ast.walk(node.value))]
            made = [m for m in made if not m.startswith("(")] + ["taken"]
            for loop in loops:
                for node in ast.walk(loop):
                    self.assertNotIsInstance(node, (ast.Set, ast.SetComp))
                    self.assertNotIn(getattr(node, "id", ""),
                                     ("set", "frozenset"))
                    if isinstance(node, (ast.Name, ast.Attribute)):
                        self.assertNotIn(ast.unparse(node), made)

    def test_ascii_and_short_lines(self):
        for name in self.FILES:
            text = code(name)
            self.assertTrue(text.isascii(), name)
            self.assertLess(max(map(len, text.split("\n"))), 200, name)

    def test_the_lists_the_code_reads_are_the_files_own(self):
        table = helpers.real_content().words
        self.assertEqual(len(table.sample), 24)
        for sense in table.sample:
            self.assertIn(sense, table.core + table.more)


if __name__ == "__main__":
    unittest.main()
