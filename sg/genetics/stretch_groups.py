"""
Who shares one stretch (docs/design/stretch-groups.md): the matches and
donors whose segments cover one stretch of one copy, each with a weight,
and the pairs that abut there, which say the opposite.

    spots()       where lines' segment ends meet, coverage limits dropped;
    stretches()   the copy between consecutive spots;
    membership()  which lines are on a stretch, and how strongly;
    abutments()   pairs meeting at a spot without overlap, with the odds
                  that the spot is a true break;
    build()       all four over one copy.

The inference is `grandparent_copies.edges`, read by stretch instead of by
spot: ends of different lines within `TOL_CM` are one spot, a segment
running past a spot on both sides vetoes it, a donor crossover within
`NEAR_CM` explains it away, and `EDGE_FLIP` puts the simulator's odds on
it. Nothing here is new deduction.

Everything is in cM, generic (lines, not people), and about ONE copy: the
caller filters segments to one donor copy (grandparent where placement is
sure, side where it is not) and to `MIN_CM` and up, then calls `build`.
Abutment across two copies is no evidence at all, which is why the copy is
the caller's business and not a column here.

Supporting code only: no view, no output file, no tool. What it would show
is in the design; the weights stay a sketch until vendor ends are
calibrated (waypoint 5) and the density knowledge the design asks for
exists, so a weight orders members, it does not measure anything.
"""
from typing import NamedTuple

import numpy as np
import pandas as pd

from sg.genetics import grandparent_copies as gc

MIN_CM = gc.MIN_CM      # what the caller should have filtered to
# How a line's segment meets a stretch. "at_spot": an end of it is one of
# the ends the stretch's own spots are made of, so it was broken where the
# stretch was. "loose": it is there, which is not the same as belonging --
# it runs past the spots, or stops between them where nothing was called.
# Two kinds, because two is what the simulator's truth separates: lines
# with an end at a spot nearly always came down one ancestral copy, and
# the finer tellings of "loose" did not differ from each other (the commit
# that split these has the numbers). `ends_at_spots`, 0 to 2, is kept
# beside the kind as a fact a view may show, not as a second weight.
WEIGHT = {"at_spot": 1.0, "loose": 0.3}


def spots(segs: pd.DataFrame, bounds: dict[str, tuple[float, float]] | None = None,
          sib_xo: pd.DataFrame | None = None, spans: pd.DataFrame | None = None,
          min_lines: int = 2, tol: float = gc.TOL_CM, near: float = gc.NEAR_CM,
          keep_one_way: bool = False, flip: dict[int, float] | None = None) -> pd.DataFrame:
    """Where the lines' segment ends meet on this copy: `edges`, plus
    the direction reading. segs: chrom, start_cm, end_cm, line. Returns
    chrom, cm, lines, ends, starts, stops, one_way, p_break.

    An end cluster running one way only -- all starts, or all stops -- is
    where the chip's SNPs run out, not a crossover, and is dropped unless
    `keep_one_way`. Pass `spans` (every segment on the copy, the members'
    included) to get the veto: a segment running past a spot shows the
    copy is unbroken there.

    `flip`: the odds that a spot with n lines is a true break, defaulting to
    `EDGE_FLIP`. Those were fitted on a grandparent's copy with 3-9
    first-cousin lines in the simulator; a donor's copy with vendor-reported
    segments has other line counts and noisier ends, so on anything else the
    method carries over and the values do not. Pass your own when you have
    them."""
    E = gc.edges(segs, sib_xo=sib_xo, bounds=bounds, min_lines=min_lines,
                 tol=tol, near=near, spans=spans)
    f = gc.EDGE_FLIP if flip is None else flip
    top = max(f)
    E = E.assign(one_way=gc.one_way(E.starts, E.stops),
                 p_break=[f[min(int(n), top)] for n in E.lines])
    if not keep_one_way:
        E = E[~E.one_way]
    return E.reset_index(drop=True)


def stretches(S: pd.DataFrame, bounds: dict[str, tuple[float, float]]) -> pd.DataFrame:
    """The copy between consecutive spots. S: `spots`. bounds: {chrom:
    (lo, hi)}, how far the copy is observed. Returns chrom, stretch
    (f"{chrom}:{i}"), start_cm, end_cm, cm, left, right -- the spots
    bounding it, NaN where the bound is the copy's own end rather than a
    spot."""
    out = []
    for c, (lo, hi) in sorted(bounds.items()):
        at = np.sort(S[S.chrom == c].cm.to_numpy())
        at = at[(at > lo) & (at < hi)]
        cuts = np.r_[lo, at, hi]
        for i in range(len(cuts) - 1):
            a, b = float(cuts[i]), float(cuts[i + 1])
            out.append(dict(chrom=c, stretch=f"{c}:{i}", start_cm=a, end_cm=b, cm=b - a,
                            left=np.nan if i == 0 else a,
                            right=np.nan if i == len(cuts) - 2 else b))
    return pd.DataFrame(out, columns=["chrom", "stretch", "start_cm", "end_cm", "cm", "left", "right"])


def _ends_at_spots(seg_a: float, seg_b: float, left: float, right: float,
                   tol: float) -> int:
    """How many ends of one segment (seg_a..seg_b) are at the spots that
    bound one stretch (left..right). A bound that is the copy's own end
    (NaN) is no spot, so no end can meet it."""
    return sum(abs(seg - bound) <= tol
               for seg, bound in ((seg_a, left), (seg_b, right)) if bound == bound)


def membership(segs: pd.DataFrame, T: pd.DataFrame, tol: float = gc.TOL_CM) -> pd.DataFrame:
    """Which lines are on each stretch, and how strongly. segs as in
    `spots`; T: `stretches`. Returns chrom, stretch, line, kind,
    ends_at_spots (0-2), overlap_cm, share (of the stretch covered), weight.

    Soft by design: a line sits in several stretches with different
    weights, there is no partition and no cut-off. The weight is
    `WEIGHT[kind]` damped by the share covered -- an ordering, not a
    probability. An overlap of `tol` or less is end noise, not membership."""
    out = []
    for r in T.itertuples():
        g = segs[(segs.chrom == r.chrom) & (segs.start_cm < r.end_cm - tol)
                 & (segs.end_cm > r.start_cm + tol)]
        for s in g.itertuples():
            over = min(s.end_cm, r.end_cm) - max(s.start_cm, r.start_cm)
            if over <= tol:
                continue
            at = _ends_at_spots(s.start_cm, s.end_cm, r.left, r.right, tol)
            kind = "at_spot" if at else "loose"
            share = over / r.cm if r.cm > 0 else 0.0
            out.append(dict(chrom=r.chrom, stretch=r.stretch, line=s.line, kind=kind,
                            ends_at_spots=at, overlap_cm=over, share=share,
                            weight=WEIGHT[kind] * share))
    return pd.DataFrame(out, columns=["chrom", "stretch", "line", "kind", "ends_at_spots",
                                      "overlap_cm", "share", "weight"])


def abutments(segs: pd.DataFrame, S: pd.DataFrame, tol: float = gc.TOL_CM) -> pd.DataFrame:
    """Pairs of lines that meet at a spot without overlapping: one stops
    where the other starts, so the copy came from different ancestors on
    the two sides and the two do NOT belong to one group there. segs as in
    `spots`; S: `spots`. Returns chrom, cm, stops (the line ending),
    starts (the line beginning), lines (at the spot), p_break.

    The sign a membership weight cannot carry. `p_break` is `EDGE_FLIP`:
    one line ending at a spot is a true break 30% of the time, two 75%,
    three or more 97% -- the simulator's numbers on a grandparent's copy
    with first-cousin lines, so the method here and the values not yet
    (design, open questions)."""
    out = []
    for r in S.itertuples():
        g = segs[segs.chrom == r.chrom]
        stops = g[(g.end_cm - r.cm).abs() <= tol]
        starts = g[(g.start_cm - r.cm).abs() <= tol]
        for a in stops.itertuples():
            for b in starts.itertuples():
                if a.line == b.line:
                    continue
                if min(a.end_cm, b.end_cm) - max(a.start_cm, b.start_cm) > tol:
                    continue        # they overlap: they do not abut
                out.append(dict(chrom=r.chrom, cm=r.cm, stops=a.line, starts=b.line,
                                lines=int(r.lines), p_break=float(r.p_break)))
    return pd.DataFrame(out, columns=["chrom", "cm", "stops", "starts", "lines", "p_break"])


class Groups(NamedTuple):
    """One copy, grouped: `spots`, `stretches`, `membership`, `abutments`."""
    spots: pd.DataFrame
    stretches: pd.DataFrame
    membership: pd.DataFrame
    abutments: pd.DataFrame


def build(segs: pd.DataFrame, bounds: dict[str, tuple[float, float]] | None = None,
          tol: float = gc.TOL_CM, **kw) -> Groups:
    """The four tables over one copy. segs: chrom, start_cm, end_cm, line,
    one copy, `MIN_CM` and up. bounds default to the segments' own extent
    per chromosome; the segments themselves are the span veto."""
    b: dict[str, tuple[float, float]] = bounds if bounds is not None else {
        str(c): (float(g.start_cm.min()), float(g.end_cm.max()))
        for c, g in segs.groupby("chrom")}
    S = spots(segs, bounds=b, spans=segs, tol=tol, **kw)
    T = stretches(S, b)
    return Groups(S, T, membership(segs, T, tol), abutments(segs, S, tol))
