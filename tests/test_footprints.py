"""The stretches a set of matches share, on made-up segments."""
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


if __name__ == "__main__":
    unittest.main()
