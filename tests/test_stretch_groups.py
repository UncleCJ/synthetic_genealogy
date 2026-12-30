"""Stretch groups (stretch_groups.py) on hand-made segments and the simulator."""
import os
import sys
import unittest

import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from sg.genetics import grandparent_copies as gc  # noqa: E402
from sg.genetics import simulate as sm  # noqa: E402
from sg.genetics import stretch_groups as st  # noqa: E402

BOUNDS = {"1": (0.0, 100.0)}


def _segs(rows, chrom="1"):
    """(line, start_cm, end_cm), ... -> the frame the module takes."""
    return pd.DataFrame([dict(chrom=chrom, line=l, start_cm=a, end_cm=b) for l, a, b in rows])


def _spots(*cm, lines=2, chrom="1"):
    """Spots at the given places, as `spots` would return them."""
    return pd.DataFrame([dict(chrom=chrom, cm=x, lines=lines, ends=lines,
                              starts=1, stops=1, one_way=False,
                              p_break=gc.EDGE_FLIP[min(lines, 3)]) for x in cm])


class TestSpots(unittest.TestCase):
    def test_two_lines_ending_together_are_a_spot(self):
        s = _segs([("a", 5, 50), ("b", 50, 95)])
        S = st.spots(s, bounds=BOUNDS, spans=s)
        self.assertEqual(len(S), 1)
        self.assertAlmostEqual(float(S.cm[0]), 50, delta=1)
        self.assertEqual((int(S.starts[0]), int(S.stops[0])), (1, 1))

    def test_a_segment_running_through_vetoes_the_spot(self):
        """The copy is unbroken where one line runs straight past: the
        spot goes, rather than the line joining its stretches weakly."""
        s = _segs([("a", 5, 50), ("b", 50, 95), ("c", 20, 80)])
        self.assertEqual(len(st.spots(s, bounds=BOUNDS, spans=s)), 0)
        self.assertEqual(len(st.spots(s, bounds=BOUNDS)), 1)      # no spans, no veto

    def test_a_one_way_cluster_is_a_coverage_limit_not_a_spot(self):
        """Three lines all starting at one place: where the chip's SNPs
        begin again, not a crossover."""
        s = _segs([("a", 40, 90), ("b", 40, 80), ("c", 40, 70)])
        self.assertEqual(len(st.spots(s, bounds=BOUNDS, spans=s)), 0)
        kept = st.spots(s, bounds=BOUNDS, spans=s, keep_one_way=True)
        self.assertEqual(len(kept), 1)
        self.assertTrue(bool(kept.one_way[0]))

    def test_a_donor_crossover_explains_the_spot_away(self):
        s = _segs([("a", 5, 50), ("b", 50, 95)])
        xo = pd.DataFrame([dict(chrom="1", cm=50.5)])
        self.assertEqual(len(st.spots(s, bounds=BOUNDS, spans=s, sib_xo=xo)), 0)

    def test_the_odds_of_a_break_are_the_caller_s(self):
        """`EDGE_FLIP` was fitted on a grandparent's copy with first-cousin
        lines; elsewhere the method carries over and the values do not."""
        s = _segs([("a", 5, 50), ("b", 50, 95)])
        own = st.spots(s, bounds=BOUNDS, flip={1: 0.1, 2: 0.2})
        self.assertEqual(float(own.p_break[0]), 0.2)
        self.assertEqual(float(st.spots(s, bounds=BOUNDS).p_break[0]), gc.EDGE_FLIP[2])

    def test_more_lines_at_a_spot_make_a_break_likelier(self):
        two = st.spots(_segs([("a", 5, 50), ("b", 50, 95)]), bounds=BOUNDS)
        three = st.spots(_segs([("a", 5, 50), ("b", 50, 95), ("c", 50, 90)]), bounds=BOUNDS)
        self.assertLess(float(two.p_break[0]), float(three.p_break[0]))
        self.assertEqual(float(three.p_break[0]), gc.EDGE_FLIP[3])


class TestStretches(unittest.TestCase):
    def test_the_copy_is_cut_at_the_spots(self):
        T = st.stretches(_spots(30, 70), BOUNDS)
        self.assertEqual(len(T), 3)
        self.assertEqual([float(x) for x in T.start_cm], [0.0, 30.0, 70.0])
        self.assertEqual([float(x) for x in T.end_cm], [30.0, 70.0, 100.0])

    def test_the_copy_s_own_ends_are_not_spots(self):
        """Nothing is known to break there, so no end can meet them."""
        T = st.stretches(_spots(30, 70), BOUNDS)
        self.assertTrue(pd.isna(T.left[0]) and pd.isna(T.right[2]))
        self.assertEqual((float(T.right[0]), float(T.left[2])), (30.0, 70.0))


class TestMembership(unittest.TestCase):
    """Spots at 30 and 70, so stretches 0-30, 30-70, 70-100."""
    T = st.stretches(_spots(30, 70), BOUNDS)
    mid = T.stretch[1]

    def _on(self, rows, stretch=None):
        m = st.membership(_segs(rows), self.T)
        return m[m.stretch == (stretch or self.mid)].set_index("line")

    def test_an_end_at_a_spot_is_the_strong_case(self):
        m = self._on([("a", 30, 70), ("b", 30, 55)])
        self.assertEqual(set(m.kind), {"at_spot"})
        self.assertEqual((int(m.ends_at_spots["a"]), int(m.ends_at_spots["b"])), (2, 1))
        self.assertAlmostEqual(float(m.weight["a"]), 1.0, delta=0.05)

    def test_running_past_both_spots_is_weak(self):
        m = self._on([("a", 30, 70), ("b", 5, 95)])
        self.assertEqual(m.kind["b"], "loose")
        self.assertEqual(int(m.ends_at_spots["b"]), 0)
        self.assertLess(float(m.weight["b"]), float(m.weight["a"]))

    def test_stopping_between_the_spots_is_as_weak(self):
        """Nothing was called where it stops, so it is loose like a line
        running past: the truth does not separate the two."""
        m = self._on([("a", 30, 70), ("b", 40, 60), ("c", 5, 95)])
        self.assertEqual(m.kind["b"], m.kind["c"])
        self.assertEqual(set(st.WEIGHT), {"at_spot", "loose"})

    def test_both_ends_at_spots_is_recorded_but_not_weighed(self):
        """The simulator does not separate one end from two, so the count
        is a fact beside the weight, not a second weight."""
        m = self._on([("a", 30, 70), ("b", 30, 55)])
        self.assertGreater(int(m.ends_at_spots["a"]), int(m.ends_at_spots["b"]))
        self.assertEqual(st.WEIGHT[m.kind["a"]], st.WEIGHT[m.kind["b"]])

    def test_a_line_is_in_several_stretches_with_different_weights(self):
        """Soft: no partition. A segment over one spot belongs to both
        stretches, more strongly to the one it has an end at."""
        m = st.membership(_segs([("e", 30, 95)]), self.T).set_index("stretch")
        self.assertEqual(len(m), 2)
        self.assertEqual(m.kind[self.mid], "at_spot")
        self.assertEqual(m.kind[self.T.stretch[2]], "loose")
        self.assertGreater(float(m.weight[self.mid]), float(m.weight[self.T.stretch[2]]))

    def test_end_noise_is_not_membership(self):
        """A segment poking tol past a spot is not a member of the next
        stretch."""
        m = st.membership(_segs([("e", 5, 30.4)]), self.T)
        self.assertEqual(set(m.stretch), {self.T.stretch[0]})


class TestAbutments(unittest.TestCase):
    def test_one_stopping_where_another_starts_is_recorded(self):
        g = st.build(_segs([("a", 5, 50), ("b", 50, 95)]), bounds=BOUNDS)
        A = g.abutments
        self.assertEqual(len(A), 1)
        self.assertEqual((A.stops[0], A.starts[0]), ("a", "b"))
        self.assertEqual(float(A.p_break[0]), gc.EDGE_FLIP[2])

    def test_lines_that_overlap_do_not_abut(self):
        """c stops at the spot but overlaps b all the way: they share
        there, so the pair is not evidence of a break between them."""
        s = _segs([("a", 5, 50), ("b", 50, 95), ("c", 50, 90)])
        pairs = {(r.stops, r.starts) for r in st.build(s, bounds=BOUNDS).abutments.itertuples()}
        self.assertIn(("a", "b"), pairs)
        self.assertNotIn(("c", "b"), pairs)

    def test_a_membership_weight_alone_would_lose_this(self):
        """The two abutting lines land in adjacent stretches, each with
        an end at its spot, with nothing in the weights to say they are
        apart."""
        g = st.build(_segs([("a", 5, 50), ("b", 50, 95)]), bounds=BOUNDS)
        self.assertEqual(len(set(g.membership[g.membership.line.isin(["a", "b"])].stretch)), 2)
        self.assertEqual(len(g.abutments), 1)


def _simulated(seed=0, children=6):
    """The grandmother scenario's child lines on G's copy, in cM, with the
    founder copy each segment really came down as the truth. Prepared as
    `grandparent_copies.evaluate` does, placement taken from the truth so
    that this measures the grouping alone."""
    ped, groups = sm.grandmother(children=children, siblings=3)
    sim = sm.simulate(ped, seed=seed)
    sibs = ["sib1", "sib2", "sib3"]
    segs = sm.detect(sim, sibs, seed=seed, matches=sibs + list(groups), join=True)
    G = sim.genomes["FM"]
    G_set = {lab for side in ("F", "M") for c in G[side] for _, _, lab in G[side][c]}
    gm = sim.maps["average"]
    s = segs[segs.match.isin(list(groups)) & segs.real & (segs.cM >= st.MIN_CM)
             & (segs.true_copy == "F") & segs.founder_copy.isin(G_set)].copy()
    s["start_cm"] = [float(gm.cm(c, x)) for c, x in zip(s.chrom, s.start)]
    s["end_cm"] = [float(gm.cm(c, x)) for c, x in zip(s.chrom, s.end)]
    s["line"] = s.match
    s = s[s.match.map(groups) == "child"]
    return s, {c: (0.0, float(L)) for c, L in sm.CHROM_CM.items()}


SEEDS = (0, 1, 2, 3, 4)


class TestSimulator(unittest.TestCase):
    """Against the truth: do the lines on one stretch descend from one of
    the grandmother's copies, and do abutting lines not? The founder copy
    each simulated segment came down is the answer.

    Pooled over several seeds, because one run is too few: `at_spot` pairs
    are only 7-19 per run, and on seed 4 they come out at 0.75 against
    `loose`'s 0.83 -- the ordering the weights rest on reverses on one seed
    in five. Pooled over seeds 0-4 it is 0.92 on 59 pairs against 0.83 on
    256, and abutment is 0.04 on 367."""

    @classmethod
    def setUpClass(cls):
        cls.runs = []
        for seed in SEEDS:
            segs, bounds = _simulated(seed=seed)
            cls.runs.append((segs, st.build(segs, bounds=bounds)))

    @staticmethod
    def _came(segs, chrom, line, cm):
        """Which founder copy this line's segment at `cm` came down."""
        s = segs[(segs.chrom == chrom) & (segs.line == line)
                 & (segs.start_cm <= cm) & (segs.end_cm >= cm)]
        return s.founder_copy.iloc[0] if len(s) else None

    @classmethod
    def _overlap_mid(cls, segs, chrom, a, b, lo, hi):
        """The middle of where a and b overlap inside the stretch."""
        def span(line):
            s = segs[(segs.chrom == chrom) & (segs.line == line)
                     & (segs.end_cm > lo) & (segs.start_cm < hi)]
            return (s.start_cm.min(), s.end_cm.max()) if len(s) else None
        sa, sb = span(a), span(b)
        if not sa or not sb:
            return None
        s1, s2 = max(sa[0], sb[0], lo), min(sa[1], sb[1], hi)
        return (s1 + s2) / 2 if s2 > s1 else None

    def _members(self, kinds):
        """Over every run: for each pair on one stretch, whether the two
        came down one copy, read where they overlap."""
        out = []
        for segs, g in self.runs:
            m = g.membership[g.membership.kind.isin(kinds)]
            T = g.stretches.set_index("stretch")
            for stretch, h in m.groupby("stretch"):
                c, lo, hi = T.chrom[stretch], T.start_cm[stretch], T.end_cm[stretch]
                lines = sorted(set(h.line))
                for i, a in enumerate(lines):
                    for b in lines[i + 1:]:
                        at = self._overlap_mid(segs, c, a, b, lo, hi)
                        x = self._came(segs, c, a, at) if at else None
                        y = self._came(segs, c, b, at) if at else None
                        if x and y:
                            out.append(x == y)
        return out

    def _abutting(self):
        out = []
        for segs, g in self.runs:
            for r in g.abutments.itertuples():
                x = self._came(segs, r.chrom, r.stops, r.cm - 2 * gc.TOL_CM)
                y = self._came(segs, r.chrom, r.starts, r.cm + 2 * gc.TOL_CM)
                if x and y:
                    out.append(x == y)
        return out

    @staticmethod
    def _share(flags):
        return sum(flags) / len(flags) if flags else float("nan")

    def test_abutting_lines_came_down_different_copies(self):
        """The load-bearing signal, and the one that needs no pooling: 0.04
        pooled, no run above 0.10. An abutment says "not the same ancestor
        here" and is right about nine times in ten."""
        ab = self._abutting()
        self.assertGreater(len(ab), 100)
        self.assertLess(self._share(ab), 0.15)

    def test_an_end_at_a_spot_means_one_ancestral_copy(self):
        """The members whose ends the spots are made of."""
        agreed = self._members(["at_spot"])
        self.assertGreater(len(agreed), 30)
        self.assertGreater(self._share(agreed), 0.8)

    def test_an_end_at_a_spot_beats_being_loose_there(self):
        """What the two kinds rest on -- and it holds only pooled, by about
        nine points. If this fails, the split has stopped earning its keep
        and `WEIGHT` should go back to one kind."""
        self.assertGreater(self._share(self._members(["at_spot"])),
                           self._share(self._members(["loose"])))

    def test_being_on_one_stretch_at_all_says_something_weaker(self):
        """Both kinds together sit between abutment and `at_spot`: being on
        a stretch is evidence, having an end at its spot is better."""
        both = self._share(self._members(list(st.WEIGHT)))
        self.assertGreater(both, 0.7)
        self.assertLess(both, self._share(self._members(["at_spot"])))


if __name__ == "__main__":
    unittest.main()
