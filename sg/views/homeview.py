"""
The home page (index.html): the way into the views. A search over the
tree's people and the cited parishes opens each in the views that can show
it (Family, Geography, Archives, Genome for a direct ancestor, Work list),
through links.js's linkTo, the one place a view's address is built; below,
the views with a line on each, and the files. serve.py lists every output
in outputs.html and writes index.html itself only where no home page is.
Private (holds names).

    sg home            # -> data/output/index.html (a pipeline step)
"""
from __future__ import annotations

import csv
import sys
from collections import Counter
from pathlib import Path
from typing import Any

from sg.common import config
from sg.report import ADDRESS
from sg.views import viewkit

# What each view is for, one line, in the nav's order (viewkit.VIEWS).
ABOUT = {"family.html": "one person: pedigree, close family, lifelines, what is kept beside the tree",
         "geography.html": "where the family lived: events and records on a map, filterable, with old maps",
         "archives.html": "the record volumes the tree cites, parish by parish, page by page",
         "genome.html": "a donor's matches and their segments on the copies they come through",
         "worklist.html": "what to do next: errata, gaps, loose ends and the research log, as tasks"}


def people(db, root: str | None) -> list[list[Any]]:
    """[store id, name, birth year, death year, first lineage code] for
    every person in the store, the call name's star dropped: the proband
    first, then the direct line by generation, then everyone else."""
    from sg.store import tree_store
    from sg.common.intervals import years
    from sg.views.familyview import lineage_codes
    out: dict[str, list[Any]] = {}
    for pid, g, s in db.execute("select id, given, surname from person"):
        g, s = tree_store.name_parts(g, s)
        out[pid] = [pid, f"{g} {s}".strip().replace("*", ""), None, None, ""]
    for pid, tag, date in db.execute("select owner, tag, date from event where tag in ('BIRT','DEAT')"):
        if pid in out and date:
            out[pid][2 if tag == "BIRT" else 3] = years(date)[0]
    fams = {fid: (h, w) for fid, h, w in db.execute("select id, husb, wife from family")}
    parents: dict[str, tuple[str, str]] = {}
    for fid, child in db.execute("select family, child from child order by rowid"):
        if fid in fams:
            parents.setdefault(child, fams[fid])
    if root:
        for pid, codes in lineage_codes(parents, root).items():
            if pid in out and codes:
                out[pid][4] = codes[0]
    return sorted(out.values(), key=lambda r: (r[0] != root, r[4] == "", len(r[4]), r[1]))


def parishes(refs: Path) -> list[list[Any]]:
    """[parish, citations] from volume_refs.csv, most cited first."""
    if not refs.exists():
        return []
    with open(refs, encoding="utf-8") as f:
        n = Counter(r["parish"] for r in csv.DictReader(f) if r.get("parish") and r.get("tier") != "tree")
    return [[p, c] for p, c in n.most_common()]


def collect(cfg, out: Path) -> dict[str, Any]:
    """The page's data; out: the folder the views are in (which exist)."""
    from sg.store import tree_store
    from sg.readers import gedcom_io
    store = tree_store.Store(cfg["data_dir"] / "tree.sqlite")
    try:
        root = gedcom_io.proband_id(cfg)
    except (KeyError, FileNotFoundError):   # no tree configured: search without lineage codes
        root = None
    views = [[f, t, ABOUT.get(f, ""), (out / f).exists()] for f, t in viewkit.VIEWS]
    return dict(people=people(store.db, root), parishes=parishes(config.path(cfg, "volume_refs.csv")),
                root=root, views=views)


def page(data: dict[str, Any]) -> str:
    return viewkit.embed(HTML.replace("__NAV__", viewkit.nav("index.html")).replace("__ADDRESS__", ADDRESS)
                         .replace("__FOLDJS__", viewkit.FOLD_JS), data)


def build(cfg, path: Path) -> dict[str, Any]:
    data = collect(cfg, path.parent)
    path.write_text(page(data), encoding="utf-8")
    return data


HTML = viewkit.template("home")


def _main(argv: list[str]) -> None:
    cfg = config.load()
    path = config.path(cfg, "index.html")
    data = build(cfg, path)
    print(f"home: {len(data['people'])} people, {len(data['parishes'])} parishes -> {path}")


if __name__ == "__main__":
    _main(sys.argv[1:])
