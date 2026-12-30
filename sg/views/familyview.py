"""
The family page: one person in focus, their pedigree four generations up (above them)
and their close family around them, read from the tree store. Click anyone
to move the focus; the focus lives in the address, so a person's page can be
bookmarked or opened from another view.

    sg familyview       # writes data/output/family.html (private: names)

Each person shows their years, their lineage codes from the proband (one
per path under pedigree collapse), and counts: tree events, source
citations, and tree-linked or documented matches whose path ends at them.
A parent the tree does not name is drawn as an empty parent slot.
A line on top says how the focus is related to the proband ("wife of
X's 2nd cousin"), by the shortest path that prefers blood to marriage,
with the people along it as links back. Each household row has a lifeline
on one time scale for the page (birth to death, fading where no death is
recorded, a tick for the marriage). Below the references, the descendants:
a row each with their partners, generations indented, lifelines on the
section's own time scale, two generations open (fewer past 250 rows).

Link scheme (after #): p=<store person id>, e.g. #p=MH:I1. Without it the
page opens on the proband.

Sketch: reads the store only (no GEDCOM), except to find the proband's
store id; match counts come from the rebuilt assertion tables.
"""
import csv
import json
import re
import sqlite3
import sys
from collections import defaultdict
from pathlib import Path
from typing import Any, NamedTuple

from sg.common import lineage
from sg.views import page_rows, viewkit
from sg.views.page_rows import (Added, Family, Household, LifeEvent, Move, OtherTree, Person, Reference,
                                Remark)
from sg.common.intervals import years as _span
from sg.records import place_hierarchy


def lineage_codes(parents, root, depth=12):
    """person -> sorted lineage codes from root ('' for root itself).
    parents: person -> (father, mother), either may be None."""
    codes = defaultdict(list)
    todo = [(root, "")]
    while todo:
        p, c = todo.pop()
        codes[p].append(c)
        if len(c) < depth:
            f, m = parents.get(p, (None, None))
            if f:
                todo.append((f, c + "F"))
            if m:
                todo.append((m, c + "M"))
    return {p: sorted(cs, key=lambda c: (len(c), c)) for p, cs in codes.items()}


ARCHIVAL = ("ra-full", "ra-link", "mh-record", "mh-index", "other")


def _lead_key(r):
    """(volume, page) of the citation a copy is the same as (`same_as`,
    "ra-full Socken A I/5 p. 10 bild 2 (person)"), or "" for a lead."""
    m = re.match(r"\S+ (.+?) p\. (\S+)(?: bild \d+)? \(", r.get("same_as") or "")
    return (m[1], m[2]) if m else ""


def _shelf_url(r):
    """Riksarkivet's link to the shelf image a page-only citation's page is
    on (volumes.mark_shelf_images), or ""."""
    from sg.records import riksarkivet
    n = str(r.get("shelf_image") or "")
    return riksarkivet.image_url(r["ra_images"], int(n)) if n.isdigit() and r.get("ra_images") else ""


def references(rows, pages=None, checks=None):
    """volume_refs rows -> {store id: [Reference]}, one row per volume
    and page, in the shared reference order; and {store id: [other trees' keys]}
    (other_trees.py: a MyHeritage site token, or Geni / FamilySearch)."""
    from sg.readers import references as refs
    from sg.records import other_trees
    out, trees = defaultdict(list), defaultdict(list)
    for r in rows:
        pid, tier = r.get("mh_id"), r.get("tier")
        if not pid:
            continue
        if tier == "tree":
            k = other_trees.site_key(r.get("url")) or next(
                (n for n, rx in other_trees.SHARED.items() if rx.search(r.get("source_title", ""))), "")
            if k and k not in trees[pid]:
                trees[pid].append(k)
        elif tier in ARCHIVAL:
            k = refs.order_key(r.get("years"), r.get("parish") or r.get("archive_code"), r.get("series"), r.get("vol"))
            vol = r.get("volume") or r.get("mh_volume") or r.get("source_title") or ""
            cited = Reference(r.get("event", ""), r.get("event_date", ""), vol, r.get("years", ""), r.get("page", ""),
                              r.get("url") or r.get("ra_viewer") or "", tier, r.get("parish", ""), 1, [], [], "")
            out[pid].append((k, cited, _lead_key(r), _shelf_url(r)))
    res = {}
    for p, v in out.items():
        rows = _one_per_page(sorted(v, key=lambda t: (t[0], bool(t[2]))))   # a lead before its copies
        res[p] = [r._replace(hint=" · ".join(h for h in (
            page_hint(pages or {}, [r.url] + r.urls, r.page),
            check_hint((checks or {}).get((p, r.volume, r.page)))) if h)) for r in rows]
    return res, dict(trees)


def _one_per_page(cited):
    """One Reference per page of (order, Reference, lead key, shelf link)s:
    the same page cited again, for another event, through another link
    (MyHeritage's record, Riksarkivet's image), or a copy of a citation
    (volumes.mark_same_citations: its lead's page) is counted and its event
    and link added, not repeated."""
    seen: dict[Any, Reference] = {}
    for _, x, lead, shelf in cited:
        k = lead or ((x.volume, x.page) if x.page else x[:5])
        if k not in seen:
            seen[k] = x._replace(urls=[shelf] if shelf else [])
            continue
        r = seen[k] = seen[k]._replace(count=seen[k].count + 1)
        if x.event != r.event and [x.event, x.date] not in r.more:
            r.more.append([x.event, x.date])
        for u in (x.url, shelf):
            if u and u != r.url and u not in r.urls:
                r.urls.append(u)
    return list(seen.values())


class ShelfHints(NamedTuple):
    """What was read from the archive shelf's pages (shelf_hints)."""
    pages: dict[tuple[str, int], tuple[str, str, str]] = {}
    moves: dict[str, list[Move]] = {}
    remarks: dict[str, list[Remark]] = {}
    households: dict[str, list[Household]] = {}
    checks: dict[tuple[str, str, str], tuple[str, str, str, str]] = {}


def _tsv(path):
    """A tab-separated file's rows; none when it is absent."""
    if not path.exists():
        return
    with open(path, encoding="utf-8") as f:
        yield from csv.DictReader(f, delimiter="\t", quoting=csv.QUOTE_NONE)


def shelf_hints(archive, data_dir, private=()):
    """Hints read from the archive shelf (shelf(1)), shown, never stored:
    ShelfHints of {(image series, image): (label, written page, verdict)}
    from archive/pages.tsv, and by store id the Moves in
    data_dir/moves_read.tsv, the Remarks in remarks_read.tsv, the Households
    in households_read.tsv, and {(store id, volume, page): (verdict, image,
    name read, farm read)} from citations_read.tsv; all written by
    register_ocr/rows.py. Empty when the files are absent. private: volume
    names whose read text is left out (a snapshot's volumes within 110
    years, backup(1)): their moves, remarks, households and written labels
    go, their checks keep the verdict without the text."""
    out = Path(data_dir)
    pages, checks = {}, {}
    moves, remarks, house = defaultdict(list), defaultdict(list), defaultdict(list)
    for r in _tsv(Path(archive) / "pages.tsv"):
        if r["written"] and r["verdict"].startswith("label differs") and r["volume"] not in private:
            pages[(r["volume"], int(r["image"]))] = (r["ra_label"], r["written"], r["verdict"])
    for r in _tsv(out / "moves_read.tsv"):
        if r["volume"] not in private:
            moves[r["mh_id"]].append(Move(r["dir"], r["year"], r["place"], r["text"], r["volume"], r["page"], r["verdict"]))
    for r in _tsv(out / "remarks_read.tsv"):
        if r["volume"] not in private:
            remarks[r["mh_id"]].append(Remark(r["column"], r["flag"], r["text"], r["volume"], r["page"]))
    for r in _tsv(out / "households_read.tsv"):
        if r["volume"] not in private:
            house[r["mh_id"]].append(Household(
                r["role"], int(r["size"]), int(r["servants"]), int(r["lodgers"]),
                [e.split(": ", 1) for e in r["elders"].split(" | ") if ": " in e], r["volume"], r["years"], r["page"]))
    for r in _tsv(out / "citations_read.tsv"):
        text = ("", "") if r["volume"] in private else (r["name_read"], r["farm_read"])
        checks[(r["mh_id"], r["volume"], r["page"])] = (r["verdict"], r["image"], *text)
    return ShelfHints(pages, dict(moves), dict(remarks), dict(house), checks)


def check_hint(c):
    """What the shelf's text says about a citation (rows.py's verdict in
    citations_read.tsv): the person's line read, the farm only, or why the
    page could not be found; '' without a check."""
    if not c:
        return ""
    verdict, image, name, farm = c
    guess, _, v = verdict.rpartition(": ")
    how = guess.split(",")[0] if guess.startswith(("counted by sides", "from the written")) else "page not labelled"
    where = f"{how}; on image {image}: " if guess and image else ""
    if v == "row found":
        return f"{where}read on the page: '{name}'"
    if v == "farm read":
        return f"{where}the farm read on the page ('{farm}'), not the person"
    if v in ("unsure", "not read"):
        return f"{where}the person not read on the page" + (f" (closest: '{name}')" if name else "")
    if v == "past the last label":
        return "page past the volume's last page label: another numbering, or another volume?"
    if v in ("no page labels", "before the first label", "no page label"):
        return f"page not found on the shelf ({v})"
    return ""


def page_hint(pages, urls, cited):
    """'p. 407 written on this image (labelled 406)' for a reference whose
    image the shelf read a different page number on."""
    for u in urls:
        m = re.search(r"bildvisning/([A-Za-z]?\d+)_(\d+)", u or "")
        if m and (m.group(1), int(m.group(2))) in pages:
            label, written, _ = pages[(m.group(1), int(m.group(2)))]
            if cited and cited in written.split("-"):
                return ""
            return f"p. {written} written on this image (labelled {label or 'without a page'})"
    return ""


def person_fixes(fixes):
    """errata [[fix]] entries on a person's birth or death -> {store id: {field: entry}}."""
    out = defaultdict(dict)
    for f in fixes:
        k, field = f.get("key", ""), f.get("field", "")
        if k.startswith("person:") and field in ("birth", "death"):
            out[k[7:]][field] = f
    return out


def added(db, notes=(), fixes=()):
    """Per person, what is kept beside MyHeritage, for the "Notes and added
    sources" section: errata fixes and notes keyed person:<id>, and citations
    added in the store (source, page, and the reason given, which quotes the
    record)."""
    out = defaultdict(list)
    for e in fixes:
        k = e.get("key", "")
        if k.startswith("person:"):
            out[k[7:]].append(Added("fix", str(e.get("date", "")),
                                    f"{e.get('field', '')}: {e.get('was') or '—'} → {e.get('now', '')}",
                                    e.get("source", ""), ""))
    why = {}
    try:
        db.execute("select at, what, why from change limit 0")
        db.execute("select origin, source, page, event from citation limit 0")
    except sqlite3.OperationalError:           # a store without edits: notes and fixes only
        db = None
    for at, what, w in (db.execute("select at, what, why from change") if db else ()):
        m = re.match(r"(\S+): cited (\S+)(?: (.*?))?(?: on event \d+)?$", what or "")
        if m:
            why[(m[1], m[2], m[3] or "")] = ((at or "")[:10], w or "")
    tags = dict(BIRT="birth", CHR="baptism", DEAT="death", BURI="burial", MARR="marriage", RESI="residence")
    cited: dict[tuple[str, str, str], Added] = {}      # one row per source and page, its events listed
    for owner, src, page, title, tag in (db.execute(
            "select c.owner, c.source, coalesce(c.page, ''), s.title,"
            " case when e.tag = 'EVEN' and e.type is not null then e.type else e.tag end from citation c"
            " join source s on s.id = c.source left join event e on e.n = c.event"
            " where c.origin like 'edit:%' order by c.n") if db else ()):
        key, tag = (owner, src, page), tags.get(tag, (tag or "").lower())
        if row := cited.get(key):
            if tag and tag not in row.head:
                cited[key] = row._replace(head=row.head.replace(" — ", f", {tag} — ", 1))
            continue
        at, w = why.get(key, ("", ""))
        img = re.search(r"bild ([A-Za-z]?\d+_\d+)", page)
        cited[key] = Added("src", at, f"{tag or 'person'} — {title}{'; ' + page if page else ''}", w,
                           img.group(1) if img else "")
    for (owner, _, _), row in cited.items():
        out[owner].append(row)
    for e in notes:
        k = e.get("key", "")
        if k.startswith("person:"):
            out[k[7:]].append(Added("note", str(e.get("date", "")), "", e.get("text", ""), ""))
    return out


def other_trees(out_dir, trees):
    """Other trees (other_trees.py's CSVs in out_dir) for the page: {key:
    OtherTree}, and {store id: WikiTree
    profile}; a person's WikiTree managers join their list in `trees`."""
    table, profile = {}, {}
    path = out_dir / "other_trees.csv"
    if path.exists():
        for r in csv.DictReader(open(path, encoding="utf-8")):
            table[r["key"]] = OtherTree(r["kind"], r["title"], int(r["people"] or 0), r["youngest"],
                                        r["link"], int(r["living"] or 0), r.get("dna_match", ""))
    path = out_dir / "wikitree_links.csv"
    if path.exists():
        for r in csv.DictReader(open(path, encoding="utf-8")):
            if r["mh_id"] and (r["how"] in ("seed", "walk") or r["how"].startswith("search")):
                profile[r["mh_id"]] = r["wikitree"]
                trees.setdefault(r["mh_id"], []).extend(
                    m for m in r["managers"].split() if m not in trees.get(r["mh_id"], []))
    return table, profile


def collect(db, root, ref_rows=(), fixes=(), notes=(), hints=ShelfHints(), steps=None, out_dir=None, rel=None):
    """The lens's data from a store connection; root is the proband's store id;
    rel: relations.levels(), the evidence for each parent link;
    ref_rows: the volume_refs rows (volumes.py), for the references section;
    fixes: errata [[fix]] entries, of which a person's birth and death apply
    while the store still says what the erratum calls `was`."""
    people = _people(db)
    applied = _apply_fixes(people, person_fixes(fixes))
    fams = _families(db)
    codes = lineage_codes(_parents(fams), root)
    refs, trees = references(ref_rows, hints.pages, hints.checks)
    ot, wt = other_trees(out_dir, trees) if out_dir else ({}, {})
    col = {c: [lineage.color(c), lineage.color(c, dark=True)] for cs in codes.values() for c in cs if c}
    here = lambda by_person: {k: v for k, v in (by_person or {}).items() if k in people}
    return dict(root=root, people=_person_rows(db, people, codes), life=_life(db, people, applied),
                refs=refs, trees=trees, ot=ot, wt=wt, col=col,
                added=added(db, notes, fixes), moves=here(hints.moves), remarks=here(hints.remarks),
                steps=here(steps), house=here(hints.households), rel=_rel(rel, people), fams=fams)


def _people(db):
    """store id -> what the store's names and dates say of the person: name,
    sex, unk and gl (Person's unknown and given_len), and where recorded b
    and d (years), br and dr (as written), dk (a death known)."""
    from sg.store import tree_store
    people = {}
    for pid, g, s, sex in db.execute("select id, given, surname, sex from person"):
        g, s = tree_store.name_parts(g, s)    # unknown parts absent; unk says which
        people[pid] = dict(name=f"{g} {s}".strip(), sex=sex or "", unk=("" if g else "g") + ("" if s else "s"), gl=len(g))
    for pid, tag, date in db.execute("select owner, tag, date from event where tag in ('BIRT','DEAT')"):
        if pid in people:
            k = "b" if tag == "BIRT" else "d"
            people[pid][k], people[pid][k + "r"] = _span(date)[0], date or ""
            if tag == "DEAT":                  # a death known, dated or not ("1 DEAT Y")
                people[pid]["dk"] = 1
    return people


def _apply_fixes(people, fixes):
    """Write the errata's births and deaths into people; {store id: [(field,
    entry)]} of those that applied."""
    applied = defaultdict(list)
    for pid, fs in fixes.items():
        for field, f in fs.items():
            k = "b" if field == "birth" else "d"
            if pid in people and people[pid].get(k + "r", "") == (f.get("was") or ""):
                people[pid][k], people[pid][k + "r"] = _span(f["now"])[0], f["now"]
                applied[pid].append((field, f))
    return applied


def _families(db):
    """The store's families, with the first marriage and divorce dated."""
    kids, married, divorced = defaultdict(list), {}, {}
    for fid, child in db.execute("select family, child from child order by rowid"):
        kids[fid].append(child)
    for owner, tag, date in db.execute("select owner, tag, date from event where tag in ('MARR', 'DIV')"):
        if date:
            (married if tag == "MARR" else divorced).setdefault(owner, (_span(date)[0], date))
    return [Family(fid, h, w, kids.get(fid, []), *married.get(fid, (None, "")), divorced.get(fid, (None, ""))[0])
            for fid, h, w in db.execute("select id, husb, wife from family")]


def _parents(fams):
    """child -> (father, mother), of the first family they are in."""
    out = {}
    for f in fams:
        for c in f.children:
            out.setdefault(c, (f.husband, f.wife))
    return out


def _person_rows(db, people, codes):
    """The Persons, with their counts from the store."""
    events = dict(db.execute("select owner, count(*) from event group by owner"))
    citations = dict(db.execute("select owner, count(*) from citation group by owner"))
    ending = _matches_by_code(db)
    kits = dict(db.execute("select person, count(*) from dna_match where person is not null and person != ''"
                           " group by person"))
    return [Person(id=pid, name=p["name"], sex=p["sex"], birth=p.get("b"), death=p.get("d"), codes=codes.get(pid, []),
                   events=events.get(pid, 0), citations=citations.get(pid, 0),
                   matches=len(set().union(*(ending.get(c, set()) for c in codes.get(pid, [])))),
                   kits=kits.get(pid, 0), birth_date=p.get("br", ""), death_date=p.get("dr", ""),
                   dead=p.get("dk", 0), unknown=p["unk"], given_len=p["gl"]) for pid, p in people.items()]


def _matches_by_code(db):
    """lineage code -> the matches whose documented or tree path ends there."""
    out = defaultdict(set)
    for t in ("out_assertions_tree", "out_assertions_documented"):
        try:
            for lin, mk in db.execute(f"select lineage, match_key from {t}"):
                out[lin].add(mk)
        except sqlite3.OperationalError:       # the step that writes this table has not run
            pass
    return out


def _life(db, people, applied):
    """store id -> LifeEvents, places shown as the geography view shows
    them, an applied erratum in place of the event it corrects."""
    hier = place_hierarchy.Hierarchy.of_store(db)
    life = defaultdict(list)
    for owner, tag, typ, date, place, value, parish in db.execute(
            # a place from the store alone (records placed it, the tree has no
            # text) is named with its parish: "Gyllenfors, Anderstorp"
            "select e.owner, e.tag, e.type, e.date, coalesce(nullif(e.place, ''), p.name ||"
            " case when p.parish is not null and p.parish != p.name then ', ' || p.parish else '' end), e.value,"
            " coalesce(p.parish, case when e.place_id like 'parish:%' then substr(e.place_id, 8) end)"
            " from event e left join place p on p.id = e.place_id order by e.owner, e.n"):
        if owner in people:
            # GEDCOM's "Y" only says the event happened: the row itself says that
            # a free event is named by its type ("Court sentence"), not "event"
            life[owner].append(LifeEvent(typ if tag == "EVEN" and typ else tag, date or "",
                                         hier.label(place, parish or None) if place else "",
                                         "" if value == "Y" else value or "", None, parish or ""))
    for pid, fs in applied.items():
        for field, f in fs:
            tag = "BIRT" if field == "birth" else "DEAT"
            life[pid] = [e for e in life[pid] if e.tag != tag] + [
                LifeEvent(tag, f["now"], "", "erratum: " + f.get("source", ""), None, "")]
    return life


def _rel(levels, people):
    """{child: {parent: [level, evidence]}}, the tree-only links left out
    (the page reads a missing link as the tree alone)."""
    out = defaultdict(dict)
    for (c, p), (level, why) in (levels or {}).items():
        if level != "tree" and c in people:
            out[c][p] = [level, why]
    return dict(out)


def write(path, data):
    path.write_text(viewkit.embed(HTML.replace("__NAV__", viewkit.nav("family.html"))
                                  .replace("__DATEJS__", viewkit.DATE_JS + "\n" + viewkit.NAME_JS)
                                  .replace("__SLAKTJS__", viewkit.SLAKT_JS)
                                  .replace("__FOLDJS__", viewkit.FOLD_JS + viewkit.OFFLINE_JS), data),
                    encoding="utf-8")


HTML = viewkit.template("family").replace("__ROWS__", page_rows.script(page_rows.FAMILY))
HTML = HTML.replace("__LINEAGE_DARK__", lineage.css_vars(dark=True)).replace("__LINEAGE__", lineage.css_vars())


def build(cfg, path, private=()):
    """family.html at path from the store and the outputs beside
    family.html's usual place; private: volume names whose read text is
    left out (shelf_hints), for a snapshot. Returns the page's data."""
    from sg.common import config
    from sg.store import tree_store
    store = tree_store.default_store()
    vr = config.path(cfg, "volume_refs.csv")
    rows = list(csv.DictReader(open(vr, encoding="utf-8"))) if vr.exists() else []
    from sg.records import errata
    er = errata.load(config.path(cfg, "errata.toml"))
    out = config.path(cfg, "family.html").parent        # the output folder
    hints = shelf_hints(config.shelf(cfg), out, private)
    ls = out / "life_steps.json"        # Geography's steps, labelled by the family (geoview.life_steps)
    steps = json.loads(ls.read_text(encoding="utf-8")) if ls.exists() else {}
    from sg.readers import gedcom_io
    from sg.records import relations
    _, rel = relations.from_store(store.db, cfg, out)
    data = collect(store.db, gedcom_io.proband_id(cfg), rows, er["fix"], er["note"], hints, steps, out, rel)
    write(path, data)
    return data


def _main(argv):
    from sg.common import config
    cfg = config.load()
    path = config.path(cfg, "family.html")
    data = build(cfg, path)
    print(f"{len(data['people'])} people, {len(data['fams'])} families -> {path}")


if __name__ == "__main__":
    _main(sys.argv[1:])
