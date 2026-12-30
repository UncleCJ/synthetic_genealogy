"""The public audience's rule over the data the views build (site(1),
RULES): nothing dated after `last` (the year OPEN_AFTER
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

from sg.views import archivesview
from sg.views.page_rows import Family, LifeEvent, MapPerson, Person, Point, Step

GAP = 15            # a parent is at least this much older than a child
YEAR = re.compile(r"(?<!\w)(1[0-9]{3}|20[0-9]{2})(?!\w)")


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


def birth_bounds(people: Iterable[Person], fams: Iterable[Family]) -> dict[str, int]:
    """{person: latest year the person can have been born}, where known."""
    ub: dict[str, int] = {}
    for r in people:
        for v in (r.birth, r.death):
            if isinstance(v, int):
                ub[r.id] = min(ub.get(r.id, v), v)
    kids: dict[str, list[str]] = {}
    for f in fams:
        for p in (f.husband, f.wife):
            if p:
                kids.setdefault(p, []).extend(f.children)
                if isinstance(f.married, int):
                    ub[p] = min(ub.get(p, f.married - GAP), f.married - GAP)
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
    people = {r.id: r for r in (Person(*r) for r in data["people"])}
    fams = [Family(*f) for f in data["fams"]]
    ub = birth_bounds(people.values(), fams)
    open_ = {p for p, y in ub.items() if y <= last and p in people}
    parents: dict[str, tuple[str | None, str | None]] = {}
    for f in fams:
        for c in f.children:
            parents.setdefault(c, (f.husband, f.wife))
    keep: list[str] = []
    for f in fams:                                   # siblings of an open person
        if any(c in open_ for c in f.children):
            keep += [c for c in f.children if c not in open_]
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


def _code(r: Person) -> str:
    return r.codes[0] if r.codes else ""


def family(data: Mapping[str, Any], last: int) -> dict[str, Any]:
    """The family page's data with the public rule applied."""
    open_, ids = plan(data, last)
    kept = open_ | set(ids)
    rid = {p: ids.get(p, p) for p in kept}
    root = data["root"]

    people = []
    for r in (Person(*r) for r in data["people"]):
        if r.id in open_:
            r = r._replace(matches=0, kits=0)
            if isinstance(r.death, int) and r.death > last or late(r.death_date, last):
                r = r._replace(death=None, death_date=f"AFT {last}")
            if late(r.birth_date, last):
                r = r._replace(birth_date="")
            people.append(r)
        elif r.id in ids:
            code = _code(r)
            on_chain = r.id == root or bool(code)
            label = _label(code, r.sex) if on_chain else _sibling_label(r.sex)
            people.append(Person(ids[r.id], label, r.sex, None, None, list(r.codes), 0, 0, 0, 0, "", "",
                                 given_len=len(label)))

    def per_open(key: str) -> dict[str, Any]:
        return {p: [x for x in v if not late(x, last)]
                for p, v in (data.get(key) or {}).items() if p in open_}

    life = {p: [e for e in v if LifeEvent(*e).date and not late(e, last)]       # undated events go too
            for p, v in (data.get("life") or {}).items() if p in open_}
    rel = {p: {q: v for q, v in qs.items() if q in open_ and not late(v, last)}
           for p, qs in (data.get("rel") or {}).items() if p in open_}
    fams = []
    for f in (Family(*f) for f in data["fams"]):
        f = f._replace(husband=rid.get(f.husband) if f.husband else None, wife=rid.get(f.wife) if f.wife else None,
                       children=[rid[c] for c in f.children if c in kept])
        if not (f.husband or f.wife) or not (f.children or (f.husband and f.wife)):
            continue
        if isinstance(f.married, int) and f.married > last or late(f.married_date, last):
            f = f._replace(married=None, married_date="")
        if isinstance(f.divorced, int) and f.divorced > last:
            f = f._replace(divorced=None)
        fams.append(f)
    codes = {c for r in people for c in r.codes}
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
    named = {r.id: r for r in (Person(*r) for r in fam["people"])}
    people = [r[:3] + [None if isinstance(r[3], int) and r[3] > last else r[3]] + r[4:]
              for r in data["people"] if r[0] in named]
    root = fam["root"]
    if root not in {r[0] for r in people} and root in named:
        people.insert(0, [root, named[root].name, None, None, ""])
    views = [[f, t, a, ok and f in public_views] for f, t, a, ok in data.get("views", [])]
    return dict(data, people=people, root=root, views=views)


def verify(data: Any, last: int, where: str = "") -> list[str]:
    """Problems: any year after `last` anywhere in the data."""
    bad = sorted({y for y in years(data) if y > last})
    return [f"{where}: mentions {', '.join(map(str, bad[:8]))}" + (" ..." if len(bad) > 8 else "")] if bad else []


# geography.html (geoview.pack): a Point's field -> the string table it points into
POINT_TABS = {"type": "t", "layer": "l", "precision": "d", "level": "lv", "name": "name", "parish": "parish",
              "place": "place"}


def geography(data: Mapping[str, Any], open_: set[str], last: int) -> dict[str, Any]:
    """The map's data for open people only: their points with no later
    year, the string tables rebuilt from what is kept (so no dropped name
    stays in them), steps between kept points; the work list's loose ends
    left out."""
    tabs = data["tabs"]
    old = [MapPerson(*p) for p in data["people"]]
    keep_p = [i for i, p in enumerate(old) if p.id in open_]
    pnew = {i: n for n, i in enumerate(keep_p)}

    def resolved(r: Point) -> list[Any]:
        at = {f: getattr(r, f) for f in POINT_TABS}
        return [tabs[POINT_TABS[f]][i] if isinstance(i, int) and i < len(tabs[POINT_TABS[f]]) else i
                for f, i in at.items()]
    kept_rows = [(i, r) for i, r in enumerate(Point(*r) for r in data["rows"])
                 if r.person in pnew and not late([r.y0, r.y1, r.date, r.detail, r.url], last)
                 and not late(resolved(r), last)]
    rnew = {i: n for n, (i, _) in enumerate(kept_rows)}
    new_tabs: dict[str, list[str]] = {k: [] for k in tabs}
    index: dict[str, dict[int, int]] = {k: {} for k in tabs}

    def code(t: str, i: int) -> int:
        if i not in index[t]:
            index[t][i] = len(new_tabs[t])
            new_tabs[t].append(tabs[t][i])
        return index[t][i]
    rows = []
    for _, r in kept_rows:
        recoded: dict[str, Any] = {f: code(t, getattr(r, f)) for f, t in POINT_TABS.items()}
        rows.append(r._replace(person=pnew[r.person], **recoded))
    people = [p._replace(died=None if isinstance(p.died, int) and p.died > last else p.died,
                         spouses=[pnew[s] for s in p.spouses if s in pnew]) for p in (old[i] for i in keep_p)]
    steps = [s._replace(start=rnew[s.start], end=rnew[s.end]) for s in (Step(*s) for s in data.get("steps", []))
             if s.start in rnew and s.end in rnew]
    codes = {(p.lineage or "").split(" ")[0] for p in people}
    return dict(tabs=new_tabs, people=people, rows=rows, steps=steps, ends=[],
                col={c: v for c, v in (data.get("col") or {}).items() if c in codes})


LATE_DEATH = re.compile(r"† (\d{4})")


def archive_row(r: Mapping[str, Any], last: int) -> dict[str, Any] | None:
    """A citation for the public build by its fields' public kinds
    (archivesview.FIELDS), or None when a `date` field, or a later year
    left anywhere after the rest, runs past `last`."""
    kind = archivesview.FIELDS
    if unknown := sorted(set(r) - set(kind)):
        raise SystemExit(f"archives.html: no public kind for {', '.join(unknown)} (archivesview.FIELDS)")
    if any(late(r[k], last) for k in r if kind[k] == "date"):
        return None
    out = {k: "" if kind[k] == "private" or (kind[k] == "source" and late(v, last)) else v for k, v in r.items()}
    out.update({k: LATE_DEATH.sub(lambda m: m[0] if int(m[1]) <= last else f"† after {last}", v or "")
                for k, v in r.items() if kind[k] == "label"})
    return None if late(out, last) else out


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
