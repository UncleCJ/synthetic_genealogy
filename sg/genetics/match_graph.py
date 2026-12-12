"""One graph of matches from several donors' segment lists and shared-match
runs, with observability, for analysis and for Gephi.

Nodes: every match in a MyHeritage segment list (full or one-to-many), and
the matches the AutoCluster runs add; the runs alone give the shared-match
edges. A one-to-many list names its matches without IDs: they join the
other sources by name (known_ids, by_id).

Every match pair carries `observable` (runs in which both matches were
included) and `reported` (runs reporting the pair as sharing); support =
reported / observable. A donor-to-match layer is kept beside the
shared-match graph, with node attributes from the placement and the tree, and
edges between differently placed matches are listed.

Sketch. MyHeritage only (stable match IDs); FTDNA runs key matches by
name and are left out.

How it works: docs/genetics.md, "Shared matches".
"""
from collections import defaultdict
from itertools import combinations
from pathlib import Path

import pandas as pd

from sg.common import outputs

from sg.readers import icw_io
from sg.common import lineage as lin

GP = lin.GRANDPARENTS


def run_members(path, name_to_key):
    """(keys included in the run, set of reported pairs)."""
    nodes, edges = icw_io.autocluster_matrix(path, "?", "MyHeritage")
    ids, names, lo, hi = icw_io.autocluster_window(path)
    members = set(ids) | {name_to_key[n] for n in names if n in name_to_key}
    pairs = {tuple(sorted(p)) for p in zip(edges.a_key, edges.b_key)}
    cm = dict(zip(nodes.match_key, nodes.cM))      # clustered rows carry total cM
    return members, pairs, (lo, hi), cm


def pooled_label(placed, couple_share=lin.COUPLE_MIN_SHARE, couple_cm=lin.COUPLE_MIN_CM):
    """match_key -> (label, cM by grandparent) pooled over donors."""
    g = placed.groupby("match_key")[list(GP)].sum()
    out = {}
    for k, r in g.iterrows():
        tot = r.sum()
        if tot <= 0:
            continue
        label = r.idxmax()
        for side in "FM":
            a, b = r[side + "F"], r[side + "M"]
            if a + b >= couple_cm and min(a, b) / (a + b) >= couple_share:
                label = side
        out[k] = (label, r.to_dict())
    return out


def known_ids(cfg, placed):
    """Normalised name -> MyHeritage match ID, from every source that
    carries IDs: full segment lists, match lists and AutoCluster runs
    (kits.match_entries). Names with more than one ID are left out."""
    from sg.common import kits
    ent = kits.match_entries(cfg)
    ent = ent[ent.platform.str.startswith("MyHeritage")]
    rows = pd.concat([placed[["match_key", "match"]], ent[["match_key", "match"]]])
    rows = rows[~rows.match_key.str.startswith("name:")].drop_duplicates()
    ids = rows.assign(n=rows.match.map(icw_io.name_key)).groupby("n").match_key.unique()
    return {n: ks[0] for n, ks in ids.items() if len(ks) == 1}


def by_id(df, ids):
    """One-to-many lists carry names only (match_key "name:..."): give such
    rows the match's ID where another source knows the name (known_ids);
    the rest keep the name key, which still joins one-to-many lists."""
    named = df.match_key.str.startswith("name:")
    new = df.match.map(icw_io.name_key).map(ids)
    return df.assign(match_key=df.match_key.where(~named | new.isna(), new))


def myheritage_rows(cfg):
    """Placed matches and segments on MyHeritage, from every group (the full
    lists and the one-to-many selections), keyed by ID where known (by_id).
    A match a donor has in more than one group counts once: the group
    placing the most cM, so pooling over donors adds each donor's evidence
    once."""
    D = cfg["data_dir"]
    placed = outputs.read(D, "placed_matches.csv")
    placed = placed[placed.platform.str.startswith("MyHeritage")]
    ids = known_ids(cfg, placed)
    segs = outputs.read(D, "placed_segments.csv", usecols=["platform", "subject", "match_key", "match", "cM"])
    segs = segs[segs.platform.str.startswith("MyHeritage")]
    return one_per_donor(by_id(placed, ids), by_id(segs, ids))


def one_per_donor(placed, segs):
    """A match a donor has in several groups: keep the group placing the
    most cM, its placed row and its segments (a pair with no placed row
    keeps its full-list segments)."""
    placed = (placed.sort_values("placed_cM", ascending=False)
              .drop_duplicates(["match_key", "subject"]))
    keep = placed.set_index(["match_key", "subject"]).platform
    by = pd.MultiIndex.from_frame(segs[["match_key", "subject"]])
    chosen = keep.reindex(by).to_numpy()
    segs = segs[(segs.platform.to_numpy() == chosen) | (pd.isna(chosen) & (segs.platform == "MyHeritage").to_numpy())]
    return placed, segs


def build(cfg):
    import networkx as nx
    D = cfg["data_dir"]
    runs = [x for x in cfg.get("icw", []) if x["kind"] == "autocluster" and x.get("platform", "MyHeritage") == "MyHeritage"]
    placed, segs = myheritage_rows(cfg)
    names = segs.drop_duplicates("match_key")[["match_key", "match"]]
    nk = names.assign(n=names.match.map(icw_io.name_key)).groupby("n").match_key.agg(list)
    name_to_key = {n: ks[0] for n, ks in nk.items() if len(ks) == 1}   # unambiguous names only
    observable, reported, donor_cm = defaultdict(int), defaultdict(int), defaultdict(dict)
    run_info = []
    for x in runs:
        members, pairs, win, run_cm = run_members(D / x["file"], name_to_key)
        run_info.append((x["subject"], Path(x["file"]).name, len(members), len(pairs), win))
        for p in combinations(sorted(members), 2):
            observable[p] += 1
        for p in pairs:
            reported[p] += 1
        for k in members:
            v = run_cm.get(k)
            old = donor_cm[k].get(x["subject"])
            # in the run: its total cM if clustered, else "in window" (lower bound)
            donor_cm[k][x["subject"]] = max(v or 0, old or 0) or win[0]
    # every segment list adds its matches; the runs add the rest
    cm = segs.groupby(["match_key", "subject"]).cM.sum()
    for (k, s), v in cm.items():
        donor_cm[k][s] = round(max(v, donor_cm[k].get(s) or 0), 1)
    labels = pooled_label(placed)
    deep = {}
    if cfg.get("gedcom"):
        from sg.views import dnapainter_export
        from sg.readers import gedcom_io
        tree, proband = gedcom_io.load(cfg)
        deep = dnapainter_export.deep_codes(tree, proband, placed)
    G = nx.Graph()
    key_name = dict(zip(names.match_key, names.match))
    for x in runs:                                   # matches known only from the runs
        n_, _ = icw_io.autocluster_matrix(D / x["file"], "?", "MyHeritage")
        for k, m in zip(n_.match_key, n_.match):
            key_name.setdefault(k, m)
    for k, t in donor_cm.items():
        lab, by = labels.get(k, ("", {}))
        G.add_node(k, label=key_name.get(k, k), kind="match", placement=lab or "unplaced",
                   deep=deep.get(k, ""), donors=len(t),
                   max_cM=float(max([v for v in t.values() if v] or [0])),
                   **{f"cM_{s}": float(v or 0) for s, v in t.items()},
                   **{f"gp_{g}": float(round(by.get(g, 0), 1)) for g in GP})
    for p, r in reported.items():
        if p[0] in G and p[1] in G:
            o = max(observable[p], r)
            G.add_edge(*p, kind="shared match", reported=r, observable=o, support=float(round(r / o, 2)), weight=float(r / o))
    for s in {s for t in donor_cm.values() for s in t}:
        G.add_node(f"donor:{s}", label=s, kind="donor", placement="donor", deep="", donors=0, max_cM=0.0)
    for k, t in donor_cm.items():
        for s, v in t.items():
            G.add_edge(f"donor:{s}", k, kind="shares", cM=float(v or 0), weight=0.0)   # bipartite layer
    return G, run_info, observable, reported


def summary(G):
    import networkx as nx
    M = G.subgraph([n for n, d in G.nodes(data=True) if d["kind"] == "match"])
    E = [(u, v, d) for u, v, d in M.edges(data=True) if d.get("kind") == "shared match"]
    lab = nx.get_node_attributes(M, "placement")
    out = {"matches": M.number_of_nodes(), "shared-match edges": len(E)}
    out["edges seen in every run that could see them"] = sum(d["support"] == 1 and d["observable"] > 1 for *_, d in E)
    out["edges seen in only some runs that could see them"] = sum(d["support"] < 1 for *_, d in E)
    # agreement of the graph with the placement (both ends at grandparent level)
    gp = [(lab[u], lab[v]) for u, v, _ in E if lab[u] in GP and lab[v] in GP]
    same = sum(a == b for a, b in gp)
    side = sum(a[0] == b[0] for a, b in gp)
    out["edges between placed matches"] = len(gp)
    out["... same grandparent"] = same
    out["... same parent's side"] = side
    from collections import Counter
    c = Counter(l for l in lab.values() if l in GP)
    n = sum(c.values())
    exp = sum((v / n) ** 2 for v in c.values()) if n else 0
    out["... same grandparent expected by chance"] = round(exp * len(gp))
    try:
        sub = M.subgraph([x for x in M if lab[x] in GP])
        out["assortativity by grandparent"] = round(nx.attribute_assortativity_coefficient(sub, "placement"), 2)
    except Exception:
        pass
    return out


def draw(G, path, names=False, strong_only=False):
    import matplotlib.pyplot as plt
    import networkx as nx
    from matplotlib.patches import Patch
    M = G.subgraph([n for n, d in G.nodes(data=True) if d["kind"] == "match" and G.degree(n) > 0])
    keep = [(u, v) for u, v, d in M.edges(data=True) if d.get("kind") == "shared match"
            and (not strong_only or (d["support"] == 1 and d["observable"] >= 2))]
    M = M.edge_subgraph(keep).copy()
    from sg.common import lineage
    colors = {c: lineage.color(c) for c in lineage.GRANDPARENTS + ("F", "M")}
    colors["unplaced"] = "#bbbbbb"
    pos = nx.spring_layout(M, weight="weight", seed=7, k=0.35, iterations=200)
    fig, ax = plt.subplots(figsize=(13, 11))
    w = [0.3 + 2.5 * d["support"] for *_, d in M.edges(data=True)]
    al = [0.15 + 0.6 * d["support"] for *_, d in M.edges(data=True)]
    for (u, v, d), lw, a in zip(M.edges(data=True), w, al):
        ax.plot(*zip(pos[u], pos[v]), color="#666", lw=lw, alpha=a, zorder=1)
    nodes = list(M)
    ax.scatter([pos[n][0] for n in nodes], [pos[n][1] for n in nodes],
               s=[15 + 1.2 * min(M.nodes[n]["max_cM"], 400) for n in nodes],
               c=[colors.get(M.nodes[n]["placement"], "#bbb") for n in nodes],
               edgecolors=["k" if M.nodes[n]["donors"] >= 3 else "none" for n in nodes],
               linewidths=0.6, zorder=2)
    if names:
        for n in nodes:
            d = M.nodes[n]
            if d["max_cM"] >= 90 or d["deep"]:
                ax.annotate(d["label"] + (f" [{d['deep']}]" if d["deep"] else ""), pos[n], fontsize=6,
                            xytext=(3, 3), textcoords="offset points")
    ax.legend(handles=[Patch(color=c, label=l) for l, c in colors.items()], loc="lower left",
              fontsize=8, frameon=False, title="placement (pooled over siblings)")
    ax.set_title("MyHeritage shared-match graph, all donors' AutoCluster runs merged"
                 + (" (only edges seen in every run, 2+, that could see them)" if strong_only else "")
                 + "\nedge width = support (runs reporting / runs that could see the pair); "
                 "node size = largest cM; black ring = shared by three or more of the family", fontsize=9)
    ax.axis("off")
    fig.tight_layout()
    fig.savefig(path, dpi=140)
    plt.close(fig)


def main():
    import networkx as nx
    from sg.common import config
    cfg = config.load()
    D = cfg["data_dir"]
    G, run_info, _, _ = build(cfg)
    for r in run_info:
        print(f"run {r[0]:10s} {r[2]:4d} matches in window {r[4][0]:g}-{r[4][1]:g} cM, {r[3]:4d} pairs  ({r[1]})")
    for k, v in summary(G).items():
        print(f"{k}: {v}")
    nx.write_gexf(G, D / "match_graph.gexf")
    draw(G, D / "match_graph.png", names=True)
    draw(G, D / "match_graph_strong.png", names=True, strong_only=True)
    M = G.subgraph([n for n, d in G.nodes(data=True) if d["kind"] == "match"])
    lab = nx.get_node_attributes(M, "placement")
    rows = [dict(a=M.nodes[u]["label"], a_place=lab[u], b=M.nodes[v]["label"], b_place=lab[v],
                 support=d["support"], reported=d["reported"], observable=d["observable"])
            for u, v, d in M.edges(data=True) if lab[u] in GP and lab[v] in GP and lab[u][0] != lab[v][0]]
    cols = ["a", "a_place", "b", "b_place", "support", "reported", "observable"]   # none placed: an empty table
    outputs.write(D, "match_graph_cross_side.csv",
                  pd.DataFrame(rows, columns=cols).sort_values("support", ascending=False))
    print(f"-> match_graph.gexf (Gephi), match_graph.png, match_graph_strong.png, match_graph_cross_side.csv ({len(rows)} cross-side edges)")


if __name__ == "__main__":
    main()
