"""
How far to trust a phasing, from evidence it was not built on.

holdout(): each relative in turn is left out, the grandparents are named
from the others, and the left-out relative's claims are read against that
painting: a relative the others contradict is either misplaced in the tree
or shows where the phasing is wrong. (labels.label's verdicts are leave-one-
claim-out; here the relative's other segments cannot vouch for it either.)

gedmatch_agreement(): GEDmatch's one-to-one comparisons of sibling pairs
(fully / half / not identical) against the decoded pairwise states, in base
pairs.
"""
import numpy as np
import pandas as pd

from . import labels, model


def holdout(results, sibs, mum, claims, matches=None):
    """One row per left-out match: lineage, claims, SNPs inside its claims
    that the others' painting names, and the share of those on the claimed
    grandparent. One labels.label() run per match: pass `matches` to limit."""
    claims = claims[(claims.kind == "lineage") & (claims.lineage.str.len() >= 2)]
    rows = []
    for m in matches if matches is not None else sorted(claims.match.unique()):
        mine = claims[claims.match == m]
        paint, _, _ = labels.label(results, sibs, mum, claims[claims.match != m])
        named, agree = _against(paint, mine)
        own = mine[mine.rule == "child shares it"] if "rule" in mine else mine
        rows.append(dict(match=m, lineage=" ".join(sorted(set((own if len(own) else mine).lineage))),
                         claims=len(mine),
                         snps_named=named, agrees=round(agree / named, 3) if named else np.nan))
    return pd.DataFrame(rows, columns=["match", "lineage", "claims", "snps_named", "agrees"])


def _against(paint, mine):
    named = agree = 0
    by = {k: d for k, d in paint.groupby(["chrom", "sibling", "parent"])}
    for c in mine.itertuples():
        d = by.get((str(c.chrom), c.subject, c.lineage[0]))
        if d is None:
            continue
        gp = d.grandparent.to_numpy()[(d.pos.to_numpy() >= c.start) & (d.pos.to_numpy() <= c.end)]
        gp = gp[gp != ""]
        named += len(gp)
        agree += (gp == c.lineage[:2]).sum()
    return named, agree


def _inside(pos, df):
    m = np.zeros(len(pos), bool)
    for r in df.itertuples():
        m |= (pos >= r.start) & (pos <= r.end)
    return m


def gedmatch_agreement(results, sibs, comparisons):
    """comparisons: list of dicts a, b (sibling keys), ibd and fir
    (readers.read_one_to_one of the default and the fully-identical-only
    comparison). Returns {(a, b): 3x3 bp matrix}, rows GEDmatch NIR/HIR/FIR,
    columns the model's."""
    idx = {k: n for n, k in enumerate(sibs)}
    out = {}
    for c in comparisons:
        conf = np.zeros((3, 3))
        i, j = idx[c["a"]], idx[c["b"]]
        for ch, R in results.items():
            pos = R["pos"]
            S = np.array([model.STATES[s] for s in R["path"]])
            cA = np.stack([np.zeros(len(S), int), S[:, 0], S[:, 1]], 1)
            cB = np.stack([np.zeros(len(S), int), S[:, 2], S[:, 3]], 1)
            decoded = (cA[:, i] == cA[:, j]).astype(int) + (cB[:, i] == cB[:, j])
            g = np.where(_inside(pos, c["fir"][c["fir"].chrom == ch]), 2,
                         np.where(_inside(pos, c["ibd"][c["ibd"].chrom == ch]), 1, 0))
            w = np.r_[np.diff(pos), 0].astype(float)
            for gi in range(3):
                for mi in range(3):
                    conf[gi, mi] += w[(g == gi) & (decoded == mi)].sum()
        out[(c["a"], c["b"])] = conf
    return out
