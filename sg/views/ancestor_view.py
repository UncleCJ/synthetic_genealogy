"""One ancestor's page: who shares their genome, and where (ancestor_view(1)).

The match report asks where we share with one person. This asks the other
way round, of one ancestor named by a lineage code: how much of them each
donor carries, which matches are placed under the code, and where those
matches sit on the ancestor's genome -- the stretches, each with how many
matches are on it ([design/cluster-footprint.md](../../docs/design/cluster-footprint.md)).

A test of whether an ancestor is a better unit than a donor or a match
([design/people.md](../../docs/design/people.md)), built over today's data:
no store change, nothing written back.

The grouping is read as inference reads it: a spot needs ends of two
different matches, and a segment running past vetoes it. The match report
makes the other choice, where every end bounds a stretch, because there a
lone donor's part of a stretch is the sentence the page wants. Here the
depth of a stretch is the point, so a boundary only one match sees is noise.

Codes are grandparent-level (FF, FM, MF, MM) while placement is: deeper
codes wait on deep labels, as the copy model's blocks do.
"""
from __future__ import annotations

import sys

import pandas as pd

from sg.common import intervals as iv
from sg.genetics import stretch_groups as st
from sg.views.match_view import GRCH37, md_to_html

MIN_STRETCH_CM = 1.0    # shorter than this is vendor end noise, not a stretch worth a row
MIN_SEG_CM = 7.0        # the floor placement itself uses
MAX_MEMBERS = 6         # members named on a stretch, counted above it
MAX_ROWS = 12           # stretches listed per donor, the longest first
MAX_SET = 30            # matches the footprint is grouped over, the largest by cM under the code
CODES = ("FF", "FM", "MF", "MM")
AUTOSOMES = tuple(str(c) for c in range(1, 23))


def genome_cm(gm) -> float:
    """The autosomal genome by this map, one copy's worth of positions."""
    return sum(float(gm.length(c, 0, GRCH37[int(c) - 1])) for c in AUTOSOMES)


def here(segs: pd.DataFrame, code: str) -> pd.DataFrame:
    """The placed segments under one lineage code, on the autosomes."""
    s = segs[segs.chrom.astype(str).isin(AUTOSOMES) & (segs.cM >= MIN_SEG_CM)
             & (segs.grandparent.astype(str) == code)]
    return s.assign(chrom=s.chrom.astype(str))


def _merged_cm(b: pd.DataFrame) -> float:
    """The cM these blocks cover, a position counted once however many rows
    hold it (the models overlap, and so do the donors)."""
    total = 0.0
    for _, g in b.groupby(b.chrom.astype(str)):
        hi = -1.0
        for lo, up in sorted(zip(g.start_cm.astype(float), g.end_cm.astype(float))):
            lo, up = max(lo, hi), max(up, hi)
            total += max(up - lo, 0.0)
            hi = max(hi, up)
    return total


def _read_blocks(blocks: pd.DataFrame, code: str, sure: float) -> pd.DataFrame:
    """This ancestor's blocks, one model per donor: the sibling model where a
    donor has it, since it uses more evidence, else the single-donor one."""
    if blocks is None or not len(blocks):
        return pd.DataFrame(columns=["subject", "chrom", "start_cm", "end_cm"])
    b = blocks[(blocks.lineage.astype(str) == code) & (blocks.posterior.astype(float) >= sure)]
    if not len(b) or "model" not in b:
        return b
    keep = [g[g.model == ("siblings" if (g.model == "siblings").any() else "single")]
            for _, g in b.groupby("subject")]
    return pd.concat(keep) if keep else b


def carried(blocks: pd.DataFrame, code: str, sure: float = 0.9) -> pd.DataFrame:
    """donor -> cM the copy model paints as this ancestor's."""
    b = _read_blocks(blocks, code, sure)
    if not len(b):
        return pd.DataFrame(columns=["subject", "cM"])
    rows = [dict(subject=d, cM=_merged_cm(g)) for d, g in b.groupby("subject")]
    return pd.DataFrame(rows).sort_values("cM", ascending=False)


def carried_union(blocks: pd.DataFrame, code: str, sure: float = 0.9) -> float:
    """The cM painted as this ancestor's across the donors, each position once."""
    b = _read_blocks(blocks, code, sure)
    return _merged_cm(b) if len(b) else 0.0


def matches_here(s: pd.DataFrame) -> pd.DataFrame:
    """One row per match: the donors it is placed against and its cM."""
    if not len(s):
        return pd.DataFrame(columns=["match", "donors", "cM", "longest", "chroms"])
    g = s.groupby("match")
    out = pd.DataFrame(dict(donors=g.subject.nunique(), cM=g.cM.sum().round(1),
                            longest=g.cM.max().round(1), chroms=g.chrom.nunique()))
    return out.reset_index().sort_values("cM", ascending=False)


def top_matches(s: pd.DataFrame, n: int = MAX_SET) -> pd.DataFrame:
    """The n matches with most cM under this code, with their segments.

    Every match placed under a grandparent is thousands of people and a
    stretch carrying hundreds of them, which says where the donors have
    coverage, not who shares this ancestor. The footprint is grouped over
    the largest, which is the set a genealogist works with.
    """
    if not len(s):
        return s
    keep = s.groupby("match").cM.sum().nlargest(n).index
    return s[s.match.isin(keep)]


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
    for (donor, chrom), g in s.groupby(["subject", "chrom"]):
        if g.match.nunique() < 2:
            continue
        f = pd.DataFrame(dict(chrom=str(chrom), line=g.match.to_numpy(),
                              start_cm=gm.cm(str(chrom), g.start.to_numpy(float)),
                              end_cm=gm.cm(str(chrom), g.end.to_numpy(float))))
        grp = st.build(f, keep_one_way=keep_one_way)
        for t in grp.stretches.itertuples():
            on = sorted(set(grp.membership[grp.membership.stretch == t.stretch].line))
            if len(on) < 2 or t.cm < MIN_STRETCH_CM:
                continue
            rows.append(dict(subject=donor, chrom=str(chrom), start_cm=round(t.start_cm, 1),
                             end_cm=round(t.end_cm, 1), cM=round(t.cm, 1), depth=len(on),
                             members=on))
    out = pd.DataFrame(rows, columns=["subject", "chrom", "start_cm", "end_cm", "cM", "depth", "members"])
    return out.sort_values(["subject", "cM"], ascending=[True, False])


def shares(codes: dict, code: str) -> dict:
    """donor -> the share of this ancestor's positions they can carry.

    A parent's whole copy comes from one of their parents, so a child of the
    ancestor covers all of their positions; a grandchild about half, a
    great-grandchild a quarter. codes: donor -> their own lineage code read
    from the proband, so a donor whose code is "M" stands one step nearer the
    proband's MF and MM than their siblings do. A donor the tree says nothing
    about is taken for a grandchild, which is what the codes are built for.
    """
    out = {}
    for donor, c in codes.items():
        c = "" if c is None else str(c)
        if not code.startswith(c):          # this ancestor is not theirs
            continue
        out[donor] = 0.5 ** max(len(code) - len(c) - 1, 0)
    return out


def ceiling_of(donors, share: dict) -> float:
    """What these donors could show of the ancestor between them."""
    out = 1.0
    for d in donors:
        out *= 1 - share.get(d, 0.5)
    return 1 - out


def reach(s: pd.DataFrame, gm, genome: float, carried_cm: float = 0.0, share=None) -> dict:
    """How much of the ancestor the donors jointly show, against what they could.

    Counted by position, not by share of DNA. A grandparent gives a donor
    about a quarter of their DNA but covers about half their positions,
    since at each place of the parent's copy the donor carries that
    grandparent or the other one -- which the blocks bear out, the four
    codes summing to about two genomes per donor. So k donors can show at
    most 1 - 0.5^k of one grandparent, and `carried` (what the copy model
    paints for them) is the honest denominator where it exists.
    """
    if not len(s):
        return dict(union=0.0, share=0.0, donors=0, ceiling=0.0, of_ceiling=0.0, best=0.0,
                    carried=carried_cm, covered=0.0)
    union = sum(iv.IntervalSet.of(c, list(zip(g.start, g.end))).cm(gm)
                for c, g in s.groupby("chrom"))
    best = max(sum(iv.IntervalSet.of(c, list(zip(d.start, d.end))).cm(gm)
                   for c, d in g.groupby("chrom")) for _, g in s.groupby("subject"))
    k = s.subject.nunique()
    ceiling = ceiling_of(sorted(s.subject.unique()), share or {})
    share = union / genome if genome else 0.0
    return dict(union=union, share=share, donors=k, ceiling=ceiling,
                of_ceiling=share / ceiling if ceiling else 0.0, best=best,
                carried=carried_cm, covered=union / carried_cm if carried_cm else 0.0)


def _members(on: list, short) -> str:
    named = [short(m) for m in on]
    return ", ".join(named) if len(named) <= MAX_MEMBERS else f"{len(named)} matches"


def _table(head: list, rows: list) -> str:
    if not rows:
        return "_nothing here._\n"
    out = ["| " + " | ".join(head) + " |", "|" + "|".join(["---"] * len(head)) + "|"]
    out += ["| " + " | ".join(str(c) for c in r) + " |" for r in rows]
    return "\n".join(out) + "\n"


def render_md(code: str, who, carry: pd.DataFrame, mats: pd.DataFrame,
              fp: pd.DataFrame, r: dict, name=str, short=str, top: int = 0) -> str:
    """The report, as Markdown."""
    title = f"{who.name} ({code})" if who is not None and getattr(who, "name", "") else code
    years = ""
    if who is not None and (getattr(who, "birth", None) or getattr(who, "death", None)):
        years = f" {who.birth or ''}–{who.death or ''}".rstrip("–")
    out = [f"# {title}{years}\n",
           "One ancestor, read from the DNA: what the donors carry of them, who is "
           "placed under the code, and where those matches sit.\n"]

    out.append("\n## What the donors carry\n")
    out.append(_table(["donor", "cM painted"],
                      [[name(x.subject), f"{x.cM:.0f}"] for x in carry.itertuples()]))

    out.append("\n## The matches placed here\n")
    out.append(_table(["match", "donors", "cM", "longest", "chromosomes"],
                      [[short(x.match), x.donors, x.cM, x.longest, x.chroms]
                       for x in mats.head(40).itertuples()]))
    if len(mats) > 40:
        out.append(f"\n_{len(mats) - 40} further matches, smaller._\n")

    out.append("\n## Where they sit\n")
    if top:
        out.append(f"\nThe stretches the largest {top} of these matches share, two or more to a "
                   f"stretch. A wider cut covers more of the ancestor; a narrower one keeps the "
                   f"closest kin, whose stretches are longer and fewer.\n")
    if not len(fp):
        out.append("_no stretch carries two matches: nothing to group yet._\n")
    for donor, g in fp.groupby("subject"):
        out.append(f"\n**{name(donor)}**\n")
        out.append(_table(["chromosome", "from", "to", "cM", "matches", "who"],
                          [[x.chrom, x.start_cm, x.end_cm, x.cM, x.depth, _members(x.members, short)]
                           for x in g.head(MAX_ROWS).itertuples()]))
        if len(g) > MAX_ROWS:
            out.append(f"\n_{len(g) - MAX_ROWS} shorter stretches not listed._\n")

    out.append("\n## How much of them we see\n")
    if r["donors"]:
        out.append(
            f"The matches placed here cover {r['union']:.0f} cM of this ancestor's genome by "
            f"position, {r['share']:.1%} of it, against {r['best']:.0f} cM for the single donor "
            f"who shows the most.")
        if r["carried"]:
            out.append(f" The copy model paints {r['carried']:.0f} cM as this ancestor's across "
                       f"the donors, so the matches reach {r['covered']:.0%} of what the donors "
                       f"are known to carry of them.")
        out.append(f" Between them the {r['donors']} donors could show at most "
                   f"{r['ceiling']:.0%} of this ancestor -- a grandchild carries about half "
                   f"their positions, a child all of them -- so this is {r['of_ceiling']:.0%} "
                   f"of what is there to see.\n")
    out.append("\nPositions only: which of this ancestor's two copies a match sits on is the "
               "copy model's question, not this page's.\n")
    return "".join(out)


def build(cfg, code: str, top: int = MAX_SET):
    """Read what the page needs and render it. Returns (markdown, counts)."""
    from sg.common import config, outputs
    from sg.readers import gedcom_io
    from sg.store import tree_store
    from sg.views import genomeview
    D = cfg["data_dir"]
    gm = iv.GeneticMap.load(cfg, quiet=True)
    segs = outputs.read(D, "placed_segments.csv", dtype={"chrom": str})
    blocks = (outputs.read(D, "copy_model_blocks.csv", dtype={"chrom": str})
              if outputs.has(D, "copy_model_blocks.csv") else None)
    who, share = None, {}
    try:
        from sg.views import familyview
        db = tree_store.default_store().db
        root = gedcom_io.proband_id(cfg)
        who = genomeview.ancestors(db, root).get(code)
        own = familyview.lineage_codes(genomeview.parents(db), root, 12)
        mh = {d: (cfg.get("people", {}).get(d) or {}).get("mh") for d in segs.subject.dropna().unique()}
        share = shares({d: (own.get(i) or [""])[0] for d, i in mh.items() if i}, code)
    except (FileNotFoundError, KeyError, ValueError) as e:      # a tree is not required
        print("no tree:", e)
    s = here(segs, code)
    fp = footprint(top_matches(s, top), gm)
    md = render_md(code, who, carried(blocks, code), matches_here(s), fp,
                   reach(s, gm, genome_cm(gm), carried_union(blocks, code), share),
                   name=lambda d: config.display_name(cfg, d), short=lambda m: str(m).split()[0],
                   top=min(top, s.match.nunique()))
    return md, dict(matches=s.match.nunique(), segments=len(s), stretches=len(fp),
                    donors=s.subject.nunique(), top=min(top, s.match.nunique()))


PAGE = """<!doctype html><html lang="en"><head><meta charset="utf-8">
<title>__TITLE__</title><style>
body{font:15px/1.5 system-ui,sans-serif;max-width:60rem;margin:2rem auto;padding:0 1rem;color:#222}
table{border-collapse:collapse;margin:.5rem 0 1rem;font-size:14px}
th,td{border:1px solid #ddd;padding:3px 8px;text-align:left}
th{background:#f5f5f5}h3{margin-top:1.6rem}code{background:#f5f5f5;padding:0 3px}
</style></head><body>
__BODY__
</body></html>
"""


def page_html(md: str, title: str) -> str:
    return PAGE.replace("__TITLE__", title).replace("__BODY__", md_to_html(md))


def run(cfg, a):
    from pathlib import Path

    from sg.common import config
    code = a.code.upper()
    md, n = build(cfg, code, a.top)
    out = Path(a.out) if a.out else config.path(cfg, f"ancestor_{code}.md")
    out.write_text(md, encoding="utf-8")
    page = out.with_suffix(".html")
    page.write_text(page_html(md, md.splitlines()[0].lstrip("# ")), encoding="utf-8")
    print(f"{code}: {n['matches']} matches, {n['segments']} segments on {n['donors']} donors, "
          f"{n['stretches']} shared stretches over the largest {n['top']} -> {page}")
    return 0


def main():
    import argparse

    from sg.common import config
    p = argparse.ArgumentParser(description="One ancestor's page: who shares their genome, and where.")
    p.add_argument("code", choices=[c.lower() for c in CODES] + list(CODES),
                   help="the ancestor's lineage code, read from the proband")
    p.add_argument("--out", help="where to write the report (default: the data folder)")
    p.add_argument("--top", type=int, default=MAX_SET, metavar="N",
                   help=f"group the stretches over the largest N matches (default {MAX_SET}): "
                        "fewer gives coarser stretches of the closest kin, more gives coverage")
    return run(config.load(), p.parse_args())


if __name__ == "__main__":
    sys.exit(main())
