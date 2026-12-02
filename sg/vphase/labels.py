"""
Name the anonymous sides and grandparents of a three-sibling phasing.

model.run() returns, per chromosome, two parental sides A/B and, per
sibling and side, a 0/1 "which grandparent" label, both arbitrary. This
module names them from lineage claims (anchors: segments a sibling shares
with a relative of known lineage), which vote on what each 0/1 label means,
and, when there is one, from the mother's raw kit. Her kit says which of A/B
is hers SNP by SNP, so it also finds where the sides swap; without it, the
claims choose the side for each whole chromosome. Claims that disagree with
the majority are reported, not dropped.

Output: per-claim verdicts, a per-SNP grandparent painting and its
segments, and the raw copy labels before any anchor names them.
"""
from __future__ import annotations

from collections.abc import Hashable, Iterable, Mapping, Sequence
from typing import Any, NamedTuple, TypeAlias

import numpy as np
import pandas as pd

from .intervals import runs_of
from .lineage import Parent
from .model import ChromResult, Ints, Results

WINDOW = 301      # informative SNPs in the rolling mother vote
MIN_BLOCK = 200   # shorter side-swap runs are absorbed into neighbours

# per SNP, the 0/1 label of the copy a sibling carries on a parent's track
CopyLabels: TypeAlias = dict[tuple[str, Parent], Ints]


class Vote(NamedTuple):
    """One claim's vote in one block: "label `label` of `parent`'s copies is
    grandparent `grandparent`", worth `weight` (+: label 0 is the
    grandfather)."""
    block: int
    parent: Parent
    label: int
    grandparent: str
    weight: float


class ClaimUse(NamedTuple):
    """A claim as label() used it: its vote, or None and why not."""
    claim: dict[Hashable, Any]  # a row of the claims frame
    vote: Vote | None
    note: str
    snps: int


def _smooth_runs(lab: Ints, min_len: int) -> Ints:
    """Absorb runs shorter than min_len into the preceding run."""
    lab = lab.copy()
    for s, last in runs_of(lab):
        if last + 1 - s < min_len and s > 0:
            lab[s:last + 1] = lab[s - 1]
    return lab


def maternal_side(r: ChromResult, mum: pd.DataFrame) -> tuple[Ints, int, float]:
    """Per SNP: 0 if side A is the mother's, 1 if side B, from her kit.
    `mum` is load_raw() output for the parent (columns a1_*, a2_*). Also the
    number of informative SNPs and the share of them agreeing with the call."""
    hap, ref = r["haplotypes"], r["ref"]
    mm = mum.reindex(r["rsid"])
    a1, a2 = mm.iloc[:, 2].to_numpy(), mm.iloc[:, 3].to_numpy()
    mg = np.where(pd.isna(a1), np.nan, (a1 != ref).astype(float) + (a2 != ref))
    sA, sB = hap[:, 0] + hap[:, 1], hap[:, 2] + hap[:, 3]
    okA, okB = sA == mg, sB == mg
    informative = ~np.isnan(sA) & ~np.isnan(sB) & ~np.isnan(mg) & (okA != okB)
    vote = np.where(informative, okB.astype(float) - okA, 0.0)   # +: B is mum
    # rolling sum over the informative SNPs only, then spread to all SNPs
    idx = np.flatnonzero(informative)
    v = vote[idx]
    cs = np.r_[0, np.cumsum(v)]
    i = np.arange(len(v))
    lo, hi = np.clip(i - WINDOW // 2, 0, len(v)), np.clip(i + WINDOW // 2 + 1, 0, len(v))
    roll = cs[hi] - cs[lo]
    lab_inf = (roll > 0).astype(int)
    lab_inf = _smooth_runs(lab_inf, MIN_BLOCK)
    lab = np.zeros(len(vote), int)
    if len(idx):
        nearest = np.clip(np.searchsorted(idx, np.arange(len(vote))), 0, len(idx) - 1)
        lab = lab_inf[nearest]
    agreement = (v > 0).astype(int) == lab_inf
    return lab, int(informative.sum()), float(agreement.mean()) if len(v) else np.nan


def _sides(r: ChromResult, sibs: Sequence[str], mum: pd.DataFrame | None, claims: pd.DataFrame
           ) -> tuple[Ints, dict[str, Any]]:
    """Per SNP, 0 if side A is the mother's, 1 if side B: from her kit when
    there is one, else from the claims. Also the side check's stats."""
    if mum is not None:
        mside, n_inf, agree = maternal_side(r, mum)
        return mside, dict(informative=n_inf, mother_agreement=agree)
    return side_from_claims(r, sibs, claims)


def side_from_claims(r: ChromResult, sibs: Sequence[str], claims: pd.DataFrame
                     ) -> tuple[Ints, dict[str, Any]]:
    """Without the mother's kit: the side the claims agree on most, for the
    whole chromosome. Under the wrong side, a maternal relative's claim
    votes on the father's copies and the votes cancel. Also the stats: the
    share of the vote that the chosen side won (0.5 is a coin toss, nan no
    claims). A sketch, tried on synthetic families only (the demo: 89% of
    the painting right, against 97.5% with her kit). Losses: a chromosome
    with few claims is close to a coin toss; the decoding without her kit
    can swap the sides partway along a chromosome, which this does not
    see; and close crossovers merge."""
    n = len(r["pos"])
    score = [_side_score(r, sibs, claims, side) for side in (0, 1)]
    side = int(score[1] > score[0])
    total = score[0] + score[1]
    return np.full(n, side), dict(side_from_claims=round(score[side] / total, 3) if total else np.nan)


def _side_score(r: ChromResult, sibs: Sequence[str], claims: pd.DataFrame, side: int) -> float:
    """How strongly the claims agree if `side` (0: A, 1: B) is the mother's."""
    n = len(r["pos"])
    g = _copy_labels(r["painting"], sibs, np.full(n, side))
    return sum(abs(v) for v in _tally(_claim_votes(claims, r["pos"], sibs, g, np.zeros(n, int))).values())


def lineage_claims(claims: pd.DataFrame) -> pd.DataFrame:
    """The claims that name a grandparent or further up."""
    return claims[(claims.kind == "lineage") & (claims.lineage.str.len() >= 2)]


def _blocks(mside: Ints) -> Ints:
    """Per SNP, the number of the run of one maternal side it lies in."""
    return np.r_[0, np.cumsum(mside[1:] != mside[:-1])]


def _copy_labels(painting: pd.DataFrame, sibs: Iterable[str], mside: Ints) -> CopyLabels:
    """The painting's 0/1 labels moved from the sides A/B to the parents."""
    g: CopyLabels = {}
    for s in sibs:
        A, B = painting[(s, "A")].to_numpy(), painting[(s, "B")].to_numpy()
        g[(s, "M")] = np.where(mside == 0, A, B)
        g[(s, "F")] = np.where(mside == 0, B, A)
    return g


def label(results: Results, sibs: Sequence[str], mum: pd.DataFrame | None, claims: pd.DataFrame
          ) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """results: model.run() output; sibs: its sibling keys; mum: load_raw()
    of the mother, or None; claims: DataFrame with assertion_id, kind ("lineage"),
    subject (a sibling key), chrom, start, end, match, lineage (a code
    relative to the siblings: "FF", "MFM"...) and optionally weight.
    Returns (per-SNP painting, assertion verdicts, side-check stats)."""
    claims = lineage_claims(claims)
    paint_rows: list[pd.DataFrame] = []
    verdicts: list[dict[str, Any]] = []
    stats: list[dict[str, Any]] = []
    for chrom, r in results.items():
        mside, side_stats = _sides(r, sibs, mum, claims[claims.chrom == chrom])
        block = _blocks(mside)
        stats.append(dict(chrom=chrom, **side_stats, side_swaps=block[-1]))
        g = _copy_labels(r["painting"], sibs, mside)
        uses = _claim_votes(claims[claims.chrom == chrom], r["pos"], sibs, g, block)
        votes = _tally(uses)
        verdicts += [_verdict(u, chrom, votes) for u in uses]
        paint_rows += _paint(chrom, r["pos"], sibs, g, block, votes)
    return (pd.concat(paint_rows, ignore_index=True), pd.DataFrame(verdicts),
            pd.DataFrame(stats))


def _claim_votes(claims: pd.DataFrame, pos: Ints, sibs: Sequence[str], g: CopyLabels,
                 block: Ints) -> list[ClaimUse]:
    """Each claim on this chromosome, as one vote per block it covers."""
    uses = []
    for c in claims.to_dict("records"):
        if c["subject"] not in sibs:
            continue
        par: Parent = "F" if c["lineage"][0] == "F" else "M"
        gp = c["lineage"][1]
        inside = (pos >= c["start"]) & (pos <= c["end"])
        if inside.sum() < 20:
            uses.append(ClaimUse(c, None, "too_few_snps", 0))
            continue
        weight = c.get("weight", 1)
        weight = 1 if pd.isna(weight) else weight
        for b in np.unique(block[inside]).tolist():
            sel = inside & (block == b)
            frac1 = g[(c["subject"], par)][sel].mean()
            lab = int(frac1 > 0.5)
            purity = max(frac1, 1 - frac1)
            # label `lab` is grandparent gp -> label 0 is F if (lab==0)==(gp=="F")
            w = sel.sum() * weight * (1 if (lab == 0) == (gp == "F") else -1)
            uses.append(ClaimUse(c, Vote(b, par, lab, gp, w),
                                 "spans_crossover" if purity < 0.9 else "", int(sel.sum())))
    return uses


def _tally(uses: Iterable[ClaimUse]) -> dict[tuple[int, Parent], float]:
    """votes[(block, parent)]: the score for "label 0 is the grandfather"."""
    votes: dict[tuple[int, Parent], float] = {}
    for u in uses:
        if u.vote is not None:
            key = (u.vote.block, u.vote.parent)
            votes[key] = votes.get(key, 0) + u.vote.weight
    return votes


def _verdict(u: ClaimUse, chrom: str, votes: Mapping[tuple[int, Parent], float]) -> dict[str, Any]:
    c = u.claim
    v: dict[str, Any] = dict(assertion_id=c["assertion_id"], subject=c["subject"], chrom=chrom,
                             start=c["start"], end=c["end"], match=c["match"], lineage=c["lineage"],
                             snps_used=u.snps)
    if u.vote is None:
        v["verdict"] = u.note
        return v
    b, par, lab, gp, w = u.vote
    # leave-one-out: judge each claim only by the OTHER claims
    # in its block, so a lone claim cannot confirm itself
    others = votes[(b, par)] - w
    v["note"] = u.note
    if others == 0:
        v["verdict"] = "no_other_evidence"
        return v
    zero_is_F = others > 0
    says = ("F" if zero_is_F else "M") if lab == 0 else ("M" if zero_is_F else "F")
    v["verdict"] = "agrees" if says == gp else "dissents"
    v["phasing_says"] = par + says
    v["support"] = round(abs(others) / (abs(others) + abs(w)), 2)
    return v


def _paint(chrom: str, pos: Ints, sibs: Iterable[str], g: CopyLabels, block: Ints,
           votes: Mapping[tuple[int, Parent], float]) -> list[pd.DataFrame]:
    """For each sibling and parent: grandparent F/M per SNP where the block
    has votes, "" elsewhere."""
    rows = []
    parents: tuple[Parent, ...] = ("F", "M")
    for s in sibs:
        for par in parents:
            out = np.full(len(pos), "", dtype=object)
            for b in np.unique(block).tolist():
                if votes.get((b, par), 0) == 0:
                    continue
                zero_is_F = votes[(b, par)] > 0
                sel = block == b
                lab = g[(s, par)][sel]
                out[sel] = np.where((lab == 0) == zero_is_F, par + "F", par + "M")
            rows.append(pd.DataFrame(dict(chrom=chrom, pos=pos, sibling=s,
                                          parent=par, grandparent=out)))
    return rows


def copy_label_runs(results: Results, sibs: Sequence[str], mum: pd.DataFrame | None,
                    claims: pd.DataFrame) -> pd.DataFrame:
    """The phasing's raw answer, before any anchor names it: per sibling and
    parent (F/M), which of that parent's two copies the sibling carries
    (label 0/1), as runs along each chromosome. Within one `block` (a run
    where the mother's side is one of A/B throughout; without her kit, a whole
    chromosome) a label means the same copy for every sibling; across blocks
    it may not. `claims` decide the sides only when `mum` is None. For the copy model
    (copy_model.SiblingCopyModel), which names the copies itself."""
    claims = lineage_claims(claims)
    rows = []
    for chrom, r in results.items():
        pos = r["pos"]
        mside, _ = _sides(r, sibs, mum, claims[claims.chrom == chrom])
        block = _blocks(mside)
        g = _copy_labels(r["painting"], sibs, mside)
        for s in sibs:
            for par in ("M", "F"):
                lab = g[(s, par)]
                key = lab * 100000 + block            # a run ends where label or block changes
                for a, b in runs_of(key):
                    rows.append(dict(chrom=chrom, sibling=s, parent=par, start=int(pos[a]), end=int(pos[b]),
                                     label=int(lab[a]), block=int(block[a]), snps=b - a + 1))
    return pd.DataFrame(rows)


def to_segments(paint: pd.DataFrame) -> pd.DataFrame:
    """Collapse the per-SNP painting into segments (derived assertions)."""
    rows = []
    for (chrom, s, par), d in paint.groupby(["chrom", "sibling", "parent"], sort=False):
        gp, pos = d.grandparent.to_numpy(), d.pos.to_numpy()
        for a, b in runs_of(gp):
            rows.append(dict(subject=s, chrom=chrom, start=pos[a], end=pos[b],
                             parent=par, lineage=gp[a] or "?", snps=b - a + 1))
    return pd.DataFrame(rows)
