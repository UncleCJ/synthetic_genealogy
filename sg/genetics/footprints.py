"""Where a set of matches sits on the donors' genomes, and an index of the
clusters by it (docs/design/cluster-footprint.md).

    placed()      the placed segments worth grouping, optionally one code's;
    footprint()   the stretches two or more of them share, per donor.

Placement asks which ancestor a segment came down from. This asks the other
way round: given a set of matches -- those placed under one lineage code, and
an in-common-with cluster when the index is built on this -- which stretches
of each donor's genome do they occupy, and how many of them are on each. Nothing is inverted
computationally: `stretch_groups` is run with the match as the line instead
of the donor.

A stretch's membership is the matches sharing that stretch with the donor,
and that is all it is. They match the donor there, not each other: the
shared-match side says they share somewhere, the segment side says they are
here, and neither says they share *here*. Reading a stretch as a group of
people on one line would be inventing the conclusion the evidence is for.

Supporting code: no output file and no assertions. The page is
ancestor_view(1).
"""
from __future__ import annotations

import pandas as pd

from sg.genetics import stretch_groups as st

MIN_STRETCH_CM = 1.0    # shorter than this is vendor end noise, not a stretch worth a row
MIN_SEG_CM = 7.0        # the floor placement itself uses
MAX_SET = 30            # matches a footprint is grouped over, the largest by cM
AUTOSOMES = tuple(str(c) for c in range(1, 23))


def placed(segs: pd.DataFrame, code: str | None = None) -> pd.DataFrame:
    """The placed segments on the autosomes, above the placement floor, and
    under one lineage code where one is named."""
    s = segs[segs.chrom.astype(str).isin(AUTOSOMES) & (segs.cM >= MIN_SEG_CM)]
    if code is not None:
        s = s[s.grandparent.astype(str) == str(code)]
    return s.assign(chrom=s.chrom.astype(str))


def top_matches(s: pd.DataFrame, n: int = MAX_SET) -> pd.DataFrame:
    """The n matches with most cM here, with their segments.

    Every match placed under a grandparent is thousands of people and a
    stretch carrying hundreds of them, which says where the donors have
    coverage, not who shares this ancestor. The footprint is grouped over
    the largest, which is the set a genealogist works with.
    """
    if not len(s) or n <= 0:
        return s
    keep = s.groupby("match").cM.sum().nlargest(n).index
    return s[s.match.isin(keep)]


def _shared(spans: list[tuple[float, float, str]], lo: float, hi: float):
    """(the cM of a stretch two or more of these lines hold, how many hold the
    most of it, who is there) -- or None where no two of them overlap.

    A stretch runs between spots, and a spot needs ends of two different
    lines: one line's lone end is no boundary, so a stretch can reach across
    a gap where nothing was called. Membership alone would then count two
    lines that never meet as sharing it. What is reported instead is the part
    they are both on, swept point by point, which is the sentence the page
    means: these matches hold this much of the donor in common.
    """
    cuts = sorted({max(a, lo) for a, _, _ in spans} | {min(b, hi) for _, b, _ in spans}
                  | {lo, hi})
    cm, deepest, on = 0.0, 0, set()
    for a, b in zip(cuts, cuts[1:]):
        if b <= a:
            continue
        here = {ln for x, y, ln in spans if x <= a and y >= b}
        if len(here) >= 2:
            cm += b - a
            on |= here
            deepest = max(deepest, len(here))
    return (cm, deepest, sorted(on)) if deepest >= 2 else None


def footprint(s: pd.DataFrame, gm, keep_one_way: bool = True) -> pd.DataFrame:
    """The stretches two or more matches share, per donor.

    One row per stretch: donor, chromosome, span in cM, depth (how many
    matches), and who they are.

    keep_one_way keeps a spot where every end runs the same way. Inference
    drops those, since an all-stops cluster is usually the chip's SNPs
    running out; here they are kept, because matches descending from one
    ancestor stop together where that ancestor's segment ends, and dropping
    those spots leaves one long stretch carrying everybody.
    """
    rows = []
    for (donor, chrom), g in s.groupby(["subject", "chrom"]):
        if g.match.nunique() < 2:
            continue
        f = pd.DataFrame(dict(chrom=str(chrom), line=g.match.to_numpy(),
                              start_cm=gm.cm(str(chrom), g.start.to_numpy(float)),
                              end_cm=gm.cm(str(chrom), g.end.to_numpy(float))))
        spans = list(zip(f.start_cm.astype(float), f.end_cm.astype(float), f.line))
        grp = st.build(f, keep_one_way=keep_one_way)
        for t in grp.stretches.itertuples():
            lines = set(grp.membership[grp.membership.stretch == t.stretch].line)
            held = _shared([x for x in spans if x[2] in lines], t.start_cm, t.end_cm)
            if held is None or held[0] < MIN_STRETCH_CM:
                continue
            cm, depth, on = held
            rows.append(dict(subject=donor, chrom=str(chrom), start_cm=round(t.start_cm, 1),
                             end_cm=round(t.end_cm, 1), cM=round(cm, 1), depth=depth,
                             members=on))
    out = pd.DataFrame(rows, columns=["subject", "chrom", "start_cm", "end_cm", "cM", "depth",
                                      "members"])
    return out.sort_values(["subject", "cM"], ascending=[True, False])
