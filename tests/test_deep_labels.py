import unittest

import pandas as pd

from sg.genetics import deep_labels as dl


def blocks():
    rows = [
        # subject, level, chrom, side, start, end, start_cm, end_cm, lineage, posterior
        ("a", 2, "1", "F", 0, 50e6, 0, 60, "FF", 0.99),
        ("a", 3, "1", "F", 0, 30e6, 0, 40, "FFF", 0.95),
        ("a", 3, "1", "F", 30e6, 50e6, 40, 60, "FFM", 0.6),
        ("a", 2, "1", "M", 0, 50e6, 0, 60, "MF", 0.99),
        ("a", 3, "1", "M", 0, 50e6, 0, 60, "MFM", 0.8),
    ]
    b = pd.DataFrame(rows, columns=["subject", "level", "chrom", "side", "start", "end",
                                    "start_cm", "end_cm", "lineage", "posterior"])
    return b.assign(model="siblings")


def claims():
    rows = [
        ("c1", "a", "1", "FFFM", "agrees", 0.9, 20.0, "x", 1e6, 9e6, "name join"),
        ("c2", "a", "1", "MMFF", "dissents", 0.01, 15.0, "y", 10e6, 20e6, "name join"),
        ("c3", "a", "1", "FF", "agrees", 0.99, 30.0, "z", 1e6, 9e6, "documented"),
    ]
    return pd.DataFrame(rows, columns=["claim_id", "subject", "chrom", "lineage", "verdict", "support",
                                       "cM", "match", "start", "end", "join"])


def segs():
    rows = [
        # a match sitting squarely on FFF, one on FFM, one straddling both
        ("a", "m1", "Anna Example", "1", 5e6, 25e6, 30.0, "F"),
        ("a", "m2", "Erik Example", "1", 32e6, 48e6, 25.0, "F"),
        ("a", "m3", "Nils Example", "1", 20e6, 40e6, 28.0, "F"),
        ("a", "m4", "Maja Example", "1", 0e6, 50e6, 40.0, "M"),
        ("a", "m5", "Short Example", "1", 0e6, 2e6, 3.0, "F"),   # under min_cm
    ]
    return pd.DataFrame(rows, columns=["subject", "match_key", "match", "chrom",
                                       "start", "end", "cM", "parent"])


class DeepLabels(unittest.TestCase):
    def test_coverage_bands(self):
        cov = dl.coverage(blocks(), "a")
        self.assertEqual(cov.loc["FFF", "sure"], 40)
        self.assertEqual(cov.loc["FFM", "leaning"], 20)
        self.assertEqual(cov.loc["MFM", "likely"], 60)

    def test_claims_only_deep(self):
        t = dl.claim_table(claims(), "a")
        self.assertEqual(set(t.index), {"FFF", "MMF"})        # the two-letter claim names no great-grandparent
        self.assertEqual(t.loc["MMF", "dissents"], 1)
        self.assertEqual(t.loc["FFF", "name_join"], 1)

    def test_dissent_read_at_grandparent(self):
        k = dl.dissents(blocks(), claims(), "a")
        self.assertEqual(len(k), 1)
        self.assertEqual(k.model_reads.iloc[0], "MFM")
        self.assertEqual(k.differs_at.iloc[0], "grandparent")

    def test_rank_names_the_branch_placement_already_knew(self):
        t = dl.rank(blocks(), segs()).set_index("match_key")
        self.assertEqual(t.loc["m1", "branch"], "FF")          # two letters, not three
        self.assertEqual(t.loc["m4", "branch"], "MF")
        self.assertEqual(t.loc["m1", "branch_share"], 1.0)     # all its weight on one side

    def test_rank_answers_with_the_third_letter(self):
        t = dl.rank(blocks(), segs()).set_index("match_key")
        self.assertEqual(t.loc["m1", "ancestor"], "FFF")       # wholly on FFF
        self.assertEqual(t.loc["m2", "ancestor"], "FFM")       # wholly on FFM
        # m3 straddles the two evenly in bp, but the FFF block is the surer
        # one (0.95 against 0.6), so the weighted score still separates them
        self.assertEqual(t.loc["m3", "ancestor"], "FFF")

    def test_rank_abstains_when_the_spouses_are_too_close(self):
        b = blocks()
        b.loc[b.lineage == "FFM", "posterior"] = 0.95          # both spouses equally sure
        t = dl.rank(b, segs()).set_index("match_key")
        self.assertEqual(t.loc["m3", "ancestor"], "")          # named nobody
        self.assertEqual(t.loc["m3", "branch"], "FF")          # the branch still stands
        self.assertEqual(t.loc["m3", "spouse_share"], 0.5)

    def test_rank_carries_the_posterior_and_bands_by_placed_cm(self):
        t = dl.rank(blocks(), segs()).set_index("match_key")
        self.assertNotIn("m5", t.index)                        # 3 cM, under min_cm
        self.assertAlmostEqual(t.loc["m1", "carried"], 0.95, places=2)
        self.assertAlmostEqual(t.loc["m4", "carried"], 0.80, places=2)
        self.assertEqual(t.loc["m1", "band"], "thin")          # 30 cM placed
        self.assertEqual(t.loc["m4", "band"], "thin")          # 40 cM, still under 50

    def test_cm_band_edges(self):
        self.assertEqual(dl.cm_band(49.9), "thin")
        self.assertEqual(dl.cm_band(50.0), "fair")
        self.assertEqual(dl.cm_band(99.9), "fair")
        self.assertEqual(dl.cm_band(100.0), "firm")

    def test_rank_margin_decides_whether_a_spouse_is_named(self):
        t = dl.rank(blocks(), segs(), margin=0.9).set_index("match_key")
        self.assertEqual(t.loc["m1", "ancestor"], "FFF")       # share 1.0, clears any margin
        self.assertEqual(t.loc["m3", "ancestor"], "")          # no longer clears

    def test_lean_calibration_reads_margins_off_one_ranking(self):
        t = dl.rank(blocks(), segs())
        right = t.spouse_share > 0.6          # stand-in truth: the clear ones are right
        c = dl.lean_calibration(t, right, margins=(0.0, 0.5)).set_index("margin")
        self.assertEqual(c.loc[0.0, "named"], 1.0)             # names everything
        self.assertLess(c.loc[0.5, "named"], 1.0)              # a stricter margin names fewer
        self.assertGreaterEqual(c.loc[0.5, "right"], c.loc[0.0, "right"])

    def test_rank_without_blocks_is_empty_not_an_error(self):
        t = dl.rank(blocks(), segs().assign(chrom="7"))
        self.assertEqual(len(t), 0)
        self.assertIn("ancestor", t.columns)

    def test_confirm_next_name_joins_only(self):
        k = dl.confirm_next(claims())
        self.assertTrue((k.lineage.str.len() >= 3).all())
        self.assertNotIn("z", set(k.match))                    # documented, not a name join
        self.assertEqual(k.dissents.sum(), 1)


if __name__ == "__main__":
    unittest.main()
