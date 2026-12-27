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

    def test_rank_rolls_spouses_into_one_couple(self):
        t = dl.rank(blocks(), segs())
        self.assertEqual(set(t.couple), {"FFF+FFM", "MFF+MFM"})
        self.assertEqual(set(t[t.couple == "FFF+FFM"].via), {"FF"})

    def test_rank_leans_to_the_spouse_the_segment_sits_on(self):
        t = dl.rank(blocks(), segs()).set_index("match_key")
        self.assertEqual(t.loc["m1", "lean"], "FFF")           # wholly on FFF
        self.assertEqual(t.loc["m2", "lean"], "FFM")           # wholly on FFM
        # m3 straddles the two evenly in bp, but the FFF block is the surer
        # one (0.95 against 0.6), and the lean follows the weighted score
        self.assertEqual(t.loc["m3", "lean"], "FFF")

    def test_rank_names_no_spouse_when_the_two_are_close(self):
        b = blocks()
        b.loc[b.lineage == "FFM", "posterior"] = 0.95          # both spouses equally sure
        t = dl.rank(b, segs()).set_index("match_key")
        self.assertEqual(t.loc["m3", "lean"], "")              # straddles them evenly

    def test_rank_weighs_by_posterior_and_drops_short_segments(self):
        t = dl.rank(blocks(), segs()).set_index("match_key")
        self.assertNotIn("m5", t.index)                        # 3 cM, under min_cm
        self.assertAlmostEqual(t.loc["m1", "score"], 30.0 * 0.95, places=1)
        self.assertAlmostEqual(t.loc["m4", "score"], 40.0 * 0.8, places=1)
        self.assertEqual(t.loc["m1", "covered"], 1.0)

    def test_rank_without_blocks_is_empty_not_an_error(self):
        t = dl.rank(blocks(), segs().assign(chrom="7"))
        self.assertEqual(len(t), 0)
        self.assertIn("couple", t.columns)

    def test_confirm_next_name_joins_only(self):
        k = dl.confirm_next(claims())
        self.assertTrue((k.lineage.str.len() >= 3).all())
        self.assertNotIn("z", set(k.match))                    # documented, not a name join
        self.assertEqual(k.dissents.sum(), 1)


if __name__ == "__main__":
    unittest.main()
