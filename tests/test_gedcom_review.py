"""gedcom_audit's tree review on a made-up tree from no particular vendor:
duplicate people across Finnish and Swedish name forms, namesake siblings
left out, and dates that cannot all be right."""
import tempfile
import unittest
from pathlib import Path

from sg.readers import gedcom_audit
from sg.readers import gedcom_io


def indi(x, name, sex, birth=None, death=None, extra=""):
    s = f"0 @{x}@ INDI\n1 NAME {name}\n1 SEX {sex}\n"
    for tag, d in (("BIRT", birth), ("DEAT", death)):
        if d:
            s += f"1 {tag}\n2 DATE {d}\n"
    return s + extra


def fam(x, h, w, kids, marr=None):
    s = f"0 @{x}@ FAM\n" + (f"1 HUSB @{h}@\n" if h else "") + (f"1 WIFE @{w}@\n" if w else "")
    s += f"1 MARR\n2 DATE {marr}\n" if marr else ""
    return s + "".join(f"1 CHIL @{c}@\n" for c in kids)


# P and M have J1 (Johan, died 1841) and J2 (Johan, born 1843): namesakes.
# D1 "Juho Matinpoika" and D2 "Johan Mattsson" are one man entered twice,
# each with a father named alike (F1 Matti, F2 Mats). W1 "Kaisa /Aho/"
# and W2 "Katarina /Berg/" married to an Aho: maiden and married name.
# X has every date wrong.
TREE = ("0 HEAD\n"
        + indi("P", "Per /Ek/", "M", "1810") + indi("M", "Anna /Ek/", "F", "1812")
        + indi("J1", "Johan /Persson/", "M", "1838", "1841") + indi("J2", "Johan /Persson/", "M", "1843")
        + indi("F1", "Matti /Aho/", "M", "1780") + indi("F2", "Mats /Aho/", "M", "1781")
        + indi("D1", "Juho Matinpoika /Aho/", "M", "3 MAY 1805", "1870")
        + indi("D2", "Johan /Mattsson/", "M", "3 MAY 1805", "1871")
        + indi("H", "Olli /Aho/", "M", "1800") + indi("W1", "Kaisa /Aho/", "F", "EST 1802")
        + indi("W2", "Katarina /Berg/", "F", "1802")
        + indi("X", "Erik /Lind/", "M", "1900", "1890",
               "1 CHR\n2 DATE 1899\n1 OCCU\n2 DATE Torpare\n1 RESI\n2 DATE 31 FEB 1895\n")
        + indi("Y", "Erik /Lund/", "M", "1800", "1850", "1 RESI\n2 DATE 1860\n1 BURI\n2 DATE 1849\n")
        + fam("U1", "P", "M", ["J1", "J2"]) + fam("U2", "F1", None, ["D1"]) + fam("U3", "F2", None, ["D2"])
        + fam("U4", "H", "W2", [], "1820") + fam("U5", "Y", None, [], "1855")
        + "0 TRLR\n")


class Review(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.path = Path(tempfile.mkdtemp()) / "t.ged"
        cls.path.write_text(TREE, encoding="utf-8")
        cls.t = gedcom_io.Tree(cls.path, keep_unlinked=True)
        cls.pairs = {(i, j): (s, why) for s, i, j, why in gedcom_audit.duplicates(cls.t, floor=2.5)}
        recs = gedcom_io.parse(cls.path, keep_unlinked=True)
        cls.bad = [(x, why) for x, _, why in gedcom_audit.incoherent(recs, cls.t)]

    def test_forms_and_patronymics(self):
        self.assertEqual(gedcom_audit._canon("Juho"), gedcom_audit._canon("Johannes"))
        self.assertEqual(gedcom_audit._skey("Juhonpoika"), gedcom_audit._skey("Johansson"))
        self.assertEqual(gedcom_audit._skey("Matintytär"), gedcom_audit._skey("Mattsdotter"))

    def test_one_man_twice(self):
        s, why = self.pairs[("@D1@", "@D2@")]
        self.assertIn("birth date same", why)
        self.assertIn("parent named alike", why)

    def test_namesake_siblings_left_out(self):
        self.assertNotIn(("@J1@", "@J2@"), self.pairs)

    def test_maiden_and_married_name(self):
        self.assertIn("maiden/married name", self.pairs[("@W1@", "@W2@")][1])

    def test_incoherent_dates(self):
        why = [w for x, w in self.bad if x == "@X@"]
        self.assertTrue(any(w.startswith("death") for w in why))
        self.assertTrue(any("OCCU date has no year" in w for w in why))
        self.assertTrue(any("no such day" in w for w in why))
        y = [w for x, w in self.bad if x == "@Y@"]
        self.assertTrue(any(w.startswith("RESI 1860 after the death") for w in y))
        self.assertTrue(any(w.startswith("BURI 1849 before the death") for w in y))
        self.assertTrue(any("married after" in w for x, w in self.bad if x == "@U5@"))

    def test_no_myheritage_noise(self):
        out = gedcom_audit.audit(self.path)
        self.assertNotIn("people without a MyHeritage ID", out)
        self.assertTrue(all("@" in x for x in out["possible duplicate people (scored, best first)"]))


if __name__ == "__main__":
    unittest.main()
