"""Where a set of matches sits on the donors' genomes, and an index of the
clusters by it (docs/design/cluster-footprint.md).

    placed()      the placed segments worth grouping, optionally one code's;
    footprint()   the stretches two or more of them share, per donor;
    partings()    the pairs that abut there, which say the opposite;
    index()       one row per cluster: size, placed, lean, deepest stretch.

Placement asks which ancestor a segment came down from. This asks the other
way round: given a set of matches -- an in-common-with cluster, or those
placed under one lineage code -- which stretches of each donor's genome do
they occupy, and how many of them are on each. Nothing is inverted
computationally: `stretch_groups` is run with the match as the line instead
of the donor.

A stretch's membership is the matches sharing that stretch with the donor,
and that is all it is. They match the donor there, not each other: the
shared-match side says they share somewhere, the segment side says they are
here, and neither says they share *here*. Reading a stretch as a group of
people on one line would be inventing the conclusion the evidence is for.

Supporting code: no output file and no assertions. The pages are
ancestor_view(1) and views.md.
"""
from __future__ import annotations

import pandas as pd

from sg.genetics import stretch_groups as st

MIN_STRETCH_CM = 1.0    # shorter than this is vendor end noise, not a stretch worth a row
MIN_SEG_CM = 7.0        # the floor placement itself uses
MIN_MEMBERS = 2         # a cluster needs two placed members before there is a stretch to share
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


def _grouped(s: pd.DataFrame, gm, keep_one_way: bool):
    """(donor, chromosome, the matches' spans in cM, the grouping) for each
    donor and chromosome where two or more matches sit. One pass, because
    the stretches and the pairs that part company come from the same build.

    The caller has filtered to one copy -- the segments of one lineage code,
    or of one side -- since abutment across two copies is no evidence at all.
    """
    for (donor, chrom), g in s.groupby(["subject", "chrom"]):
        if g.match.nunique() < 2:
            continue
        f = pd.DataFrame(dict(chrom=str(chrom), line=g.match.to_numpy(),
                              start_cm=gm.cm(str(chrom), g.start.to_numpy(float)),
                              end_cm=gm.cm(str(chrom), g.end.to_numpy(float))))
        spans = list(zip(f.start_cm.astype(float), f.end_cm.astype(float), f.line))
        yield donor, str(chrom), spans, st.build(f, keep_one_way=keep_one_way)


def partings(s: pd.DataFrame, gm, keep_one_way: bool = True) -> pd.DataFrame:
    """The pairs that meet at a spot without overlapping, per donor: one
    match stops where the other starts.

    The sign a depth cannot carry. Two matches on one stretch may share an
    ancestor there; two that abut do not -- the copy came down from
    different ancestors on the two sides of that spot. `p_break` is the
    simulator's odds that the spot is a true break, by how many matches end
    at it (`stretch_groups.abutments`): the method, not yet the values.
    """
    rows = []
    for donor, chrom, _, grp in _grouped(s, gm, keep_one_way):
        for a in grp.abutments.itertuples():
            rows.append(dict(subject=donor, chrom=chrom, cm=round(a.cm, 1), stops=a.stops,
                             starts=a.starts, lines=a.lines, p_break=round(a.p_break, 2)))
    out = pd.DataFrame(rows, columns=["subject", "chrom", "cm", "stops", "starts", "lines",
                                      "p_break"])
    return out.sort_values(["p_break", "lines"], ascending=False) if len(out) else out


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
    for donor, chrom, spans, grp in _grouped(s, gm, keep_one_way):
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


def membership(nodes: pd.DataFrame) -> pd.DataFrame:
    """The clustered matches, one row each: subject, platform, cluster,
    match_key, match.

    A cluster is per run and per donor: Genetic Affairs cuts the graph
    afresh each time, so "cluster 7" of one donor's run is not the cluster 7
    of another's, and the two are never pooled here. Matches the run left
    unclustered carry no cluster and are dropped.
    """
    cols = ["subject", "platform", "cluster", "match_key", "match"]
    if nodes is None or not len(nodes) or "cluster" not in nodes:
        return pd.DataFrame(columns=cols)
    n = nodes.assign(cluster=nodes.cluster.astype(str).str.strip())
    return n[n.cluster.ne("") & n.cluster.ne("nan")][cols].drop_duplicates()


def unsaturated(nodes: pd.DataFrame, edges: pd.DataFrame, dense: float = 0.4):
    """(the nodes of the runs worth clustering, the runs refused as too dense).

    Above about half -- `icw_io.saturation`, and the same threshold the ICW
    report reads at -- an average match shares with much of the list, the
    clusters come out one block, and a footprint built from them is noise.
    Refused rather than drawn: an endogamous line is not a failure to show
    as a faint one.
    """
    from sg.readers import icw_io
    if nodes is None or not len(nodes):
        return pd.DataFrame(columns=["subject", "platform", "cluster", "match_key", "match"]), []
    keep, refused = [], []
    for (subject, platform), n in nodes.groupby(["subject", "platform"]):
        e = edges[(edges.subject == subject) & (edges.platform == platform)] \
            if edges is not None and len(edges) else pd.DataFrame(columns=["source", "a_key", "b_key"])
        share = icw_io.saturation(n, e)
        if share is not None and share >= dense:
            refused.append((subject, platform, share))
        else:
            keep.append(n)
    return (pd.concat(keep, ignore_index=True) if keep else nodes.iloc[:0]), refused


def _lean(s: pd.DataFrame) -> tuple[str, float]:
    """(the lineage code these segments carry most of, its share of their cM).

    What the cluster's placed DNA leans to, not a placement of the cluster:
    a cluster is a putative ancestor we have no name for, and the lean is
    the nearest thing the segments say about which one.
    """
    if not len(s) or "grandparent" not in s:
        return "", 0.0
    by = s.assign(code=s.grandparent.astype(str).str.strip())
    by = by[by.code.ne("") & by.code.ne("nan")].groupby("code").cM.sum()
    if not len(by) or by.sum() <= 0:
        return "", 0.0
    return str(by.idxmax()), float(by.max() / by.sum())


def index(nodes: pd.DataFrame, segs: pd.DataFrame, gm, code: str | None = None,
          top: int = MAX_SET, min_members: int = MIN_MEMBERS) -> pd.DataFrame:
    """One row per cluster: where to start browsing.

    Columns: subject, platform, cluster, members (the run's size), placed
    (how many of them have a segment here), cM (their placed cM here),
    donors, lean (the code the members' placed DNA leans to, read over all of
    it), share (how much of their placed cM is here), deepest and depth (the
    longest stretch two or more of them share, and how many are on it).

    With `code`, the row is about that lineage code: the stretches are the
    ones its members share there and nowhere else, which answers which copy
    the grouping runs on -- the caller's business, not `stretch_groups`'.
    `share` then separates a cluster of this ancestor's line from one merely
    passing through, which is what the column is for; with no code it is the
    lean's own share, so the column answers the same question of whichever
    code the row is about.

    Clusters with fewer than `min_members` placed members are left out: no
    stretch can be shared, so there is nothing to browse. A saturated run
    should be refused before it gets here (`icw_io.saturation`) -- above
    about half, everyone shares with everyone and the clusters say nothing.
    """
    cols = ["subject", "platform", "cluster", "members", "placed", "cM", "donors",
            "lean", "share", "deepest", "depth"]
    mem = membership(nodes)
    everything = placed(segs)
    if not len(mem) or not len(everything) or "match_key" not in everything:
        return pd.DataFrame(columns=cols)
    everything = everything[everything.match_key.isin(set(mem.match_key))]
    rows = []
    for (subject, platform, cluster), m in mem.groupby(["subject", "platform", "cluster"]):
        theirs = everything[everything.match_key.isin(set(m.match_key))]
        if "platform" in theirs:    # a key is only the same match on the same vendor's list
            theirs = theirs[theirs.platform.astype(str) == str(platform)]
        # The lean is read over everything the members have placed, wherever it
        # sits: how much of their DNA is this ancestor's is the question, and
        # asking it of the segments already filtered to the code would answer
        # itself. The rest of the row is this ancestor's segments alone.
        lean, lean_share = _lean(theirs)
        mine = theirs[theirs.grandparent.astype(str) == str(code)] if code is not None else theirs
        if mine.match_key.nunique() < min_members:
            continue
        # Always the share of the code the row is about: the one asked for,
        # or the lean where none was. Measured over everything the members
        # have placed either way.
        share = (float(mine.cM.sum() / theirs.cM.sum()) if theirs.cM.sum() else 0.0) \
            if code is not None else lean_share
        fp = footprint(top_matches(mine if code is not None else placed(mine, lean), top), gm)
        rows.append(dict(subject=subject, platform=platform, cluster=cluster, members=len(m),
                         placed=int(mine.match_key.nunique()), cM=round(float(mine.cM.sum()), 1),
                         donors=int(mine.subject.nunique()), lean=lean, share=round(share, 2),
                         deepest=float(fp.cM.max()) if len(fp) else 0.0,
                         depth=int(fp.depth.max()) if len(fp) else 0))
    out = pd.DataFrame(rows, columns=cols)
    return out.sort_values(["cM", "placed"], ascending=False) if len(out) else out
