"""A match the tree places at a known lineage code names the side of the
segments shared with that match itself (match_placement.sides_from_tree).
Unlike a relative's path this needs no export of theirs, so a one-letter
code — a half-sibling's "F" — earns its keep here and nowhere else.
Synthetic rows only."""

import sys
import unittest
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sg.genetics import match_placement as mp  # noqa: E402


def segs(rows):
    return pd.DataFrame(rows, columns=["match_key", "match", "chrom", "start", "end", "cM"])


class TreeSide(unittest.TestCase):
    def setUp(self):
        t = segs([("h", "Half Sibling", "1", 10e6, 30e6, 20),
                  ("c", "Known Cousin", "2", 10e6, 30e6, 20),
                  ("u", "Unknown", "3", 10e6, 30e6, 20),
                  ("x", "Clashing", "4", 10e6, 30e6, 20),
                  ("h", "Half Sibling", "X", 10e6, 30e6, 20)])
        t = t.assign(parent=["", "", "", "M", ""], parent_reason="")
        self.kit = dict(subject="t", segs=t)
        self.codes = {"h": "F", "c": "MMF", "x": "F"}

    def test_one_letter_code_names_the_side(self):
        mp.sides_from_tree(self.kit, self.codes)
        o = self.kit["segs"]
        row = o[(o.match_key == "h") & (o.chrom == "1")].iloc[0]
        self.assertEqual(row.parent, "F")
        self.assertEqual(row.relative_gp, "")       # "F" cannot name a grandparent
        self.assertIn("Half Sibling", row.parent_reason)

    def test_deeper_code_names_the_grandparent_too(self):
        mp.sides_from_tree(self.kit, self.codes)
        row = self.kit["segs"].set_index("match_key").loc["c"]
        self.assertEqual((row.parent, row.relative_gp), ("M", "MM"))

    def test_a_match_the_tree_does_not_place_is_left_alone(self):
        mp.sides_from_tree(self.kit, self.codes)
        row = self.kit["segs"].set_index("match_key").loc["u"]
        self.assertEqual((row.parent, row.parent_reason), ("", ""))

    def test_an_earlier_rule_wins_and_the_clash_is_noted(self):
        mp.sides_from_tree(self.kit, self.codes)
        row = self.kit["segs"].set_index("match_key").loc["x"]
        self.assertEqual(row.parent, "M")           # not overwritten by "F"
        self.assertIn("the tree puts", row.parent_reason)

    def test_the_x_chromosome_is_left_alone(self):
        mp.sides_from_tree(self.kit, self.codes)
        o = self.kit["segs"]
        self.assertEqual(o[o.chrom == "X"].iloc[0].parent, "")

    def test_no_codes_changes_nothing(self):
        before = self.kit["segs"].parent.tolist()
        mp.sides_from_tree(self.kit, {})
        self.assertEqual(self.kit["segs"].parent.tolist(), before)


if __name__ == "__main__":
    unittest.main()
