"""The cluster index and the footprint it rests on, on made-up segments."""
import unittest

import pandas as pd

from sg.common import intervals as iv
from sg.genetics import footprints as foot

MAP = iv.GeneticMap.flat()          # 1 cM per Mb, so positions read as cM


def seg(subject, match, chrom="1", start=0, end=30_000_000, cM=30.0, gp="FF",
        platform="MyHeritage"):
    return dict(subject=subject, match=match, match_key=match, platform=platform, chrom=chrom,
                start=start, end=end, cM=cM, grandparent=gp)


def segs(rows):
    return pd.DataFrame(rows, columns=["subject", "match", "match_key", "platform", "chrom",
                                       "start", "end", "cM", "grandparent"])


def nodes(rows, subject="anna", platform="MyHeritage"):
    """(match, cluster) pairs as one run's AutoCluster nodes."""
    return pd.DataFrame([dict(subject=subject, platform=platform, match_key=m, match=m,
                              cM=50.0, cluster=c) for m, c in rows])


def edges(pairs, subject="anna", platform="MyHeritage", source="run.csv"):
    return pd.DataFrame([dict(subject=subject, platform=platform, a_key=a, b_key=b, a=a, b=b,
                              source=source) for a, b in pairs])


class Placed(unittest.TestCase):
    def test_keeps_one_code_when_asked(self):
        s = foot.placed(segs([seg("anna", "m1"), seg("anna", "m2", gp="MM")]), "FF")
        self.assertEqual(list(s.match), ["m1"])

    def test_drops_the_x_and_the_short(self):
        s = foot.placed(segs([seg("anna", "m1", chrom="X"),
                              seg("anna", "m2", end=2_000_000, cM=2.0)]))
        self.assertEqual(len(s), 0)


class Footprint(unittest.TestCase):
    def test_matches_that_never_meet_share_no_stretch(self):
        """A lone end is no boundary, so the stretch reaches over the gap
        between them; what they hold in common is still nothing."""
        fp = foot.footprint(segs([seg("anna", "m1", start=0, end=30_000_000),
                                  seg("anna", "m3", start=60_000_000, end=90_000_000)]), MAP)
        self.assertEqual(len(fp), 0)

    def test_a_stretch_is_the_part_they_both_hold(self):
        fp = foot.footprint(segs([seg("anna", "m1", start=0, end=30_000_000),
                                  seg("anna", "m2", start=10_000_000, end=40_000_000)]), MAP)
        self.assertEqual(fp.iloc[0].depth, 2)
        self.assertAlmostEqual(fp.iloc[0].cM, 20.0, places=1)

    def test_depth_is_the_most_on_one_place_not_the_members_in_all(self):
        rows = [seg("anna", f"m{i}", start=10_000_000, end=40_000_000) for i in range(3)]
        rows.append(seg("anna", "far", start=38_000_000, end=70_000_000))
        fp = foot.footprint(segs(rows), MAP)
        self.assertEqual(fp.depth.max(), 4)


class Membership(unittest.TestCase):
    def test_unclustered_matches_are_dropped(self):
        m = foot.membership(nodes([("m1", "1"), ("m2", ""), ("m3", "2")]))
        self.assertEqual(sorted(m.match), ["m1", "m3"])

    def test_no_nodes_is_an_empty_table_not_a_crash(self):
        self.assertEqual(len(foot.membership(pd.DataFrame())), 0)


class Lean(unittest.TestCase):
    def test_the_code_with_most_cm_wins_with_its_share(self):
        code, share = foot._lean(segs([seg("anna", "m1", cM=30.0),
                                       seg("anna", "m2", cM=10.0, gp="MM")]))
        self.assertEqual(code, "FF")
        self.assertAlmostEqual(share, 0.75)

    def test_unplaced_segments_say_nothing(self):
        self.assertEqual(foot._lean(segs([seg("anna", "m1", gp="")]))[0], "")


class Index(unittest.TestCase):
    def rows(self):
        """Two of a cluster overlap on anna; a third sits apart."""
        return segs([seg("anna", "m1", start=0, end=30_000_000),
                     seg("anna", "m2", start=10_000_000, end=40_000_000),
                     seg("anna", "m3", start=60_000_000, end=90_000_000)])

    def test_a_cluster_is_one_row_with_its_deepest_stretch(self):
        ix = foot.index(nodes([("m1", "1"), ("m2", "1"), ("m3", "1")]), self.rows(), MAP)
        self.assertEqual(len(ix), 1)
        r = ix.iloc[0]
        self.assertEqual((r.members, r.placed, r.lean, r.depth), (3, 3, "FF", 2))
        self.assertAlmostEqual(r.deepest, 20.0, places=1)   # where m1 and m2 overlap

    def test_a_cluster_with_one_placed_member_is_left_out(self):
        ix = foot.index(nodes([("m1", "1"), ("gone", "1")]), self.rows(), MAP)
        self.assertEqual(len(ix), 0)

    def test_the_code_filter_reads_the_cluster_on_one_ancestor(self):
        rows = self.rows()
        rows.loc[rows.match == "m2", "grandparent"] = "MM"
        ix = foot.index(nodes([("m1", "1"), ("m2", "1"), ("m3", "1")]), rows, MAP, code="FF")
        self.assertEqual(ix.iloc[0].placed, 2)              # m1 and m3, not m2
        self.assertEqual(ix.iloc[0].depth, 0)               # and they share no stretch

    def test_share_says_how_much_of_them_is_this_ancestor_s(self):
        """Read over everything they have placed, not over the code's own
        segments, or the column would answer itself."""
        rows = self.rows()
        rows.loc[rows.match == "m3", "grandparent"] = "MM"
        ix = foot.index(nodes([("m1", "1"), ("m2", "1"), ("m3", "1")]), rows, MAP, code="FF")
        self.assertAlmostEqual(ix.iloc[0].share, 60 / 90, places=2)

    def test_with_no_code_the_share_is_the_lean_s_own(self):
        rows = self.rows()
        rows.loc[rows.match == "m3", "grandparent"] = "MM"
        ix = foot.index(nodes([("m1", "1"), ("m2", "1"), ("m3", "1")]), rows, MAP)
        self.assertEqual(ix.iloc[0].lean, "FF")
        self.assertAlmostEqual(ix.iloc[0].share, 60 / 90, places=2)

    def test_clusters_of_two_runs_stay_apart(self):
        ix = foot.index(pd.concat([nodes([("m1", "1"), ("m2", "1")]),
                                   nodes([("m1", "1"), ("m2", "1")], subject="bo")]),
                        self.rows(), MAP)
        self.assertEqual(len(ix), 2)
        self.assertEqual(sorted(ix.subject), ["anna", "bo"])

    def test_a_key_of_another_platform_is_another_match(self):
        ix = foot.index(nodes([("m1", "1"), ("m2", "1")], platform="FTDNA"), self.rows(), MAP)
        self.assertEqual(len(ix), 0)

    def test_nothing_to_read_is_an_empty_table(self):
        self.assertEqual(len(foot.index(pd.DataFrame(), self.rows(), MAP)), 0)
        self.assertEqual(len(foot.index(nodes([("m1", "1")]), segs([]), MAP)), 0)


class Saturation(unittest.TestCase):
    def test_a_dense_run_is_refused_rather_than_drawn(self):
        n = nodes([("m1", "1"), ("m2", "1"), ("m3", "1")])
        keep, refused = foot.unsaturated(n, edges([("m1", "m2"), ("m1", "m3"), ("m2", "m3")]))
        self.assertEqual(len(keep), 0)
        self.assertEqual(refused[0][:2], ("anna", "MyHeritage"))

    def test_a_sparse_run_is_kept(self):
        n = nodes([(f"m{i}", "1") for i in range(6)])
        keep, refused = foot.unsaturated(n, edges([("m0", "m1"), ("m2", "m3")]))
        self.assertEqual(len(keep), 6)
        self.assertEqual(refused, [])

    def test_a_run_with_no_edges_to_weigh_is_kept(self):
        keep, _ = foot.unsaturated(nodes([("m1", "1"), ("m2", "1")]), pd.DataFrame())
        self.assertEqual(len(keep), 2)


if __name__ == "__main__":
    unittest.main()
