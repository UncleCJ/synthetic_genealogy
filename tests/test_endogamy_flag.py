"""A branch declared endogamous stops the cM test rejecting a name join
for sharing too much through it, and nothing else
(relationship_check.suspect_endogamy, contradicted's `ceiling`).
Synthetic distributions only."""

import sys
import unittest
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sg.genetics import relationship_check as rc  # noqa: E402

CFG = {"endogamy": [{"lineage": "MF", "note": "they intermarry"}]}


class Declaring(unittest.TestCase):
    def test_the_branch_and_everything_under_it(self):
        self.assertEqual(rc.suspect_endogamy(CFG, "MF"), "MF")
        self.assertEqual(rc.suspect_endogamy(CFG, "MFFMF"), "MF")

    def test_other_branches_are_untouched(self):
        self.assertEqual(rc.suspect_endogamy(CFG, "MM"), "")
        self.assertEqual(rc.suspect_endogamy(CFG, "F"), "")
        self.assertEqual(rc.suspect_endogamy(CFG, "M"), "")   # above the flag

    def test_no_entries_declares_nothing(self):
        self.assertEqual(rc.suspect_endogamy({}, "MFFM"), "")


class Suppressing(unittest.TestCase):
    def setUp(self):
        self.d = {(4, 2, False): (np.array([7.0] + list(range(60, 560, 5))), None)}
        self.steps = (2, 4, False)

    def test_sharing_too_much_is_excused(self):
        self.assertTrue(rc.contradicted(self.d, self.steps, 5000)[0])
        self.assertFalse(rc.contradicted(self.d, self.steps, 5000, ceiling=False)[0])

    def test_sharing_too_little_is_still_caught(self):
        # unknown extra paths only ever ADD cM, so they excuse nothing here
        self.assertTrue(rc.contradicted(self.d, self.steps, 3, ceiling=False)[0])

    def test_inside_the_band_is_unaffected_either_way(self):
        self.assertFalse(rc.contradicted(self.d, self.steps, 200)[0])
        self.assertFalse(rc.contradicted(self.d, self.steps, 200, ceiling=False)[0])


if __name__ == "__main__":
    unittest.main()
