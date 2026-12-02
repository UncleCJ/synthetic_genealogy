"""
Anchors: relatives of known lineage turned into claims that name the
grandparent copies (docs: vphase-files(5)).

A relative whose DNA must come down one lineage (a cousin through the
mother's father: "MF") names, on each segment a sibling shares with them,
the copy that sibling carries there. Where the parent (or another sibling)
shares a segment of 10 cM or more with the relative and a sibling shares
nothing there, that sibling carries the other grandparent's copy.

    claims = from_relatives(segments, relatives, ["anna", "bo", "cia"], parent="mum")
    paint, verdicts, stats = labels.label(results, sibs, mum_kit, claims)
"""
from __future__ import annotations

from collections.abc import Hashable, Mapping, Sequence
from typing import Any, NotRequired, TypedDict

import pandas as pd

from .intervals import overlap
from .lineage import OTHER, grandparent

MIN_CM = 10       # a reference segment a sibling lacks must be this long
WEIGHT = 10       # default vote weight of a relative (per SNP)


class Claim(TypedDict):
    """A claim that `subject`'s DNA on chrom:start-end came down `lineage`."""
    subject: str
    chrom: str
    start: int
    end: int
    lineage: str
    rule: str                           # "child shares it", "child lacks it"...
    # added by from_relatives()
    match: NotRequired[str]
    kind: NotRequired[str]              # "lineage"
    weight: NotRequired[float]
    evidence: NotRequired[str]
    source: NotRequired[str]


def claims(sib_segs: Mapping[str, pd.DataFrame], ref: pd.DataFrame, lineage: str,
           by_parent: bool) -> list[Claim]:
    """sib_segs: {sibling key: that sibling's segments with the relative};
    ref: the parent's segments with the relative (by_parent) or the
    siblings' own, together. Returns claim dicts (subject, chrom, start,
    end, lineage, rule): segments a sibling shares name `lineage`; reference
    segments a sibling lacks entirely name the other grandparent."""
    out: list[Claim] = []
    for subject, c in sib_segs.items():
        for t in c[c.chrom != "X"].to_dict("records"):
            # by_parent: only what lies inside the parent's segments
            if by_parent and not _overlaps(t, ref):
                continue
            out.append(Claim(subject=subject, chrom=t["chrom"], start=t["start"],
                             end=t["end"], lineage=lineage, rule="child shares it"))
        for s in ref[(ref.chrom != "X") & (ref.cM >= MIN_CM)].to_dict("records"):
            if not _overlaps(s, c):
                out.append(Claim(subject=subject, chrom=s["chrom"], start=s["start"],
                                 end=s["end"], lineage=OTHER[grandparent(lineage)],
                                 rule="child lacks it" + ("" if by_parent else
                                                          " (a sibling shares it)")))
    return out


def _overlaps(seg: Mapping[Hashable, Any], others: pd.DataFrame) -> bool:
    """True if any of `others` overlaps the segment `seg` (a row)."""
    o = others[others.chrom == seg["chrom"]]
    return bool((overlap(seg["start"], seg["end"], o.start.to_numpy(), o.end.to_numpy()) > 0).any())


def from_relatives(segments: pd.DataFrame, relatives: pd.DataFrame, sibs: Sequence[str],
                   parent: str | None = None) -> pd.DataFrame:
    """segments: segments.csv rows (subject, match, chrom, start, end, cM);
    relatives: relatives.csv rows (match, lineage, optional weight, note);
    sibs: the sibling keys; parent: the parent's key in `segments` (the
    mother), whose segments judge her side's relatives where she lists them.
    Without the parent, only siblings sharing some segment with the relative
    are judged: one with none may simply be missing from that match list.
    Returns claims for labels.label(); relatives naming no grandparent
    (lineage shorter than two letters) are skipped."""
    segs = segments.assign(chrom=segments.chrom.astype(str))
    rows: list[Claim] = []
    for rel in relatives.to_dict("records"):
        lineage = str(rel["lineage"]).strip()
        if len(lineage) < 2:
            continue
        mine = segs[segs.match == rel["match"]]
        have = {s: mine[mine.subject == s] for s in sibs if (mine.subject == s).any()}
        ref = mine[mine.subject == parent] if parent else mine.iloc[:0]
        by_parent = len(ref) > 0 and lineage[0] == "M"
        if not by_parent:
            if not have:
                continue
            ref = pd.concat(have.values()).sort_values(["chrom", "start"])
        new = claims(have if not by_parent else {s: mine[mine.subject == s] for s in sibs},
                     ref, lineage, by_parent)
        weight = rel.get("weight", WEIGHT)
        source = ("parent's and siblings' segments" if by_parent
                  else "siblings' segments: " + ", ".join(have))
        for r in new:
            r["match"], r["kind"], r["source"] = rel["match"], "lineage", source
            r["weight"] = WEIGHT if pd.isna(weight) else weight
            r["evidence"] = str(rel.get("note", "") or "")
        rows += new
    return _frame(rows)


def _frame(rows: Sequence[Claim]) -> pd.DataFrame:
    cols = ["assertion_id", "kind", "subject", "chrom", "start", "end", "match",
            "lineage", "weight", "rule", "evidence", "source"]
    if not rows:
        return pd.DataFrame(columns=cols)
    df = pd.DataFrame(rows).drop_duplicates(["subject", "chrom", "start", "end", "lineage", "match"])
    df["assertion_id"] = [f"relative:{r.match}:{r.subject}:{r.chrom}:{r.start}:{r.lineage}"
                          for r in df.itertuples()]
    return df[cols]
