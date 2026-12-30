"""One ancestor's page, on made-up segments (ancestor_view(1))."""
import unittest

import pandas as pd

from sg.common import intervals as iv
from sg.views import ancestor_view as av


def seg(subject, match, chrom, start, end, cM, gp="FF"):
    return dict(subject=subject, match=match, chrom=chrom, start=start, end=end, cM=cM,
                grandparent=gp)


def frame(rows):
    return pd.DataFrame(rows, columns=["subject", "match", "chrom", "start", "end", "cM", "grandparent"])


MAP = iv.GeneticMap.flat()          # 1 cM per Mb, so positions read as cM


def blocks(rows, chrom="1", posterior=0.95):
    """Copy-model blocks: (subject, lineage, start_cm, end_cm[, model])."""
    return pd.DataFrame([dict(subject=r[0], lineage=r[1], start_cm=r[2], end_cm=r[3],
                              chrom=chrom, posterior=posterior,
                              model=r[4] if len(r) > 4 else "siblings") for r in rows])


class Here(unittest.TestCase):
    def test_keeps_only_this_ancestor_s_segments(self):
        s = av.here(frame([seg("anna", "m1", "1", 0, 10_000_000, 10),
                           seg("anna", "m2", "1", 0, 10_000_000, 10, gp="MM")]), "FF")
        self.assertEqual(list(s.match), ["m1"])

    def test_drops_segments_under_the_placement_floor(self):
        s = av.here(frame([seg("anna", "m1", "1", 0, 10_000_000, 10),
                           seg("anna", "m2", "1", 0, 2_000_000, 2)]), "FF")
        self.assertEqual(list(s.match), ["m1"])

    def test_drops_the_x_chromosome(self):
        s = av.here(frame([seg("anna", "m1", "X", 0, 10_000_000, 10)]), "FF")
        self.assertEqual(len(s), 0)


class Footprint(unittest.TestCase):
    def test_two_matches_overlapping_make_one_stretch(self):
        s = av.here(frame([seg("anna", "m1", "1", 0, 30_000_000, 30),
                           seg("anna", "m2", "1", 10_000_000, 40_000_000, 30)]), "FF")
        fp = av.footprint(s, MAP)
        self.assertTrue(len(fp))
        self.assertEqual(fp.depth.max(), 2)
        self.assertEqual(set(fp.iloc[fp.depth.argmax()].members), {"m1", "m2"})

    def test_a_lone_match_is_no_stretch(self):
        s = av.here(frame([seg("anna", "m1", "1", 0, 30_000_000, 30)]), "FF")
        self.assertEqual(len(av.footprint(s, MAP)), 0)

    def test_matches_on_different_donors_do_not_share_a_stretch(self):
        s = av.here(frame([seg("anna", "m1", "1", 0, 30_000_000, 30),
                           seg("bo", "m2", "1", 0, 30_000_000, 30)]), "FF")
        self.assertEqual(len(av.footprint(s, MAP)), 0)

    def test_the_deepest_stretch_is_where_they_all_sit(self):
        rows = [seg("anna", f"m{i}", "1", 10_000_000, 40_000_000, 30) for i in range(4)]
        rows.append(seg("anna", "far", "1", 60_000_000, 90_000_000, 30))
        fp = av.footprint(av.here(frame(rows), "FF"), MAP)
        self.assertEqual(fp.depth.max(), 4)


class TheCut(unittest.TestCase):
    def rows(self):
        """m0 the largest, each a cM smaller, none under the 7 cM floor."""
        return [seg("anna", f"m{i}", "1", 0, (10 - i) * 1_000_000, 10 - i) for i in range(4)]

    def test_it_keeps_the_largest(self):
        s = av.top_matches(av.here(frame(self.rows()), "FF"), 2)
        self.assertEqual(sorted(s.match.unique()), ["m0", "m1"])

    def test_a_cut_wider_than_the_set_keeps_everyone(self):
        s = av.here(frame(self.rows()), "FF")
        self.assertEqual(av.top_matches(s, 99).match.nunique(), s.match.nunique())


class Reach(unittest.TestCase):
    def test_the_ceiling_counts_positions_not_shares_of_dna(self):
        """A grandparent gives a quarter of the DNA but covers half the
        positions, the other copy there coming from the other side."""
        one = av.reach(av.here(frame([seg("anna", "m1", "1", 0, 10_000_000, 10)]), "FF"), MAP, 3500)
        two = av.reach(av.here(frame([seg("anna", "m1", "1", 0, 10_000_000, 10),
                                      seg("bo", "m2", "2", 0, 10_000_000, 10)]), "FF"), MAP, 3500)
        self.assertAlmostEqual(one["ceiling"], 0.5, places=6)
        self.assertAlmostEqual(two["ceiling"], 0.75, places=6)

    def test_overlapping_donors_do_not_count_a_place_twice(self):
        r = av.reach(av.here(frame([seg("anna", "m1", "1", 0, 10_000_000, 10),
                                    seg("bo", "m2", "1", 0, 10_000_000, 10)]), "FF"), MAP, 3500)
        self.assertAlmostEqual(r["union"], 10, places=3)
        self.assertAlmostEqual(r["best"], 10, places=3)

    def test_a_second_donor_elsewhere_widens_the_union(self):
        r = av.reach(av.here(frame([seg("anna", "m1", "1", 0, 10_000_000, 10),
                                    seg("bo", "m2", "2", 0, 10_000_000, 10)]), "FF"), MAP, 3500)
        self.assertAlmostEqual(r["union"], 20, places=3)
        self.assertAlmostEqual(r["best"], 10, places=3)

    def test_nothing_placed_is_not_an_error(self):
        self.assertEqual(av.reach(av.here(frame([]), "FF"), MAP, 3500)["donors"], 0)


class Carried(unittest.TestCase):
    def test_sums_the_blocks_of_one_code(self):
        c = av.carried(blocks([("anna", "FF", 0, 50), ("anna", "FF", 60, 70),
                               ("anna", "MM", 0, 90)]), "FF")
        self.assertAlmostEqual(float(c.cM.iloc[0]), 60)

    def test_a_position_two_models_paint_is_counted_once(self):
        c = av.carried(blocks([("anna", "FF", 0, 50, "siblings"), ("anna", "FF", 0, 50, "single")]), "FF")
        self.assertAlmostEqual(float(c.cM.iloc[0]), 50)

    def test_the_sibling_model_wins_where_a_donor_has_both(self):
        c = av.carried(blocks([("anna", "FF", 0, 30, "siblings"), ("anna", "FF", 0, 90, "single")]), "FF")
        self.assertAlmostEqual(float(c.cM.iloc[0]), 30)

    def test_donors_overlapping_are_counted_once_in_the_union(self):
        b = blocks([("anna", "FF", 0, 50), ("bo", "FF", 25, 75)])
        self.assertAlmostEqual(av.carried_union(b, "FF"), 75)

    def test_no_blocks_is_an_empty_table_not_a_crash(self):
        self.assertEqual(len(av.carried(None, "FF")), 0)


class Shares(unittest.TestCase):
    def test_a_grandchild_carries_half_an_ancestor_s_positions(self):
        self.assertEqual(av.shares({"anna": ""}, "FF"), {"anna": 0.5})

    def test_a_child_of_the_ancestor_carries_all_of_them(self):
        """The proband's mother is the proband's MF's daughter: his whole
        copy is in her, so she alone shows all his positions."""
        self.assertEqual(av.shares({"mum": "M"}, "MF"), {"mum": 1.0})

    def test_a_donor_on_the_other_side_is_left_out(self):
        self.assertEqual(av.shares({"mum": "M"}, "FF"), {})

    def test_the_ceiling_follows_the_donors(self):
        self.assertAlmostEqual(av.ceiling_of(["a", "b", "c"], {d: 0.5 for d in "abc"}), 0.875)
        self.assertAlmostEqual(av.ceiling_of(["mum"], {"mum": 1.0}), 1.0)
        self.assertAlmostEqual(av.ceiling_of(["a", "mum"], {"a": 0.5, "mum": 1.0}), 1.0)

    def test_an_unknown_donor_is_taken_for_a_grandchild(self):
        self.assertAlmostEqual(av.ceiling_of(["x", "y"], {}), 0.75)


class Report(unittest.TestCase):
    def setUp(self):
        rows = [seg("anna", "m1", "1", 0, 30_000_000, 30),
                seg("anna", "m2", "1", 10_000_000, 40_000_000, 30),
                seg("bo", "m3", "2", 0, 20_000_000, 20)]
        self.s = av.here(frame(rows), "FF")

    def md(self):
        return av.render_md("FF", None, av.carried(None, "FF"), av.matches_here(self.s),
                            av.footprint(self.s, MAP), av.reach(self.s, MAP, 3500))

    def test_it_names_its_sections(self):
        md = self.md()
        for head in ("What the donors carry", "The matches placed here", "Where they sit",
                     "How much of them we see"):
            self.assertIn(head, md)

    def test_it_says_what_the_donors_could_show(self):
        self.assertIn("at most", self.md())

    def test_a_page_comes_out_of_it(self):
        page = av.page_html(self.md(), "FF")
        self.assertTrue(page.startswith("<!doctype html>"))
        self.assertIn("<table>", page)

    def test_nothing_placed_still_renders(self):
        empty = av.here(frame([]), "FF")
        md = av.render_md("FF", None, av.carried(None, "FF"), av.matches_here(empty),
                          av.footprint(empty, MAP), av.reach(empty, MAP, 3500))
        self.assertIn("nothing to group yet", md)


if __name__ == "__main__":
    unittest.main()
