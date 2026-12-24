"""The walk over combinations, on traits of the real content. It takes long,
so it is a module of its own, to run beside the others."""
import unittest

from histgen import content as content_module
from histgen.tests import helpers
from histgen.tests.test_walk import Comparing


class RealTraits(Comparing, unittest.TestCase):
    def test_real_traits(self):
        content = content_module.load(helpers.REAL)
        for kind, name in (("city", "walls"), ("city", "guards"),
                           ("city", "archive"), ("god", "domain")):
            full, short, empty = self.compare(content,
                                              content.trait(kind, name))
            self.assertLessEqual(short, full)
            self.assertEqual(empty, [])


if __name__ == "__main__":
    unittest.main()
