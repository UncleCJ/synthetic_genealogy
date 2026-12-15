"""The public audience's rule over the data the views build (decisions.md,
"The public build's rule"): nothing dated after `last` (the year OPEN_AFTER
years back) is published.

- A person is **open** when born in or before `last`. Undated births get an
  upper bound from what else is known: a death, a marriage (born at least
  15 years before), a child (born at least 15 years before the child's
  upper bound). Still unknown is never open.
- **Placeholders** keep a family's shape without the person: the siblings of
  an open person (every child of the families an open person was born
  into) and the chain from the root (the proband) up to the open
  ancestors. A placeholder has a label for a name ("A sister", "Father"),
  its sex, its lineage code, and a build id (x1, x2, ...) instead of the
  tree's.
- Everyone else is left out. Of an open person's data, every item that
  mentions a year after `last` goes, and so do the DNA counts, other
  people's trees and the tree's edit notes.

`verify` refuses data that still mentions a later year or names a person
born after `last`. Pure functions over the views' data; site.py applies
them.
"""
from __future__ import annotations

import re
from collections.abc import Iterable, Iterator, Mapping
from typing import Any

GAP = 15            # a parent is at least this much older than a child
YEAR = re.compile(r"(?<!\w)(1[0-9]{3}|20[0-9]{2})(?!\w)")

# the family page's person row (familyview.collect)
ID, NAME, SEX, B, D, CODES = range(6)
DNA, LINKED, BR, DR = 8, 9, 10, 11


def years(x: Any) -> Iterator[int]:
    """Every year a value mentions: four-digit numbers in its strings, and
    its integers in 1000-2099, at any depth."""
    if isinstance(x, bool) or x is None:
        return
    if isinstance(x, int):
        if 1000 <= x < 2100:
            yield x
    elif isinstance(x, str):
        yield from (int(y) for y in YEAR.findall(x))
    elif isinstance(x, Mapping):
        for v in x.values():
            yield from years(v)
    elif isinstance(x, Iterable):
        for v in x:
            yield from years(v)


def late(x: Any, last: int) -> bool:
    return any(y > last for y in years(x))


def birth_bounds(people: Iterable[list], fams: Iterable[list]) -> dict[str, int]:
    """{person: latest year the person can have been born}, where known."""
    ub: dict[str, int] = {}
    for r in people:
        for v in (r[B], r[D]):
            if isinstance(v, int):
                ub[r[ID]] = min(ub.get(r[ID], v), v)
    kids: dict[str, list[str]] = {}
    for _fid, h, w, cs, m, _mr, _dv in fams:
        for p in (h, w):
            if p:
                kids.setdefault(p, []).extend(cs)
                if isinstance(m, int):
                    ub[p] = min(ub.get(p, m - GAP), m - GAP)
    changed = True
    while changed:                       # a child's bound bounds the parents, generation by generation
        changed = False
        for p, cs in kids.items():
            known = [ub[c] - GAP for c in cs if c in ub]
            if known and min(known) < ub.get(p, 10**6):
                ub[p] = min(known)
                changed = True
    return ub


def _label(code: str, sex: str) -> str:
    if not code:
        return "Proband"
    n = len(code)
    word = ("father", "mother", "parent") if n == 1 else ("grandfather", "grandmother", "grandparent")
    w = word[0 if sex == "M" else 1 if sex == "F" else 2]
    w = "great-" * max(0, n - 2) + w
    return w[0].upper() + w[1:] + ("" if n == 1 else f" ({code})")


def _sibling_label(sex: str) -> str:
    return {"M": "A brother", "F": "A sister"}.get(sex, "A child")


def plan(data: Mapping[str, Any], last: int) -> tuple[set[str], dict[str, str]]:
    """(open ids, {placeholder's tree id: build id})."""
    people = {r[ID]: r for r in data["people"]}
    ub = birth_bounds(data["people"], data["fams"])
    open_ = {p for p, y in ub.items() if y <= last and p in people}
    parents: dict[str, tuple[str, str]] = {}
    for _fid, h, w, cs, *_ in data["fams"]:
        for c in cs:
            parents.setdefault(c, (h, w))
    keep: list[str] = []
    for _fid, h, w, cs, *_ in data["fams"]:          # siblings of an open person
        if any(c in open_ for c in cs):
            keep += [c for c in cs if c not in open_]
    root = data["root"]
    todo = [root] if root in people else []
    while todo:                                      # the chain up to the open ancestors
        p = todo.pop()
        if p not in open_:
            keep.append(p)
            todo += [q for q in parents.get(p, ()) if q and q in people]
    ids: dict[str, str] = {}
    for p in sorted(set(keep), key=lambda p: (p != root, len(_code(people[p])), p)):
        ids[p] = f"x{len(ids)}"
    return open_, ids


def _code(r: list) -> str:
    return r[CODES][0] if r[CODES] else ""


def family(data: Mapping[str, Any], last: int) -> dict[str, Any]:
    """The family page's data with the public rule applied."""
    open_, ids = plan(data, last)
    kept = open_ | set(ids)
    rid = {p: ids.get(p, p) for p in kept}
    root = data["root"]

    people = []
    for r in data["people"]:
        p = r[ID]
        if p in open_:
            r = list(r)
            r[DNA] = r[LINKED] = 0
            if isinstance(r[D], int) and r[D] > last or late(r[DR], last):
                r[D], r[DR] = None, f"AFT {last}"
            if late(r[BR], last):
                r[BR] = ""
            people.append(r)
        elif p in ids:
            code = _code(r)
            on_chain = p == root or bool(code)
            label = _label(code, r[SEX]) if on_chain else _sibling_label(r[SEX])
            people.append([ids[p], label, r[SEX], None, None, list(r[CODES]), 0, 0, 0, 0,
                           "", "", 0, "", len(label)])

    def per_open(key: str) -> dict[str, Any]:
        return {p: [x for x in v if not late(x, last)]
                for p, v in (data.get(key) or {}).items() if p in open_}

    life = {p: [e for e in v if e[1] and not late(e, last)]       # undated events go too
            for p, v in (data.get("life") or {}).items() if p in open_}
    rel = {p: {q: v for q, v in qs.items() if q in open_ and not late(v, last)}
           for p, qs in (data.get("rel") or {}).items() if p in open_}
    fams = []
    for fid, h, w, cs, m, mr, dv in data["fams"]:
        h2, w2 = (rid.get(h) if h else None), (rid.get(w) if w else None)
        c2 = [rid[c] for c in cs if c in kept]
        if not (h2 or w2) or not (c2 or (h2 and w2)):
            continue
        if isinstance(m, int) and m > last or late(mr, last):
            m, mr = None, ""
        if isinstance(dv, int) and dv > last:
            dv = None
        fams.append([fid, h2, w2, c2, m, mr, dv])
    codes = {c for r in people for c in r[CODES]}
    return dict(root=rid.get(root, root), people=people, life=life,
                refs=per_open("refs"), trees={}, ot={}, wt={},
                col={c: v for c, v in (data.get("col") or {}).items() if c in codes},
                added={}, moves=per_open("moves"), remarks=per_open("remarks"),
                steps=per_open("steps"), house=per_open("house"),
                rel={p: v for p, v in rel.items() if v}, fams=fams)


def home(data: Mapping[str, Any], fam: Mapping[str, Any], public_views: set[str], last: int) -> dict[str, Any]:
    """The home page's data for a public build: search over the people the
    public family page names (its placeholders are not searchable, the root
    excepted), views marked present only when built."""
    named = {r[ID]: r for r in fam["people"]}
    people = [r[:3] + [None if isinstance(r[3], int) and r[3] > last else r[3]] + r[4:]
              for r in data["people"] if r[0] in named]
    root = fam["root"]
    if root not in {r[0] for r in people} and root in named:
        people.insert(0, [root, named[root][NAME], None, None, ""])
    views = [[f, t, a, ok and f in public_views] for f, t, a, ok in data.get("views", [])]
    return dict(data, people=people, root=root, views=views)


def verify(data: Any, last: int, where: str = "") -> list[str]:
    """Problems: any year after `last` anywhere in the data."""
    bad = sorted({y for y in years(data) if y > last})
    return [f"{where}: mentions {', '.join(map(str, bad[:8]))}" + (" ..." if len(bad) > 8 else "")] if bad else []


# geography.html (geoview.pack): a row is a point of a person's life
G_PERSON, G_DIED, G_SPOUSES = 0, 7, 8
G_TABS = {1: "t", 2: "l", 5: "d", 8: "lv", 9: "name", 10: "parish", 11: "place"}   # row column -> string table


def geography(data: Mapping[str, Any], open_: set[str], last: int) -> dict[str, Any]:
    """The map's data for open people only: their points with no later
    year, the string tables rebuilt from what is kept (so no dropped name
    stays in them), steps between kept points; the work list's loose ends
    left out."""
    tabs = data["tabs"]
    keep_p = [i for i, p in enumerate(data["people"]) if p[G_PERSON] in open_]
    pnew = {old: new for new, old in enumerate(keep_p)}

    def resolved(r: list) -> list:
        return [tabs[t][r[c]] if isinstance(r[c], int) and r[c] < len(tabs[t]) else r[c]
                for c, t in G_TABS.items()]
    kept_rows = [(i, r) for i, r in enumerate(data["rows"])
                 if r[0] in pnew and not late([r[3], r[4], *r[12:15]], last) and not late(resolved(r), last)]
    rnew = {old: new for new, (old, _) in enumerate(kept_rows)}
    new_tabs: dict[str, list[str]] = {k: [] for k in tabs}
    index: dict[str, dict[int, int]] = {k: {} for k in tabs}

    def code(t: str, i: int) -> int:
        if i not in index[t]:
            index[t][i] = len(new_tabs[t])
            new_tabs[t].append(tabs[t][i])
        return index[t][i]
    rows = []
    for _, r in kept_rows:
        r = list(r)
        r[0] = pnew[r[0]]
        for c, t in G_TABS.items():
            r[c] = code(t, r[c])
        rows.append(r)
    people = []
    for i in keep_p:
        p = list(data["people"][i])
        if isinstance(p[G_DIED], int) and p[G_DIED] > last:
            p[G_DIED] = None
        p[G_SPOUSES] = [pnew[s] for s in p[G_SPOUSES] if s in pnew]
        people.append(p)
    steps = [[rnew[a], rnew[b], *rest] for a, b, *rest in data.get("steps", []) if a in rnew and b in rnew]
    codes = {(p[5] or "").split(" ")[0] for p in people}
    return dict(tabs=new_tabs, people=people, rows=rows, steps=steps, ends=[],
                col={c: v for c, v in (data.get("col") or {}).items() if c in codes})


ARCHIVE_PRIVATE = ("shelf_image", "notes", "errata")     # the local shelf, and free text
# what dates a citation: its event, and its volume's span (MyHeritage's, Riksarkivet's)
ARCHIVE_DATES = ("event_date", "years", "ra_years")
# a source's name and link: their years are the span of a whole archive or
# collection ("Exempel kyrkoarkiv (1643-1999)"), not the record's date
ARCHIVE_TITLES = ("source_title", "resourced", "url", "ra_note", "mh_volume", "cited_as")
LATE_DEATH = re.compile(r"† (\d{4})")


def archive_row(r: Mapping[str, Any], last: int) -> dict[str, Any] | None:
    """A citation for the public build, or None when its event or its
    volume runs past `last`. Shelf paths and free text go; a source name or
    link mentioning a later year is blanked; a later death in the label
    reads "† after LAST" (decisions.md, "The public build's rule")."""
    if any(late(r.get(k), last) for k in ARCHIVE_DATES):
        return None
    label = LATE_DEATH.sub(lambda m: m[0] if int(m[1]) <= last else f"† after {last}", r.get("label") or "")
    out = dict(r, label=label, **{k: "" for k in ARCHIVE_PRIVATE},
               **{k: "" for k in ARCHIVE_TITLES if late(r.get(k), last)})
    return None if late(out, last) else out      # a later year anywhere else: out, to be safe


def archives(data: Mapping[str, Any], open_: set[str], last: int) -> dict[str, Any]:
    """The archives' data: the citations of open people dated by their event
    and their volume's span up to `last` (archive_row); parishes as they are."""
    rows = [a for r in data["rows"] if r.get("mh_id") in open_
            for a in [archive_row(r, last)] if a is not None]
    return dict(data, rows=rows, proband="Proband")


def old_maps(layers: list[dict], by_place: Mapping[str, list[dict]], last: int,
             viewer: str) -> tuple[list[dict], dict[str, list[dict]]]:
    """maps.json's layers and oldmaps.json's thumbnails dated by `last`, each
    old map's full scan linked at Riksarkivet (viewer + image id) instead of
    the local shelf, whose path (`full`) is left out; an old map without an
    image id has no public link and goes."""
    keep = [m for m in layers if isinstance(m.get("year"), int) and m["year"] <= last]
    places = {p: [{k: v for k, v in e.items() if k != "full"} | {"url": viewer + e["image"]}
                  for e in es if isinstance(e.get("year"), int) and e["year"] <= last and e.get("image")]
              for p, es in by_place.items()}
    return keep, {p: es for p, es in places.items() if es}
