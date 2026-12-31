"""The clusters: the index, and one cluster's page (cluster_view(1)).

A cluster is a putative ancestor we have no name for yet. Its members share
with each other, so they are probably one line; what we want of them is not
a list of names but the stretches of each donor's genome they occupy
([design/cluster-footprint.md](../../docs/design/cluster-footprint.md)).

With no arguments the index: every run's clusters with two or more members
placed, what each leans to and how deep its deepest stretch is, which is
where browsing starts. With a donor and a cluster, that cluster's page, in
four sections: the members with what their own segments point at, the
footprint per donor and copy, the pairs that part company there, and what
the cluster as a whole leans to.

The footprint runs per lineage code, one copy at a time, because abutment
across two copies is no evidence at all. The grouping is read as inference
reads it, as the ancestor page does: a spot needs ends of two different
matches, and a segment running past vetoes it.

Links out, not duplication: a member opens their match report, a stretch
opens the locus view. Those pages are written by their own tools, so a link
is dead until the tool has been run for that match or place.

Nothing is written back: the page states what is observed, and asserts
nothing. It names matches, who are living people, so it is private.
"""
from __future__ import annotations

import re
import sys

import pandas as pd

from sg.common import intervals as iv
from sg.genetics import footprints as foot
from sg.views.ancestor_view import PAGE, md_table, page_html

MAX_ROWS = 12           # stretches listed per donor and copy, the longest first
MAX_PARTINGS = 12       # abutting pairs listed, the likeliest break first
MAX_MEMBERS = 6         # members named on a stretch, counted above it

__all__ = ["PAGE", "page_html", "build", "build_index", "members", "render_md",
           "render_index", "report_link", "locus_link", "page_name"]


def report_link(match: str) -> str:
    """The match report's file for this match, as match_view(1) names it."""
    return "report_" + re.sub(r"\W+", "_", str(match).lower())[:40] + ".html"


def locus_link(chrom: str, cm: float, gm) -> str:
    """The locus view's file for the place this stretch starts.

    locus_view(1) is asked for a position in Mb and names its file for it,
    so the cM a stretch is measured in is turned back on the map.
    """
    mb = gm.bp(str(chrom), float(cm)) / 1e6
    return f"locus_chr{chrom}_{mb:g}Mb.html"


def members(nodes: pd.DataFrame, subject: str, platform: str, cluster: str) -> pd.DataFrame:
    """The matches in one run's cluster: match_key, match, cM, tree."""
    m = foot.membership(nodes)
    m = m[(m.subject.astype(str) == str(subject)) & (m.platform.astype(str) == str(platform))
          & (m.cluster.astype(str) == str(cluster))]
    if not len(m):
        return pd.DataFrame(columns=["match_key", "match", "cM", "tree_size", "tree_url"])
    extra = [c for c in ("cM", "tree_size", "tree_url") if c in nodes]
    keys = nodes[nodes.match_key.isin(set(m.match_key))
                 & (nodes.platform.astype(str) == str(platform))]
    out = m.merge(keys[["match_key", *extra]].drop_duplicates("match_key"), on="match_key",
                  how="left")
    return out.sort_values("cM", ascending=False) if "cM" in out else out


def runs_of(nodes: pd.DataFrame) -> list[tuple[str, str]]:
    """The (donor, vendor) runs that hold clusters, as the data spells them."""
    m = foot.membership(nodes)
    if not len(m):
        return []
    pairs = m[["subject", "platform"]].astype(str).drop_duplicates()
    return sorted((s, p) for s, p in pairs.itertuples(index=False))


def resolve_run(nodes: pd.DataFrame, subject: str, platform: str) -> tuple[str, str]:
    """One run's own spelling of a donor and vendor, found whatever the case.

    The index writes both folded down, while the data keeps the vendor's own
    (MyHeritage, FTDNA), so a name copied off a link would miss and read as
    an absent cluster rather than a misspelt flag. What was asked for comes
    back when no run fits, so the caller reports it in the asker's words.
    """
    want = (str(subject).casefold(), str(platform).casefold())
    for s, p in runs_of(nodes):
        if (s.casefold(), p.casefold()) == want:
            return s, p
    return str(subject), str(platform)


def placed_of(segs: pd.DataFrame, mem: pd.DataFrame, platform: str) -> pd.DataFrame:
    """The members' placed segments, on the autosomes and above the floor."""
    s = foot.placed(segs)
    if not len(s) or not len(mem):
        return s.iloc[:0]
    s = s[s.match_key.isin(set(mem.match_key))]
    return s[s.platform.astype(str) == str(platform)] if "platform" in s else s


def codes_of(s: pd.DataFrame) -> list[str]:
    """The lineage codes these segments are placed on, most cM first.

    Each is one copy, which is what the grouping must be run on: a cluster
    whose members sit on two of them is told as two footprints, not one.
    """
    if not len(s) or "grandparent" not in s:
        return []
    by = s.assign(code=s.grandparent.astype(str).str.strip())
    by = by[by.code.ne("") & by.code.ne("nan")].groupby("code").cM.sum()
    return [str(c) for c in by.sort_values(ascending=False).index]


def _points_at(rank: pd.DataFrame | None, key: str) -> str:
    """What a match's own segments point at, from `deep_labels.rank`."""
    if rank is None or not len(rank) or "match_key" not in rank:
        return ""
    r = rank[rank.match_key.astype(str) == str(key)]
    if not len(r):
        return ""
    r = r.iloc[0]
    who = str(r.get("ancestor") or "")
    branch = str(r.get("branch") or "")
    return f"{branch} → {who}" if who else branch


def _named(on: list, short) -> str:
    named = [short(m) for m in on]
    return ", ".join(named) if len(named) <= MAX_MEMBERS else f"{len(named)} matches"


def render_md(subject: str, platform: str, cluster: str, mem: pd.DataFrame, s: pd.DataFrame,
              foots: dict, parts: dict, rank=None, name=str, short=str, gm=None) -> str:
    """The report, as Markdown."""
    out = [f"# Cluster {cluster} of {name(subject)}'s {platform} run\n",
           f"{len(mem)} matches who share with each other, so probably one line. "
           "This page says where their DNA sits on the donors, not who they descend from: "
           "the cluster is a putative ancestor with no name yet.\n"]

    out.append("\n## Who is in it\n")
    rows = []
    for x in mem.itertuples():
        here = s[s.match_key == x.match_key]
        tree = ""
        if getattr(x, "tree_size", None) == getattr(x, "tree_size", None) and \
                getattr(x, "tree_size", None):
            tree = f"{int(x.tree_size)} people"
        rows.append([f"[{short(x.match)}]({report_link(x.match)})",
                     f"{getattr(x, 'cM', float('nan')):.0f}" if "cM" in mem else "",
                     f"{here.cM.sum():.0f}" if len(here) else "—",
                     ", ".join(sorted(name(d) for d in here.subject.unique())) or "—",
                     _points_at(rank, x.match_key) or "—", tree or "—"])
    out.append(md_table(["match", "cM in the run", "cM placed", "on donors", "points at", "tree"],
                      rows))
    out.append("\nThe cM in the run is what the vendor reported to the donor whose list this "
               "cluster came from; the cM placed is what has been sorted to a grandparent, on "
               "any donor. A match with no placed cM is in the cluster on shared matches "
               "alone.\n")

    out.append("\n## Where they sit\n")
    if not foots:
        out.append("_no two members share a stretch of any copy: nothing to group yet._\n")
    for code, fp in foots.items():
        out.append(f"\n### {code}\n")
        for donor, g in fp.groupby("subject"):
            out.append(f"\n**{name(donor)}**\n")
            out.append(md_table(["chromosome", "from", "to", "cM", "members", "who"],
                              [[x.chrom,
                                f"[{x.start_cm}]({locus_link(x.chrom, x.start_cm, gm)})"
                                if gm is not None else x.start_cm,
                                x.end_cm, x.cM, x.depth, _named(x.members, short)]
                               for x in g.head(MAX_ROWS).itertuples()]))
            if len(g) > MAX_ROWS:
                out.append(f"\n_{len(g) - MAX_ROWS} shorter stretches not listed._\n")
    out.append("\nOne copy at a time, named by the lineage code: abutment across two copies is "
               "no evidence at all. **cM** is the part of the stretch the members actually hold "
               "in common, and **members** how many are on its deepest place. They match the "
               "donor there, not each other — neither side says they share *there*.\n")

    out.append("\n## Who parts company\n")
    any_part = False
    for code, pt in parts.items():
        if not len(pt):
            continue
        any_part = True
        out.append(f"\n### {code}\n")
        out.append(md_table(["donor", "chromosome", "at", "stops", "starts", "ends there", "odds"],
                          [[name(x.subject), x.chrom, x.cm, short(x.stops), short(x.starts),
                            x.lines, f"{x.p_break:.0%}"]
                           for x in pt.head(MAX_PARTINGS).itertuples()]))
    if not any_part:
        out.append("_no two members abut on any copy._\n")
    out.append("\nOne member stops where another starts, without overlap: on the two sides of "
               "that spot the donor's copy came down from different ancestors, so those two are "
               "*not* on one line there. The odds are the simulator's for a spot with that many "
               "ends — the method, not yet the values.\n")

    out.append("\n## What it leans to\n")
    codes = codes_of(s)
    if codes:
        by = s.assign(code=s.grandparent.astype(str)).groupby("code").cM.sum()
        rest = f", and the rest is spread over {', '.join(codes[1:4])}" if len(codes) > 1 else ""
        out.append(f"Of the {by.sum():.0f} cM this cluster has placed, "
                   f"{by[codes[0]] / by.sum():.0%} is {codes[0]}{rest}. A cluster of one line "
                   "should lean hard; one spread over several is passing through, or the run "
                   "cut too wide.\n")
    else:
        out.append("No member has a placed segment, so there is nothing to lean on.\n")
    out.append("\nMembership is this run's cut of this donor's list. Another run, or another "
               "donor, cuts differently, and its cluster of the same people is a different "
               "object — they are never pooled here.\n")
    return "".join(out)


def page_name(subject: str, platform: str, cluster: str) -> str:
    """The file one cluster's page is written to, and linked by."""
    return "cluster_" + re.sub(r"\W+", "_", f"{subject}_{platform}_{cluster}".lower())


def render_index(ix: pd.DataFrame, refused: list, name=str) -> str:
    """The index, as Markdown: every cluster worth opening, by run."""
    runs = ix.groupby(["subject", "platform"]).ngroups if len(ix) else 0
    out = ["# Clusters\n",
           f"{len(ix)} clusters over {runs} runs, each with two or more members placed. "
           "Browsing starts here rather than at a match: a cluster's members share with each "
           "other, so they are probably one line, and the question is which part of which "
           "donor they sit on.\n"]
    if not len(ix):
        out.append("\n_no run has a cluster with two placed members yet._\n")
    for (subject, platform), g in ix.groupby(["subject", "platform"]):
        out.append(f"\n## {name(subject)}, {platform}\n")
        out.append(md_table(["cluster", "members", "placed", "cM", "donors", "leans to",
                             "share", "deepest", "depth"],
                            [[f"[{x.cluster}]({page_name(subject, platform, x.cluster)}.html)",
                              x.members, x.placed, f"{x.cM:.0f}", x.donors, x.lean or "—",
                              f"{x.share:.0%}", f"{x.deepest:.1f}", x.depth]
                             for x in g.itertuples()]))
    out.append("\n**Leans to** is the lineage code holding most of the members' placed cM, and "
               "**share** how much. A cluster of one line should lean hard; one spread over "
               "several codes is passing through, or the run cut too wide. **Deepest** is the "
               "longest stretch two or more members hold in common on one donor's copy, and "
               "**depth** how many are on it. A depth of none means no two of them overlap "
               "anywhere: they are a cluster on shared matches alone. A dash under **leans "
               "to** means none of their DNA is sorted to a grandparent yet, only to a "
               "side.\n")
    out.append("\nMembership is each run's own cut of one donor's match list. Genetic Affairs "
               "cuts afresh every time, so cluster 1 of one run is not cluster 1 of another, "
               "and the same people appear under several numberings. They are never pooled "
               "here: pooling them would need a rule for when two runs' clusters are the same "
               "object, which is an open question.\n")
    out.append("\nA cluster's own page opens from its number, once `sg cluster_view SUBJECT "
               "CLUSTER` has written it; the link is dead until then.\n")
    for subject, platform, share in refused:
        out.append(f"\n_{name(subject)}'s {platform} run is left out: an average match there "
                   f"shares with {share:.0%} of the others, so its clusters come out one block "
                   f"and a footprint built from them would be noise._\n")
    return "".join(out)


def build_index(cfg):
    """The index over every run: (markdown, counts)."""
    from sg.common import config, outputs
    from sg.readers import icw_io
    D = cfg["data_dir"]
    gm = iv.GeneticMap.load(cfg, quiet=True)
    segs = outputs.read(D, "placed_segments.csv", dtype={"chrom": str})
    nodes, edges = icw_io.load(cfg)
    keep, refused = foot.unsaturated(nodes, edges)
    ix = foot.index(keep, segs, gm)
    md = render_index(ix, refused, name=lambda d: config.display_name(cfg, d))
    return md, dict(clusters=len(ix), runs=ix.groupby(["subject", "platform"]).ngroups
                    if len(ix) else 0, refused=len(refused),
                    shared=int((ix.depth >= 2).sum()) if len(ix) else 0)


def build(cfg, subject: str, cluster: str, platform: str = "MyHeritage"):
    """Read what the page needs and render it. Returns (markdown, counts)."""
    from sg.common import config, outputs
    from sg.readers import icw_io
    D = cfg["data_dir"]
    gm = iv.GeneticMap.load(cfg, quiet=True)
    segs = outputs.read(D, "placed_segments.csv", dtype={"chrom": str})
    nodes, _ = icw_io.load(cfg)
    subject, platform = resolve_run(nodes, subject, platform)
    mem = members(nodes, subject, platform, cluster)
    if not len(mem):
        runs = ", ".join(f"{s} {p}" for s, p in runs_of(nodes))
        raise SystemExit(f"no cluster {cluster} in {subject}'s {platform} run"
                         + (f"; the runs are: {runs}" if runs else ""))
    s = placed_of(segs, mem, platform)
    rank = None
    try:
        from sg.genetics import deep_labels
        blocks = outputs.read(D, "copy_model_blocks.csv", dtype={"chrom": str})
        rank = deep_labels.rank(blocks, s)
    except (FileNotFoundError, KeyError, ValueError, AttributeError) as e:
        print("no deep labels:", e)       # the page stands without them
    foots, parts = {}, {}
    for code in codes_of(s):
        here = s[s.grandparent.astype(str) == code]
        fp = foot.footprint(here, gm)
        if len(fp):
            foots[code] = fp
        pt = foot.partings(here, gm)
        if len(pt):
            parts[code] = pt
    md = render_md(subject, platform, cluster, mem, s, foots, parts, rank=rank,
                   name=lambda d: config.display_name(cfg, d),
                   short=lambda m: str(m).split()[0], gm=gm)
    return md, dict(members=len(mem), placed=int(s.match_key.nunique()) if len(s) else 0,
                    copies=len(foots), stretches=sum(len(f) for f in foots.values()),
                    partings=sum(len(p) for p in parts.values()))


def _write(cfg, a, md: str, stem: str):
    from pathlib import Path

    from sg.common import config
    out = Path(a.out) if a.out else config.path(cfg, f"{stem}.md")
    out.write_text(md, encoding="utf-8")
    page = out.with_suffix(".html")
    page.write_text(page_html(md, md.splitlines()[0].lstrip("# ")), encoding="utf-8")
    return page


def run(cfg, a):
    if not a.cluster:                   # no cluster named: the index over every run
        md, n = build_index(cfg)
        page = _write(cfg, a, md, "clusters")
        print(f"{n['clusters']} clusters on {n['runs']} runs, {n['shared']} with a shared "
              f"stretch, {n['refused']} runs refused as saturated -> {page}")
        return 0
    md, n = build(cfg, a.subject, a.cluster, a.platform)
    page = _write(cfg, a, md, page_name(a.subject, a.platform, a.cluster))
    print(f"cluster {a.cluster}: {n['members']} members, {n['placed']} placed, "
          f"{n['stretches']} stretches on {n['copies']} copies, {n['partings']} partings "
          f"-> {page}")
    return 0


def main():
    import argparse

    from sg.common import config
    p = argparse.ArgumentParser(
        description="The clusters: the index with no arguments, one cluster's page with them.")
    p.add_argument("subject", nargs="?", help="the donor whose run the cluster comes from")
    p.add_argument("cluster", nargs="?", help="the cluster's number in that run; "
                                              "left out, the index over every run is written")
    p.add_argument("--platform", default="MyHeritage", help="the vendor's list (default MyHeritage)")
    p.add_argument("--out", help="where to write the report (default: the data folder)")
    return run(config.load(), p.parse_args())


if __name__ == "__main__":
    sys.exit(main())
