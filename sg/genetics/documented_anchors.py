"""Turn documented relatives of a parent into strong lineage assertions for the children.

A relative with a documented tree path on one side of the mother (e.g. her
paternal first cousin -> MF) shares segments with her on one copy; each such
segment, read against each child's match list, names the child's grandparent
copy there. Codes are at full depth (the `via` node of the tree path), for
phasing_labels to weigh above cluster paintings.

Relatives come from [[anchors]] in data/notes/assertions.toml. With
`mother_kit` they are judged against the mother's segments; without it, among
the siblings.

How it works: docs/genetics.md, "Phasing".
"""
import pandas as pd

from sg.common import config
from sg.common import identity
from sg.common import kits
from sg.common import lineage as lin
from sg.genetics import relationship_check
from sg.vphase import anchors

WEIGHT = 10           # vote weight of a hand-documented anchor (per SNP)
TREE_WEIGHT = 3       # a confirmed [[identity]] link in the tree
NAME_WEIGHT = 1       # a match joined to a unique tree person by a patronymic name only
# A join on a distinctive (non-patronymic) surname counts as TREE_WEIGHT: the
# tree's placement of the person is trusted, and the name join is the only doubt.
TREE_MIN_CM = 20      # name joins below this total are too often wrong




def _claims(children, ref, key, lineage, by_mother):
    """Children's segments with `key` -> lineage claims (sg.vphase.anchors.claims);
    `ref` is the mother's segments (by_mother) or the union of the siblings' own."""
    return anchors.claims({c["subject"]: c["segs"][c["segs"].match_key == key] for c in children},
                          ref, lineage, by_parent=by_mother)


def build(cfg):
    """[[anchors]] with `mother_kit`: judged against the mother's segments
    (FTDNA). Without it (e.g. a paternal-side relative, no father kit):
    judged among the siblings of `group`, using only exports that list the
    match at all, e.g. one-to-many selections that include it."""
    groups = kits.load(cfg)
    rows = []
    for a in cfg.get("anchors", []):
        key, lineage = a["match_key"], a["lineage"]
        g = groups.get(a.get("group", "FTDNA"), {"children": [], "mother": None})
        if "mother_kit" in a:
            mum = g["mother"]
            if mum is None or mum.get("kit") != a["mother_kit"]:
                raise SystemExit(f"anchor {key}: no export for mother kit {a['mother_kit']}")
            ref = mum["segs"][mum["segs"].match_key == key]
            new = _claims(g["children"], ref, key, lineage, by_mother=True)
            src = f"{a['mother_kit']} + children's segments ({a.get('group', 'FTDNA')})"
        else:
            kids = [c for c in g["children"] if key in c["keys"]]
            ref = pd.concat([c["segs"][c["segs"].match_key == key] for c in kids])
            # merge overlapping sibling segments into one reference stretch
            ref = ref.sort_values(["chrom", "start"])
            new = _claims(kids, ref, key, lineage, by_mother=False)
            src = f"siblings' segments ({a.get('group')}): " + ", ".join(c["subject"] for c in kids)
        for r in new:
            r.update(match=key, kind="lineage", weight=a.get("weight", WEIGHT),
                     evidence=a.get("evidence", ""), asserted_by="documented_anchors.py",
                     source=src)
        rows += new
    df = pd.DataFrame(rows).drop_duplicates(["subject", "chrom", "start", "end", "lineage", "match"])
    if len(df):
        df["assertion_id"] = [f"anchor:{r.match}:{r.subject}:{r.chrom}:{r.start}:{r.lineage}"
                              for r in df.itertuples()]
    return df


def _contradicts(dist, tree, proband, h, name, cm, confirmed, dropped, endogamous=""):
    """Whether the cM contradicts the path the tree gives this match, which
    is reason to drop the join (decisions.md). A name join is a guess, so
    it is weighed; a confirmed `[[identity]]` is the researcher's assertion,
    so it is reported in `dropped` and kept, as is a join through a branch
    declared endogamous. Appends to `dropped` whenever the band is missed,
    with `kept_because` saying why one was spared."""
    if dist is None:
        return False
    from sg.readers import gedcom_io
    steps = relationship_check.path_steps(tree, proband, h.pid.iloc[0])
    odd, band = relationship_check.contradicted(dist, steps, cm)
    if not odd:
        return False
    # Read the band again without its ceiling: what the floor alone still
    # calls odd is a match sharing too LITTLE, which unknown extra paths
    # cannot explain and a declared branch therefore does not excuse.
    over = not relationship_check.contradicted(dist, steps, cm, ceiling=False)[0]
    why = ("confirmed identity" if confirmed else
           f"endogamy suspected at {endogamous}" if endogamous and over else "")
    dropped.append(dict(match=name, person=h.person.iloc[0], cM=round(cm), band=band,
                        relationship=gedcom_io.relationship_name(*steps),
                        kept=bool(why), kept_because=why))
    return not why


def _weigh(dist, tree, proband, h, name, cm, confirmed, flag):
    """(vote weight, how it was judged) for one tree join.

    Endogamy undermines the CODE, not the person: we may be sure who a
    match is and still not know which of several paths their DNA came
    through. So a declared branch discounts a confirmed identity as well,
    and the discount is measured rather than chosen -- the share of the
    observed total the named path can account for (`share_through`)."""
    how = ("confirmed identity" if confirmed else
           "name join" if identity.common_surname(name) else "distinctive name")
    w = NAME_WEIGHT if how == "name join" else TREE_WEIGHT
    if not flag:
        return w, how
    steps = relationship_check.path_steps(tree, proband, h.pid.iloc[0])
    share = relationship_check.share_through(dist or {}, steps, cm)
    return w * share, f"{how}, endogamy at {flag} ({share:.2f})"


def tree_claims(cfg, groups=None):
    """Lineage claims from the tree: each match that the tree joins to one
    person whose shared DNA must come through one grandparent (the `via`
    code has length >= 2) votes like an anchor, weighted by how the join
    was made. Judged against the mother's segments where her export lists
    the match, else among the siblings that list it."""
    from sg.readers import gedcom_io
    try:
        tree, proband = gedcom_io.load(cfg)
    except (KeyError, FileNotFoundError) as e:
        print("tree anchors skipped:", e)
        return pd.DataFrame()
    groups = groups or kits.load(cfg)
    identities = gedcom_io.load_identities(cfg)
    hand = {a["match_key"] for a in cfg.get("anchors", [])}
    rows, dropped, sides = [], [], {}
    try:
        dist = relationship_check.distributions(cfg)
    except Exception as e:                       # simulator unavailable: no opinion
        print("name joins not weighed against the cM:", e)
        dist = None
    for gname, g in groups.items():
        kids, mum = g["children"], g["mother"]
        segs = pd.concat([k["segs"] for k in kids + ([mum] if mum else [])])
        tot = segs[segs.chrom != "X"].groupby("match_key").agg(match=("match", "first"),
                                                              cM=("cM", "sum"))
        tot = tot[~tot.index.isin(hand)]
        # The sum over a family's donors is what decides whether a match is
        # worth looking at; it is not a relationship. A path predicts what
        # ONE person shares, so the band below is asked about the donor who
        # shares most -- two sisters would otherwise double every total and
        # put a true half-sibling far above her own band.
        peak = (segs[segs.chrom != "X"].groupby(["match_key", "subject"]).cM.sum()
                .groupby("match_key").max())
        years = [int(str(k.get("date"))[:4]) for k in kids + ([mum] if mum else [])
                 if str(k.get("date") or "")[:4].isdigit()]
        hits = gedcom_io.matches_in_tree(tree, proband, tot.reset_index(), identities,
                                         until=max(years) if years else None)
        if not len(hits):
            continue
        for name, h in hits.groupby("match"):
            if h.person.nunique() != 1:                  # ambiguous name
                continue
            codes = [c for c in str(h.mrca_code.iloc[0]).split() if c]
            if not codes:
                continue
            pre = lin.common_prefix(codes)
            lineage = pre                                # full depth: the `via` node
            confirmed = gedcom_io._norm(name) in identities
            key = tot.index[tot.match == name][0]
            if not confirmed and tot.loc[key, "cM"] < TREE_MIN_CM:
                continue
            one = float(peak.get(key, tot.loc[key, "cM"]))
            flag = relationship_check.suspect_endogamy(cfg, lineage)
            if _contradicts(dist, tree, proband, h, name, one, confirmed, dropped, flag):
                continue
            # The side is worth keeping even where the code is too shallow to
            # name a grandparent: a half-sibling's "F" says nothing the copy
            # model can use and everything placement needs (sides_from_tree).
            sides[key] = lineage
            if len(pre) < 2:                             # couple at grandparent level
                continue
            if mum is not None and lineage[0] == "M" and key in mum["keys"]:
                ref = mum["segs"][mum["segs"].match_key == key]
                new = _claims(kids, ref, key, lineage, by_mother=True)
                src = f"mother's and children's segments ({gname})"
            else:
                have = [c for c in kids if key in c["keys"]]
                if not have:
                    continue
                ref = pd.concat([c["segs"][c["segs"].match_key == key] for c in have])
                new = _claims(have, ref.sort_values(["chrom", "start"]), key, lineage,
                              by_mother=False)
                src = f"siblings' segments ({gname}): " + ", ".join(c["subject"] for c in have)
            w, how = _weigh(dist, tree, proband, h, name, one, confirmed, flag)
            for r in new:
                r.update(match=name, match_key=key, kind="lineage",
                         weight=w,
                         evidence=f"tree ({how}): {h.person.iloc[0]}, MRCA {h.mrca.iloc[0]} "
                                  f"[{h.mrca_code.iloc[0]}]",
                         asserted_by="documented_anchors.tree_claims", source=src)
            rows += new
    df = pd.DataFrame(rows)
    if len(df):
        df = df.drop_duplicates(["subject", "chrom", "start", "end", "lineage", "match"])
        df["assertion_id"] = [f"tree:{r.match_key}:{r.subject}:{r.chrom}:{r.start}:{r.lineage}"
                              for r in df.itertuples()]
    df.attrs["rejected"] = pd.DataFrame(dropped)
    df.attrs["sides"] = sides
    return df


def tree_sides(cfg, groups=None):
    """{match_key: lineage code} for the matches the tree places, weighed
    against the cM as `tree_claims` weighs them. Shallow codes are in,
    since a side is all placement asks for (match_placement.sides_from_tree)."""
    return tree_claims(cfg, groups).attrs.get("sides", {})


if __name__ == "__main__":
    cfg = config.load()
    sources = config.anchor_sources(cfg)
    df = build(cfg)
    from sg.common import outputs
    out = outputs.write(cfg["data_dir"], "assertions_documented.csv", df)
    print(df.groupby(["subject", "lineage", "rule"]).size() if len(df) else "no anchors", "->", out)
    if "tree" in sources:
        t = tree_claims(cfg)
        out = outputs.write(cfg["data_dir"], "assertions_tree.csv", t)
        bad = t.attrs.get("rejected")
        if bad is not None and len(bad):
            where = outputs.write(cfg["data_dir"], "assertions_rejected.csv", bad)
            print(f"{len(bad)} joins the cM contradicts ->", where)
            print(bad.to_string(index=False))
        if len(t):
            t["how"] = t.evidence.str.extract(r"tree \(([^)]+)\)")[0]
            print(f"tree anchors: {t.match.nunique()} matches, {len(t)} claims ->", out)
            print(t.groupby(["how", "lineage"]).match.nunique().unstack(fill_value=0).to_string())
