"""Trait painting (sg/genetics/traits.py) on hand-made siblings."""
import os
import sys
import unittest

import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from sg.genetics import traits as tr  # noqa: E402

AL = ("G", "A")
LAB = {("a", "F"): "FF", ("a", "M"): "MF",
       ("b", "F"): "FM", ("b", "M"): "MF",
       ("c", "F"): "FF", ("c", "M"): "MM"}


class TestDeduce(unittest.TestCase):
    def test_all_four_from_siblings(self):
        # FF=G, FM=A, MF=G, MM=A
        sibs = {"a": ("G", "G"), "b": ("A", "G"), "c": ("G", "A")}
        self.assertEqual(tr.deduce(sibs, LAB, AL), dict(FF="G", FM="A", MF="G", MM="A"))

    def test_untransmitted_copy_stays_open(self):
        lab = {k: ("FF" if k[1] == "F" else v) for k, v in LAB.items()}   # nobody got FM
        sibs = {"a": ("G", "G"), "b": ("G", "G"), "c": ("G", "A")}
        self.assertEqual(tr.deduce(sibs, lab, AL), dict(FF="G", FM=None, MF="G", MM="A"))

    def test_mother_settles_maternal_side(self):
        lab = {**LAB, ("c", "M"): "MF"}                     # nobody got MM
        sibs = {"a": ("G", "A"), "b": ("A", "A"), "c": ("G", "A")}
        self.assertEqual(tr.deduce(sibs, lab, AL)["MM"], None)
        self.assertEqual(tr.deduce(sibs, lab, AL, mother=("A", "G"))["MM"], "G")

    def test_unpainted_copy_tries_both(self):
        lab = {**LAB, ("b", "F"): None}
        sibs = {"a": ("G", "G"), "b": ("A", "G"), "c": ("G", "A")}
        # b's A must come from FM (FF is G, seen in a and c)
        self.assertEqual(tr.deduce(sibs, lab, AL)["FM"], "A")

    def test_conflict(self):
        sibs = {"a": ("G", "G"), "c": ("A", "A")}             # share FF, yet differ
        self.assertIsNone(tr.deduce(sibs, LAB, AL))


class TestOrient(unittest.TestCase):
    def test_flip_and_palindrome(self):
        self.assertEqual(tr.orient({"a": ("C", "T")}, ("G", "A")), ({"a": ("G", "A")}, "flipped"))
        self.assertEqual(tr.orient({"a": ("C", "G")}, ("C", "G"))[1], "palindromic")
        self.assertEqual(tr.orient({"a": ("C", "T")}, ("C", "G"))[1], "mismatch")


class TestPainting(unittest.TestCase):
    def test_painting_at(self):
        segs = pd.DataFrame([dict(subject="a", chrom="15", start=100, end=200, parent="F", lineage="FM")])
        p = tr.painting_at(segs, "15", 150, ["a"])
        self.assertEqual((p[("a", "F")], p[("a", "M")]), ("FM", None))

    def test_table_reads(self):
        t = tr.load_table()
        self.assertTrue(t.rsid.str.startswith("rs").all())
        self.assertFalse(t.isna().any().any())


class TestPlain(unittest.TestCase):
    def test_every_value_kept_and_worded(self):
        table = tr.load_table()
        rows = pd.DataFrame([dict(rsid="rs12913832", gene="HERC2", trait="eye colour", chrom="15", pos=1,
                                  effect_allele="G", a="AG", FF="G", FM="A", MF="", MM="", note="")])
        rows["pos"] = rows.pos.astype("Int64")
        p = tr.plain(rows, table, {"a": "Anna"}, {"FF": "farfar", "FM": "farmor", "MF": "morfar", "MM": "mormor"})
        r = p.iloc[0]
        self.assertEqual((r["Anna: letters"], r["Anna: copies of the variant"]), ("AG", 1))
        self.assertIn("green or hazel", r["Anna: suggests"])
        self.assertEqual((r["farfar passed down"], r["farmor passed down"], r["morfar passed down"]),
                         ("G (the variant)", "A (not the variant)", "not known"))
        self.assertIn("## Eye colour", tr.markdown(p, ["Anna"], ["farfar", "farmor", "morfar", "mormor"]))


if __name__ == "__main__":
    unittest.main()
