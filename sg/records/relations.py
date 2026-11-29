"""
How well each parent link in the tree is backed by records: the evidence
ladder for the relation itself, not the person (docs/concepts.md,
"Relation evidence"). A child's link to each parent gets one level:

  seen      someone read a record that states the relation
            ([[relation]] in data/notes/assertions.toml, by hand)
  conflict  a record read by hand says something else ([[relation]])
  machine   the citation check (rows.py, citations_read.tsv) read the
            child's row and the parent's on the same image: one household
            page, or a baptism entry naming both
  cited     a record is cited for the child's birth or baptism, or the
            child and the parent cite the same page, but neither is read
  tree      the tree alone

Only "seen" and "conflict" are kept; the rest is computed each run, so it
rises as the shelf and the check grow. Unvalidated: "machine" says the OCR
found both names on one image, not that the page calls one the other's
child (a lodger or a namesake reads the same). Marriages are not tracked
yet.

    python3 -m sg.records.relations [--gen N] [ID ...]

prints the levels per generation above the proband, then each link of the
lineage codes or people named.
"""
import csv
import sys
from collections import Counter, defaultdict
from pathlib import Path

from sg.common import identity

LEVELS = ("conflict", "seen", "machine", "cited", "tree")


def hand_kept(cfg):
    """[[relation]] entries, their ids following re-entered people
    (successors.tsv): [{child, parents: [...], status, source, image, by,
    date, note}]."""
    smap = identity.successors_for(cfg["data_dir"].layer("notes")) if "data_dir" in cfg else {}
    out = []
    for e in cfg.get("relation", []):
        ps = e.get("parents") or [e["parent"]]
        status = e.get("status", "seen")
        if status not in ("seen", "conflict"):
            raise SystemExit(f"[[relation]] {e.get('child')}: status {status!r}; known: seen, conflict")
        out.append({**e, "child": identity.repoint(e["child"], smap),
                    "parents": [identity.repoint(p, smap) for p in ps], "status": status})
    return out


def read_checks(path):
    """{(person, volume, page): (vid, image, verdict)} from citations_read.tsv."""
    p = Path(path)
    if not p.exists():
        return {}
    with open(p, encoding="utf-8") as f:
        return {(r["mh_id"], r["volume"], r["page"]): (r["vid"], r["image"], r["verdict"])
                for r in csv.DictReader(f, delimiter="\t", quoting=csv.QUOTE_NONE)}


def levels(parents, checks, hand=(), birth_cited=()):
    """{(child, parent): (level, evidence text)} for every parent link.
    parents: {child: (father, mother)}; checks: read_checks(); hand:
    hand_kept(); birth_cited: children whose birth or baptism cites a
    record."""
    found, pages = defaultdict(set), defaultdict(set)
    for (pid, vol, page), (vid, image, verdict) in checks.items():
        pages[pid].add((vol, page))
        if verdict.endswith("row found") and image:
            found[(vid, image)].add(pid)
    together = defaultdict(dict)        # person -> {other: "volume p. page"}
    by_image = {(vid, image): (vol, page) for (_, vol, page), (vid, image, _) in checks.items()}
    for key, ps in found.items():
        vol, page = by_image[key]
        for a in ps:
            for b in ps - {a}:
                together[a].setdefault(b, f"{vol} p. {page}")
    seen = {}
    for e in hand:
        for p in e["parents"]:
            what = "; ".join(x for x in (e.get("source", ""), e.get("image", ""), e.get("note", "")) if x)
            seen[(e["child"], p)] = (e["status"], f"{what} ({e.get('by', '?')}, {e.get('date', '')})")
    out = {}
    for c, pair in parents.items():
        for p in pair:
            if not p:
                continue
            if (c, p) in seen:
                out[(c, p)] = seen[(c, p)]
            elif p in together[c]:
                out[(c, p)] = ("machine", f"both rows read on {together[c][p]}")
            elif c in birth_cited:
                out[(c, p)] = ("cited", "the birth or baptism is cited, not read")
            elif pages[c] & pages[p]:
                vol, page = sorted(pages[c] & pages[p])[0]
                out[(c, p)] = ("cited", f"both cite {vol} p. {page}, not both read")
            else:
                out[(c, p)] = ("tree", "")
    return out


def from_store(db, cfg, out_dir):
    """(parents, levels()) for the store's tree, the check in out_dir and
    the hand-kept entries in cfg."""
    fam = {f: (h, w) for f, h, w in db.execute("select id, husb, wife from family")}
    parents = {}
    for f, c in db.execute("select family, child from child order by rowid"):
        parents.setdefault(c, fam.get(f, (None, None)))
    born = {o for (o,) in db.execute("select e.owner from citation c join event e on e.n = c.event "
                                     "where e.tag in ('BIRT', 'CHR', 'BAPM')")}
    return parents, levels(parents, read_checks(Path(out_dir) / "citations_read.tsv"), hand_kept(cfg), born)


def ancestors(parents, root):
    """[(code, child, parent)] up from root, nearest first (F, M, FF, ...)."""
    out, q = [], [(root, "")]
    while q:
        c, code = q.pop(0)
        for p, s in zip(parents.get(c, (None, None)), "FM"):
            if p:
                out.append((code + s, c, p))
                q.append((p, code + s))
    return out


def above(parents, person):
    """How many ancestors the tree holds above person: what a wrong link
    below them would take down."""
    return len(ancestors(parents, person))


def _main(argv):
    from sg.common import config
    from sg.store import tree_store
    from sg.views import familyview
    gen = int(argv[argv.index("--gen") + 1]) if "--gen" in argv else 6
    want = [a for i, a in enumerate(argv) if not a.startswith("--") and (i == 0 or argv[i - 1] != "--gen")]
    cfg = config.load()
    db = tree_store.default_store().db
    name = {i: f"{g or ''} {s or ''}".strip() for i, g, s in db.execute("select id, given, surname from person")}
    parents, lv = from_store(db, cfg, config.path(cfg, "family.html").parent)
    links = ancestors(parents, familyview.proband_id(cfg))
    count = defaultdict(Counter)
    for code, c, p in links:
        if len(code) <= gen:
            count[len(code)][lv[(c, p)][0]] += 1
    print("gen  " + "  ".join(f"{x:>8}" for x in LEVELS))
    for g in sorted(count):
        print(f"{g:>3}  " + "  ".join(f"{count[g][x]:>8}" for x in LEVELS))
    for code, c, p in links:
        if code in want or c in want or p in want:
            level, why = lv[(c, p)]
            print(f"{code:<8} {name.get(p, p)} ← {name.get(c, c)}: {level}{' · ' + why if why else ''}")


if __name__ == "__main__":
    _main(sys.argv[1:])
