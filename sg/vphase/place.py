"""
Match sorting: which grandparent each match's shared DNA came through, from
the siblings' segment lists and the phasing.

A sibling's segment with a match is on the mother's side where the mother
shares an overlapping segment with that match (half of it or more), on the
father's side where she shares nothing there and the segment is long
enough that her list would show it; otherwise the side stays open. On its
side, the segment takes the grandparent whose painted block covers most of
it, if that is at least PURE of it.

A simplified form of the project's match_placement (which also uses
containment, the siblings and relatives at known paths); unvalidated as
such.
"""
from __future__ import annotations

from collections.abc import Hashable, Mapping, Sequence
from typing import Any

import numpy as np
import pandas as pd

from .intervals import overlap
from .lineage import GRANDPARENTS

PURE = 0.8          # share of a segment on one grandparent to call it
ABSENCE_CM = 15     # a segment this long missing from the mother's list is paternal
SHARE = 0.8         # share of a match's sorted cM on one grandparent to sort the match


def segments(segs: pd.DataFrame, painting: pd.DataFrame, sibs: Sequence[str], mother: str = "mum"
             ) -> pd.DataFrame:
    """segs: segments.csv rows; painting: labels.to_segments() rows. Returns
    the siblings' segments with side (F/M/""), side_reason, grandparent
    (FF..MM, "mixed" or "") and purity."""
    segs = segs.assign(chrom=segs.chrom.astype(str))
    paint = painting.assign(chrom=painting.chrom.astype(str))
    mum = segs[segs.subject == mother]
    rows = []
    for s in segs[segs.subject.isin(sibs)].to_dict("records"):
        side, why = _side(s, mum[(mum.match == s["match"]) & (mum.chrom == s["chrom"])], len(mum) > 0)
        gp, purity = _grandparent(s, paint, side)
        rows.append({**s, "side": side, "side_reason": why, "grandparent": gp,
                     "purity": round(purity, 2)})
    return pd.DataFrame(rows)


def _side(s: Mapping[Hashable, Any], mine: pd.DataFrame, mother_listed: bool) -> tuple[str, str]:
    if len(mine):
        shared = overlap(s["start"], s["end"], mine.start.to_numpy(), mine.end.to_numpy()).sum()
        if shared >= 0.5 * (s["end"] - s["start"]):
            return "M", "the mother shares it"
    if mother_listed and s["cM"] >= ABSENCE_CM and not len(mine):
        return "F", "the mother does not share it"
    return "", "side open"


def _grandparent(s: Mapping[Hashable, Any], paint: pd.DataFrame, side: str) -> tuple[str, float]:
    if not side:
        return "", 0.0
    p = paint[(paint.subject == s["subject"]) & (paint.chrom == s["chrom"]) & (paint.parent == side)]
    cover = overlap(s["start"], s["end"], p.start.to_numpy(), p.end.to_numpy())
    by = pd.Series(cover).groupby(p.lineage.to_numpy()).sum()
    by = by[by.index.isin(GRANDPARENTS)]
    if not len(by):
        return "", 0.0
    share = float(by.max()) / max(1, s["end"] - s["start"])
    return (str(by.idxmax()) if share >= PURE else "mixed"), share


def matches(placed: pd.DataFrame) -> pd.DataFrame:
    """One row per match: total cM over the siblings' segments, cM sorted to
    each grandparent, and the grandparent if SHARE of the sorted cM is on it."""
    if not len(placed):
        return pd.DataFrame(columns=["match", "cM", *GRANDPARENTS, "unsorted", "grandparent", "siblings"])
    rows = []
    for m, d in placed.groupby("match"):
        cm = {g: round(d.cM[d.grandparent == g].sum(), 1) for g in GRANDPARENTS}
        sorted_cm = sum(cm.values())
        best = max(cm, key=cm.__getitem__)
        rows.append(dict(match=m, cM=round(d.cM.sum(), 1), **cm,
                         unsorted=round(d.cM.sum() - sorted_cm, 1),
                         grandparent=best if sorted_cm and cm[best] >= SHARE * sorted_cm else "",
                         siblings=", ".join(sorted(d.subject.unique()))))
    return pd.DataFrame(rows).sort_values("cM", ascending=False, ignore_index=True)


def accuracy(placed: pd.DataFrame, truth: pd.DataFrame) -> float:
    """For synthetic families: share of sorted segments on the true grandparent
    (by the truth at each segment's midpoint)."""
    ok = []
    for s in placed[placed.grandparent.isin(GRANDPARENTS)].to_dict("records"):
        mid = (s["start"] + s["end"]) / 2
        t = truth[(truth.sibling == s["subject"]) & (truth.chrom == str(s["chrom"]))
                  & (truth.parent == s["side"]) & (truth.start <= mid) & (truth.end >= mid)]
        ok.append(len(t) > 0 and t.grandparent.iloc[0] == s["grandparent"])
    return float(np.mean(ok)) if ok else float("nan")
