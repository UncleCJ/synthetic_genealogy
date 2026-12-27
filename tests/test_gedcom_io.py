"""gedcom_io on a made-up tree: unlinked people are left out by default."""
import tempfile
import unittest
from pathlib import Path

from sg.common import identity
from sg.readers import gedcom_io

# Main tree: I1 child of I2 + I3, I1 married to I4 (married in), I5 adopted
# by I2 + I3. Island (a hypothesis): I6 child of I7, plus I8 with no family.
TREE = """0 HEAD
0 @I1@ INDI
1 NAME Anna /Test/
1 RIN MH:I1
1 FAMC @F1@
1 FAMS @F2@
0 @I2@ INDI
1 NAME Bo /Test/
1 FAMS @F1@
0 @I3@ INDI
1 NAME Cia /Prov/
1 SEX F
1 FAMS @F1@
0 @I4@ INDI
1 NAME Dag /Gift/
1 FAMS @F2@
0 @I5@ INDI
1 NAME Eva /Adopt/
1 FAMC @F1@
2 PEDI adopted
0 @I6@ INDI
1 NAME Fia /Ö/
1 FAMC @F3@
0 @I7@ INDI
1 NAME Gun /Ö/
1 FAMS @F3@
0 @I8@ INDI
1 NAME Hans /Ensam/
0 @F1@ FAM
1 HUSB @I2@
1 WIFE @I3@
1 CHIL @I1@
1 CHIL @I5@
0 @F2@ FAM
1 HUSB @I4@
1 WIFE @I1@
0 @F3@ FAM
1 WIFE @I7@
1 CHIL @I6@
0 @S1@ SOUR
1 TITL A source
0 TRLR
"""


class Unlinked(unittest.TestCase):
    def setUp(self):
        self.path = Path(tempfile.mkdtemp()) / "tree.ged"
        self.path.write_text(TREE, encoding="utf-8")

    def test_default_drops_islands(self):
        recs = gedcom_io.parse(self.path, root="MH:I1")
        xrefs = {r["xref"] for r in recs}
        self.assertEqual(xrefs & {"@I6@", "@I7@", "@I8@", "@F3@"}, set())
        self.assertLessEqual({"@I1@", "@I2@", "@I3@", "@I4@", "@I5@", "@F1@", "@F2@", "@S1@"}, xrefs)
        self.assertIn(None, xrefs)                     # HEAD and TRLR stay

    def test_keep_unlinked(self):
        recs = gedcom_io.parse(self.path, keep_unlinked=True)
        self.assertEqual(sum(r["tag"] == "INDI" for r in recs), 8)

    def test_root_picks_the_part(self):
        recs = gedcom_io.parse(self.path, root="@I6@")
        self.assertEqual({r["xref"] for r in recs if r["tag"] == "INDI"}, {"@I6@", "@I7@"})

    def test_largest_part_without_root(self):
        tree = gedcom_io.Tree(self.path)
        self.assertEqual(set(tree.people), {"@I1@", "@I2@", "@I3@", "@I4@", "@I5@"})
        self.assertEqual(tree.unlinked, ["@I6@", "@I7@", "@I8@"])
        self.assertEqual(tree.lineage("MH:I1", "@I3@"), ["M"])

    def test_options(self):
        self.assertEqual(gedcom_io.options({"gedcom": {"proband": "MH:I1"}}),
                         dict(keep_unlinked=False, root="MH:I1", names={}))
        self.assertTrue(gedcom_io.options({"gedcom": {"keep_unlinked": True}})["keep_unlinked"])


class DonorDates(unittest.TestCase):
    def test_could_have_tested(self):
        ok = gedcom_io.could_be_donor
        ev = lambda y: {"year": y}
        self.assertFalse(ok({"birth": ev(1825), "death": ev(1874)}))
        self.assertFalse(ok({"birth": ev(1905)}))              # 102 in 2007, no death given
        self.assertFalse(ok({"birth": ev(2022)}, until=2021))  # born after the export
        self.assertTrue(ok({"birth": ev(1924), "death": ev(2020)}))  # sample before death
        self.assertTrue(ok({"birth": ev(1968)}))
        self.assertTrue(ok({"birth": None, "death": None}))


# A tree to join match names to: G and H have three children. S carries a
# surname of two words (maiden plus married), T an accent a vendor may
# drop, U a patronymic surname and three given names.
JOIN_TREE = """0 HEAD
0 @G@ INDI
1 NAME Bo /Example/
1 SEX M
1 BIRT
2 DATE 1940
1 FAMS @F1@
0 @H@ INDI
1 NAME Cia /Example/
1 SEX F
1 BIRT
2 DATE 1942
1 FAMS @F1@
0 @S@ INDI
1 NAME Maja Karin /Berg Lind/
1 RIN MH:S
1 SEX F
1 BIRT
2 DATE 1965
1 FAMC @F1@
0 @T@ INDI
1 NAME Elsa /Nor\u00e9n/
1 SEX F
1 BIRT
2 DATE 1972
1 FAMC @F1@
0 @U@ INDI
1 NAME Anna Clara Linnea /Persson/
1 SEX F
1 BIRT
2 DATE 2002
1 FAMC @F1@
0 @F1@ FAM
1 HUSB @G@
1 WIFE @H@
1 CHIL @S@
1 CHIL @T@
1 CHIL @U@
0 TRLR
"""


def joined(names):
    """{match name: (tree label, how)} for matches_in_tree on JOIN_TREE."""
    import pandas as pd
    path = Path(tempfile.mkdtemp()) / "join.ged"
    path.write_text(JOIN_TREE, encoding="utf-8")
    tree = gedcom_io.Tree(path)
    placed = pd.DataFrame([dict(match=n, platform="FTDNA", match_key=n.lower(),
                                subject="s", shared_cM=20.0, placement="") for n in names])
    hits = gedcom_io.matches_in_tree(tree, tree.id("MH:S"), placed)
    return {r.match: (r.person, r.how) for r in hits.itertuples()}


class NameJoin(unittest.TestCase):
    """A vendor shows one name for a person the tree may name at length."""

    @classmethod
    def setUpClass(cls):
        cls.hits = joined(["Maja Karin Berg Lind", "Maja Lind", "Maja Berg",
                           "Elsa Noren", "Anna Persson", "Karin Lind", "Maja Ek"])

    def test_the_whole_name_is_the_firm_join(self):
        self.assertEqual(self.hits["Maja Karin Berg Lind"][1], "full name")
        self.assertEqual(self.hits["Elsa Noren"][1], "full name")   # the accent folded away

    def test_one_word_of_a_double_surname_joins(self):
        for name in ("Maja Lind", "Maja Berg"):
            self.assertIn("Berg Lind", self.hits[name][0])
            self.assertEqual(self.hits[name][1], "short name")

    def test_a_middle_name_alone_is_not_a_join(self):
        # dropping the first name as well would double the ambiguous hits
        self.assertNotIn("Karin Lind", self.hits)

    def test_a_surname_the_tree_does_not_carry_joins_to_nobody(self):
        self.assertNotIn("Maja Ek", self.hits)

    def test_a_first_name_and_a_patronymic_is_the_weak_join(self):
        self.assertEqual(self.hits["Anna Persson"][1], "short name")
        self.assertTrue(identity.common_surname("Anna Persson"))
        self.assertFalse(identity.common_surname("Maja Lind"))


if __name__ == "__main__":
    unittest.main()


class DisplayNames(unittest.TestCase):
    def setUp(self):
        self.path = Path(tempfile.mkdtemp()) / "tree.ged"
        self.path.write_text(TREE, encoding="utf-8")

    def test_display_name_first_tree_name_kept(self):
        cfg = {"people": {"anna": {"mh": "I1", "display": "Anna /Ek/"},
                          "bo": {"mh": "@I2@"}}}
        names = gedcom_io.display_names(cfg)
        self.assertEqual(names, {"I1": "Anna /Ek/"})
        tree = gedcom_io.Tree(self.path, root="MH:I1", names=names)
        p = tree.people[tree.id("MH:I1")]
        self.assertEqual((p["given"], p["surname"]), ("Anna", "Ek"))
        recs = gedcom_io.parse(self.path, keep_unlinked=True, names=names)
        anna = next(r for r in recs if r["xref"] == "@I1@")
        self.assertEqual([s["value"] for s in anna["sub"] if s["tag"] == "NAME"],
                         ["Anna /Ek/", "Anna /Test/"])
