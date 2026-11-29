"""The evidence ladder for parent links (sg/records/relations.py), on made-up people."""
import tempfile
import unittest
from pathlib import Path

from sg.records import relations
from sg.views import worklistview

PARENTS = {"kid": ("dad", "mum"), "dad": ("gf", "gm"), "mum": ("mf", None)}


def check(pid, vol, page, image, verdict="row found"):
    return (pid, vol, page), ("V1", image, verdict)


class Levels(unittest.TestCase):
    def setUp(self):
        self.checks = dict([check("kid", "Ex A I/1", "10", "12"), check("dad", "Ex A I/1", "10", "12"),
                            check("mum", "Ex A I/1", "10", "12", "farm read"),
                            check("dad", "Ex A I/2", "5", "7"), check("gf", "Ex A I/2", "5", "7", "unsure")])
        self.hand = [{"child": "mum", "parents": ["mf"], "status": "seen", "source": "Ex C:1 p. 3", "by": "AB", "date": "2026-01-01"}]

    def test_ladder(self):
        lv = relations.levels(PARENTS, self.checks, self.hand, birth_cited={"dad"})
        self.assertEqual(lv[("kid", "dad")][0], "machine")
        self.assertIn("Ex A I/1 p. 10", lv[("kid", "dad")][1])
        self.assertEqual(lv[("kid", "mum")][0], "cited")       # same page cited, her row not read
        self.assertEqual(lv[("dad", "gf")][0], "cited")        # his birth is cited
        self.assertEqual(lv[("mum", "mf")], ("seen", "Ex C:1 p. 3 (AB, 2026-01-01)"))
        self.assertNotIn(("mum", None), lv)

    def test_tree_only(self):
        self.assertEqual(relations.levels(PARENTS, {})[("dad", "gm")], ("tree", ""))

    def test_above(self):
        self.assertEqual(relations.above(PARENTS, "kid"), 5)
        self.assertEqual([c for c, _, _ in relations.ancestors(PARENTS, "kid")], ["F", "M", "FF", "FM", "MF"])

    def test_hand_kept_follows_successors(self):
        with tempfile.TemporaryDirectory() as d:
            notes = Path(d) / "notes"
            notes.mkdir()
            (notes / "successors.tsv").write_text("MH:I1\tMH:I9\tyes\t1\tx\ta→b\t2026-01-01\n", encoding="utf-8")

            class DataDir:
                def layer(self, _):
                    return notes
            out = relations.hand_kept({"data_dir": DataDir(), "relation": [{"child": "MH:I1", "parent": "MH:I2"}]})
            self.assertEqual((out[0]["child"], out[0]["parents"], out[0]["status"]), ("MH:I9", ["MH:I2"], "seen"))
            with self.assertRaises(SystemExit):
                relations.hand_kept({"relation": [{"child": "a", "parent": "b", "status": "maybe"}]})

    def test_link_tasks(self):
        people = {k: {"name": k.title() + " Example", "kin": "ancestor", "born": 1800} for k in ("dad", "mum", "gf", "gm", "mf")}
        people["kid"] = {"name": "Kid Example", "kin": "self"}
        people["sis"] = {"name": "Sis Example", "kin": "relative"}
        lv = relations.levels(PARENTS, self.checks, self.hand)
        tasks = worklistview.link_tasks(people, {**PARENTS, "sis": ("dad", "mum")}, lv)
        self.assertNotIn("sis", {t[0] for t in tasks})          # an ancestor's sibling: no task
        what = {t[8] for t in tasks}
        self.assertIn("father Dad Example: machine", what)
        self.assertNotIn("mother Mf Example: seen", {t[8] for t in tasks})     # read by hand: no task
        dad = next(t for t in tasks if t[8].startswith("father Dad"))
        self.assertIn("2 ancestors above Dad", dad[11])
        self.assertTrue(all(t[5] == "link" for t in tasks))


if __name__ == "__main__":
    unittest.main()
