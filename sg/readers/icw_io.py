"""Read in-common-with (ICW) evidence into one edge table: for a donor,
"match A and match B also match each other" (a shared match).

Sources:

- Genetic Affairs AutoCluster CSV (the one in each run's zip): one row per
  match with `Identifier` (MyHeritage: the match's kit, without "D-"),
  `Name`, `total shared cM`, `Cluster`, then one column per match
  ("12_Name"); a non-empty cell means the row and column matches share.
- Genetic Affairs node/edge CSVs (FTDNA runs, also used for Gephi): nodes
  with `index`, `name`, `cM`, `group`; edges `source,value,target` by index.
- FTDNA "in common with" match lists: the Family Finder match list
  filtered to one focal match; every row shares with the focal match.
  Exported, or an older paste from the web page (ftdna_io.read_matches).

Columns out: subject, platform, a_key, b_key, a, b, source. Keys follow
the segment readers (`match_key`): MyHeritage "D-<kit>", FTDNA the
normalised name. Nodes: subject, platform, match_key, match, cM, cluster.

An edge is weak, symmetric evidence; see docs/genetics.md, "Shared matches".
"""
import csv
import io
import re
from pathlib import Path

import pandas as pd

from sg.readers import ftdna_io
from sg.common import identity


def autocluster_matrix(path, subject, platform="MyHeritage"):
    # the table ends at the first blank line; a footer lists matches left
    # out (no shared match within the run's limits), as comma-separated names
    lines = Path(path).read_text(encoding="utf-8-sig").splitlines()
    end = next((k for k, l in enumerate(lines) if k and (not l.strip() or l.startswith("#"))), len(lines))
    d = pd.read_csv(io.StringIO("\n".join(lines[:end])), dtype=str)
    cols = [c for c in d.columns if re.match(r"^\d+_", c)]
    if platform == "MyHeritage":
        keys = ("D-" + d["Identifier"].str.strip().str.upper()).tolist()
    else:
        keys = d["Name"].map(ftdna_io._key).tolist()
    nodes = pd.DataFrame(dict(subject=subject, platform=platform, match_key=keys,
                              match=d["Name"].str.strip(),
                              cM=pd.to_numeric(d["total shared cM"], errors="coerce"),
                              cluster=d["Cluster"], tree_url=d.get("Tree"),
                              tree_size=pd.to_numeric(d.get("Tree Person Count"), errors="coerce"),
                              notes=d.get("Notes")))
    pos = {int(c.split("_", 1)[0]): i for i, c in enumerate(cols)}   # column number -> row
    rows = []
    for i, r in d.iterrows():
        for c in cols:
            if pd.notna(r[c]) and str(r[c]).strip():
                j = pos[int(c.split("_", 1)[0])]
                if j != i:
                    a, b = sorted((i, j))
                    rows.append((a, b))
    e = pd.DataFrame(sorted(set(rows)), columns=["i", "j"])
    return nodes, _edges(nodes, e, Path(path).name)


def autocluster_window(path):
    """Every match an AutoCluster run included, clustered or not, and the
    run's cM window: (ids, names, min_cm, max_cm). Clustered rows carry the
    MyHeritage kit ("D-<kit>"); the footer lists the rest by name only
    (matches with no shared match, and singletons). The window comes from
    the run's HTML next to the CSV (globalInfo: min_cm, max_cm)."""
    lines = Path(path).read_text(encoding="utf-8-sig").splitlines()
    end = next((k for k, l in enumerate(lines) if k and (not l.strip() or l.startswith("#"))), len(lines))
    d = pd.read_csv(io.StringIO("\n".join(lines[:end])), dtype=str)
    ids = set("D-" + d["Identifier"].str.strip().str.upper())
    names = set(d["Name"].map(name_key))
    for l in lines[end:]:
        if l.strip() and not l.startswith("#"):
            names |= {name_key(n) for n in next(csv.reader([l])) if n.strip()}
    lo = hi = None
    html = Path(path).with_suffix(".html")
    if html.exists():
        t = html.read_text(encoding="utf-8")
        m1, m2 = re.search(r"min_cm:\s*([\d.]+)", t), re.search(r"max_cm:\s*([\d.]+)", t)
        lo, hi = (float(m1.group(1)) if m1 else None), (float(m2.group(1)) if m2 else None)
    return ids, names, lo, hi


name_key = identity.name_key


def ga_nodes_edges(nodes_path, edges_path, subject, platform="FTDNA", exclude_values=()):
    """`value` is an edge code from Genetic Affairs whose meaning is not
    documented here; on one FTDNA run, edges with value 231 joined matches
    placed on different parents' sides far more often than 232 or 250, so
    callers can leave codes out."""
    n = pd.read_csv(nodes_path, encoding="utf-8-sig", dtype=str)
    e = pd.read_csv(edges_path, encoding="utf-8-sig", dtype=str).dropna(subset=["source", "target"])
    if exclude_values:
        e = e[~e["value"].astype(int).isin([int(v) for v in exclude_values])]
    n["index"] = n["index"].astype(int)
    n = n.sort_values("index").set_index("index")
    nodes = pd.DataFrame(dict(subject=subject, platform=platform,
                              match_key=n["name"].map(ftdna_io._key), match=n["name"].str.strip(),
                              cM=pd.to_numeric(n["cM"], errors="coerce"),
                              cluster=n["group"])).reset_index(drop=False).rename(columns={"index": "i"})
    ij = pd.DataFrame(dict(i=e.source.astype(int), j=e.target.astype(int)))
    pos = {idx: k for k, idx in enumerate(nodes["i"])}
    ij = ij[ij.i.isin(pos) & ij.j.isin(pos)]
    ij = pd.DataFrame(dict(i=ij.i.map(pos), j=ij.j.map(pos)))
    return nodes.drop(columns="i"), _edges(nodes.drop(columns="i"), ij,
                                            f"{Path(nodes_path).name} + {Path(edges_path).name}")


def ftdna_icw_list(path, subject, focal):
    """`focal`: the match the list was filtered on, as written in the match
    list. An export or a pasted web table (ftdna_io.read_matches)."""
    m = ftdna_io.read_matches(path, subject)
    fk = ftdna_io._key(ftdna_io._TITLE.sub("", focal.strip()))
    nodes = pd.DataFrame(dict(subject=subject, platform="FTDNA", match_key=m.match_key,
                              match=m["Full Name"].str.strip(), cM=m.shared_cM, cluster=""))
    e = pd.DataFrame(dict(subject=subject, platform="FTDNA", a_key=fk, b_key=nodes.match_key,
                          a=focal, b=nodes.match, source=Path(path).name))
    return nodes, e[e.b_key != fk]


def _edges(nodes, ij, source):
    a, b = nodes.iloc[ij.i.to_numpy()], nodes.iloc[ij.j.to_numpy()]
    return pd.DataFrame(dict(subject=nodes.subject.iloc[0], platform=nodes.platform.iloc[0],
                             a_key=a.match_key.to_numpy(), b_key=b.match_key.to_numpy(),
                             a=a.match.to_numpy(), b=b.match.to_numpy(), source=source))


def segments_icw(paths, subject, platform, focal):
    """A chromosome-browser export filtered to the matches one person
    shares with, as the user labelled it ("- gem med Anna Exempel"):
    everyone in it shares DNA with that match, so it carries the same
    evidence as an "in common with" match list, with segments besides
    (those stay in [[segment_exports]]; here only who is in the file).
    `focal` is the match it was filtered on, spelt as the match list has
    it; a name no list knows makes a hub nobody else shares with."""
    from sg.readers import myheritage_io
    read = ftdna_io.read_segments if platform == "FTDNA" else myheritage_io.read_segments
    segs = pd.concat([read(p, subject) for p in paths], ignore_index=True)
    per = segs.groupby(["match_key", "match"], as_index=False).cM.sum()
    nodes = pd.DataFrame(dict(subject=subject, platform=platform, match_key=per.match_key,
                              match=per.match, cM=per.cM, cluster=""))
    fk = _focal_key(focal, platform)
    e = pd.DataFrame(dict(subject=subject, platform=platform, a_key=fk, b_key=nodes.match_key,
                          a=focal, b=nodes.match, source=Path(paths[0]).name))
    return nodes, e[e.b_key != fk]


def _focal_key(focal, platform):
    """The focal match's key as the segment readers write it."""
    if platform == "FTDNA":
        return ftdna_io._key(ftdna_io._TITLE.sub("", focal.strip()))
    return "name:" + re.sub(r"\s+", " ", focal.strip().lower())


def saturation(nodes, edges):
    """The share of the others an average match shares with, over the
    sources that say who shares with whom. Above about half there is
    nothing for clustering to find: in an endogamous line everyone shares
    with everyone, and the diagram comes out one block. A list filtered
    to one match is a star around it and says nothing about the rest, so
    each source is weighed on its own and the stars are left out; with
    nothing else there is no answer."""
    pairs = set()
    for _, e in edges.groupby("source"):
        if e.a_key.nunique() > 1:
            pairs |= {frozenset((a, b)) for a, b in zip(e.a_key, e.b_key) if a != b}
    n = len(nodes)
    return 2 * len(pairs) / (n * (n - 1)) if n > 2 and pairs else None


def load(cfg):
    """[[icw]] entries in family.toml:
         kind = "autocluster" | "ga_nodes_edges" | "ftdna_icw" | "segments"
         subject, platform, file (or nodes + edges), focal (ftdna_icw,
         segments; `file` may be a panel's pages as a list)."""
    from sg.common import config
    N, E = [], []
    for x in cfg.get("icw", []):
        if x["kind"] == "autocluster":
            n, e = autocluster_matrix(config.path(cfg, x["file"]), x["subject"], x.get("platform", "MyHeritage"))
        elif x["kind"] == "ga_nodes_edges":
            n, e = ga_nodes_edges(config.path(cfg, x["nodes"]), config.path(cfg, x["edges"]),
                                  x["subject"], x.get("platform", "FTDNA"), x.get("exclude_values", ()))
        elif x["kind"] == "ftdna_icw":
            n, e = ftdna_icw_list(config.path(cfg, x["file"]), x["subject"], x["focal"])
        elif x["kind"] == "segments":
            files = x["file"] if isinstance(x["file"], list) else [x["file"]]
            n, e = segments_icw([config.path(cfg, f) for f in files], x["subject"],
                                x.get("platform", "FTDNA"), x["focal"])
        else:
            raise ValueError(x["kind"])
        N.append(n); E.append(e)
    if not N:
        return pd.DataFrame(), pd.DataFrame()
    return pd.concat(N, ignore_index=True), pd.concat(E, ignore_index=True)
