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
import pandas as pd

from .intervals import overlap
from .lineage import OTHER, grandparent

MIN_CM = 10       # a reference segment a sibling lacks must be this long
WEIGHT = 10       # default vote weight of a relative (per SNP)


def claims(sib_segs, ref, lineage, by_parent):
    """sib_segs: {sibling key: that sibling's segments with the relative};
    ref: the parent's segments with the relative (by_parent) or the
    siblings' own, together. Returns claim dicts (subject, chrom, start,
    end, lineage, rule): segments a sibling shares name `lineage`; reference
    segments a sibling lacks entirely name the other grandparent."""
    out = []
    for subject, c in sib_segs.items():
        for t in c[c.chrom != "X"].itertuples():
            if by_parent:      # only what lies inside the parent's segments
                r = ref[ref.chrom == t.chrom]
                ov = overlap(t.start, t.end, r.start.to_numpy(), r.end.to_numpy())
                if not len(r) or ov.max() == 0:
                    continue
            out.append(dict(subject=subject, chrom=t.chrom, start=t.start,
                            end=t.end, lineage=lineage, rule="child shares it"))
        for s in ref[(ref.chrom != "X") & (ref.cM >= MIN_CM)].itertuples():
            cc = c[c.chrom == s.chrom]
            if not len(cc) or overlap(s.start, s.end, cc.start.to_numpy(),
                                      cc.end.to_numpy()).max() == 0:
                out.append(dict(subject=subject, chrom=s.chrom, start=s.start,
                                end=s.end, lineage=OTHER[grandparent(lineage)],
                                rule="child lacks it" + ("" if by_parent else
                                                         " (a sibling shares it)")))
    return out


def from_relatives(segments, relatives, sibs, parent=None):
    """segments: segments.csv rows (subject, match, chrom, start, end, cM);
    relatives: relatives.csv rows (match, lineage, optional weight, note);
    sibs: the sibling keys; parent: the parent's key in `segments` (the
    mother), whose segments judge her side's relatives where she lists them.
    Without the parent, only siblings sharing some segment with the relative
    are judged: one with none may simply be missing from that match list.
    Returns claims for labels.label(); relatives naming no grandparent
    (lineage shorter than two letters) are skipped."""
    segs = segments.assign(chrom=segments.chrom.astype(str))
    rows = []
    for rel in relatives.itertuples():
        lineage = str(rel.lineage).strip()
        if len(lineage) < 2:
            continue
        mine = segs[segs.match == rel.match]
        have = {s: mine[mine.subject == s] for s in sibs if (mine.subject == s).any()}
        ref = mine[mine.subject == parent] if parent else mine.iloc[:0]
        by_parent = len(ref) > 0 and lineage[0] == "M"
        if not by_parent:
            if not have:
                continue
            ref = pd.concat(have.values()).sort_values(["chrom", "start"])
        new = claims(have if not by_parent else {s: mine[mine.subject == s] for s in sibs},
                     ref, lineage, by_parent)
        weight = getattr(rel, "weight", WEIGHT)
        for r in new:
            r.update(match=rel.match, kind="lineage",
                     weight=WEIGHT if pd.isna(weight) else weight,
                     evidence=str(getattr(rel, "note", "") or ""),
                     source="parent's and siblings' segments" if by_parent
                            else "siblings' segments: " + ", ".join(have))
        rows += new
    return _frame(rows)


def _frame(rows):
    cols = ["assertion_id", "kind", "subject", "chrom", "start", "end", "match",
            "lineage", "weight", "rule", "evidence", "source"]
    if not rows:
        return pd.DataFrame(columns=cols)
    df = pd.DataFrame(rows).drop_duplicates(["subject", "chrom", "start", "end", "lineage", "match"])
    df["assertion_id"] = [f"relative:{r.match}:{r.subject}:{r.chrom}:{r.start}:{r.lineage}"
                          for r in df.itertuples()]
    return df[cols]
