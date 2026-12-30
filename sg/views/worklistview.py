"""
The work list (worklist.html): what needs doing, person by person (roadmap,
"Other perspectives"). So far two sources. The loose ends (lifepath.py),
each with what to do next: a citation to place or date (the person is
cited in a later household volume already), a page to open (their
household is), a volume to search, or nothing in the inventory. The errata
(errata.py), by their state against the current export: a fix still
waiting upstream in MyHeritage, one the export now has (the entry can go),
a conflict, an orphan, an open note. Age checks (gedcom_audit.misplaced:
a parent too young or too old at a birth, a child born after a parent's
death or before a marriage while an earlier partner lived; and a life
past 105), skipped for a person an erratum note already covers. Unresolved places, one task per place
string with its people: a tree event that reaches no point on the map, and
a Swedish place string no parish is known for (the gazetteer to-do's
list). Parent links no one has read in a record (relations.py). Empty parent slots (an ancestor with
no parents in the tree, anyone with one parent of two), and the gaps
between record stays (residences.py's residences.csv, written just before)
with the volumes to open. Written by the geography step. Private (holds
names).
"""
from sg.views import viewkit
from sg.views.page_rows import LooseEnd, MapPerson, Point

# what a loose end asks for, in the order a genealogist would take them
KINDS = [("conflict", "errata: the export says neither what the fix calls was nor now; check which is right"),
         ("orphan", "errata: the key matches nothing in the export any more; re-key or drop the entry"),
         ("upstream", "errata: fixed here, still to correct in MyHeritage"),
         ("duplicate", "a MyHeritage record citing the page a Riksarkivet citation cites: merge or drop it in MyHeritage"),
         ("retire", "errata: MyHeritage now says what the fix says; the entry can go"),
         ("age", "an age check: a parent too young or old at the birth, a child after a parent's death, a life past 105; perhaps under the wrong union"),
         ("link", "a parent link no one has read in a record: open the baptism or the household page that names the parents (relations.py), the nearest generation first"),
         ("cited", "loose end: place or date the citation, the person is cited in a later household volume, off the path"),
         ("page", "loose end: open the page, their household is cited in a later volume"),
         ("place", "an unresolved place: not on the map, no parish known, or a town whose parish the tree doesn't name; add it to the gazetteer or data/plac_map.toml, or name the parish upstream"),
         ("parent", "an empty parent slot: an ancestor with no parents in the tree, or a parent missing beside the other"),
         ("gap", "a gap between record stays: open the household volumes in between"),
         ("search", "loose end: search the next household volume of the parish"),
         ("note", "errata: an open note or question"),
         ("research", "a research-log entry (question, hypothesis, segment, finding, note), on the nearest ancestor of its lineage; closed ones too, as background"),
         ("left", "loose end: emigrated or moved out, look where they went"),
         ("none", "loose end: no later household volume in the inventory"),
         ("unknown", "loose end: the parish archive is not in the inventory cache")]
LIFE = {"birth", "death", "burial"}


def tasks(data):
    """Loose ends of geoview.pack's data as task rows: [person id, name,
    kin, lineage, born, kind, last seen year, age, event, place, parish,
    volume, viewer, page and who]."""
    tabs = data["tabs"]
    out = []
    for e in (LooseEnd(*e) for e in data["ends"]):
        r = Point(*data["rows"][e.point])
        p = MapPerson(*data["people"][r.person])
        kind = ("left" if e.left else "cited" if e.lead == "cited" else "page" if e.lead == "household"
                else "search" if e.status == "open" else "none" if e.status == "none" else "unknown")
        out.append([p.id, p.name, p.kin, p.lineage or "", p.born, kind, e.year, e.age, e.left or tabs["t"][r.type],
                    tabs["name"][r.name], tabs["parish"][r.parish], e.volume, e.viewer, e.note])
    return out


def errata_tasks(report, rows, people, dates):
    """errata.apply's report as task rows, in the loose ends' shape: [person
    id, name, kin, lineage, born, kind, date entered, None, what ("death:
    1838 → 29 OCT 1838", or "note"), key, "", the note or the fix's source,
    "", ""]. The person is the key's, or the first citation row's that
    answers to it. A person's birth, death or burial fix (applied by the
    family page, so the report cannot judge it) is read against dates
    {(person, field): the store's date}."""
    from sg.records import errata
    owner = {}
    for r in rows:
        for k in errata.keys(r):
            owner.setdefault(k, r.get("mh_id"))
    out = []
    for e, status, _ in report:
        key, f = e.get("key", ""), e.get("field")
        pid = key[7:] if key.startswith("person:") else owner.get(key)
        if "field" in e and f in LIFE and key.startswith("person:"):
            cur, was, now = dates.get((pid, f), ""), str(e.get("was", "")), str(e.get("now", ""))
            kind = "retire" if cur == now else "upstream" if cur == was else "conflict"
        else:
            kind = {"applied": "upstream", "retired": "retire", "orphan": "orphan",
                    "attached": "note"}.get(status, "conflict")
        what = f"{f}: {e.get('was') or '—'} → {e.get('now', '')}" if "field" in e else "note"
        out.append(_row(pid, people, kind, str(e.get("date", "")), what, key,
                        e.get("text", "") if "field" not in e else e.get("source", "")))
    return out


def _row(pid, people, kind, when, what, key, text):
    p = people.get(pid) or {}
    return [pid or "", p.get("name", ""), p.get("kin", ""), p.get("lineage", ""), p.get("born"),
            kind, when, None, what, key, "", text, "", ""]


def duplicate_tasks(rows, people):
    """A MyHeritage record cited beside a Riksarkivet citation of the same
    entry (volumes.mark_same_citations): one task per person and page, to
    merge upstream. MyHeritage's own copies (Swedish and English site) are
    only collapsed, not listed."""
    out, seen = [], set()
    for r in rows:
        lead = r.get("same_as", "")
        if r.get("tier") != "mh-record" or not lead.startswith("ra-"):
            continue
        k = (r.get("mh_id"), lead)
        if k not in seen:
            seen.add(k)
            out.append(_row(r.get("mh_id"), people, "duplicate", r.get("years", ""),
                            f"{r.get('volume', '')} p. {r.get('page', '')} (MyHeritage, {r.get('source_title', '')})",
                            r.get("event", ""), f"same as {lead}"))
    return out


def age_tasks(people, misplaced=(), xref_to_id=None, skip=()):
    """Age checks: gedcom_audit.misplaced's children perhaps under the wrong
    union (with the parent's other unions as the next hint), and lives past
    105 from the people's birth and death years. skip: people already
    covered by an erratum note. The ids a tree gives itself say nothing to
    a reader, so the row names the child, their parents and the other
    unions' partners; the child by the tree's own name where the store
    doesn't know them (a tree with no MyHeritage ids)."""
    xref_to_id = xref_to_id or {}
    out = []
    for m in misplaced:
        xref = m.get("xref")
        pid = xref_to_id.get(xref) or (xref if xref in people else None)
        if pid in skip:
            continue
        others = m.get("partners") or m.get("candidates") or []     # names where the audit gives ids
        row = _row(pid, people, "age", str((people.get(pid) or {}).get("born") or ""), m["why"],
                   m.get("parents") or m["union"],
                   ("other unions: " + "; ".join(others)) if others else "")
        out.append(row if row[1] else [row[0], m.get("name", ""), *row[2:]])
    for pid, p in people.items():
        b, d = p.get("born"), p.get("died")
        if b is not None and d is not None and d - b > 105 and pid not in skip:
            out.append(_row(pid, people, "age", str(b), f"a life of {d - b} years", "", f"born {b}, died {d}"))
    return out


KIN_ORDER = ["ancestor", "relative", "spouse of relative"]
SWEDISH = ("sverige", "sweden", " län")


def _above_parish(place):
    """A place string whose innermost part is a town, a kommun, a county
    or a country ("Göteborg, Göteborg och Bohus län", "Malmöhus län"):
    there is no parish in it to find. The parish is missing from the tree,
    not from our reading of it, so it is not ours to resolve."""
    from sg.records import gazetteer, parish_names
    parts = gazetteer.plac_parts(place)
    if not parts:
        return False
    first = parts[0]
    return bool(gazetteer.region(first) or parish_names.is_kommun(first)
                or parish_names.load().is_town(first))


def place_tasks(people, unmapped=(), noparish=()):
    """One task per unresolved place string: unmapped, (string, person) for
    each tree event with no point; noparish, (string, person) for each
    Swedish place string with no known parish. The person shown is the one
    nearest the proband; the text names how many events and people."""
    near = lambda pid: (KIN_ORDER.index(people.get(pid, {}).get("kin")) if people.get(pid, {}).get("kin") in KIN_ORDER
                        else 9, len((people.get(pid, {}).get("lineage") or "x").split()[0]), pid or "")
    out = []
    swedish = [(s, p) for s, p in noparish if any(w in s.lower() for w in SWEDISH)]
    for why, pairs in (("not on the map", unmapped),
                       ("names a town or county, no parish",
                        [x for x in swedish if _above_parish(x[0])]),
                       ("no parish known", [x for x in swedish if not _above_parish(x[0])])):
        by = {}
        for s, pid in pairs:
            by.setdefault(s, []).append(pid)
        for s, pids in by.items():
            who = sorted(set(pids), key=near)
            out.append(_row(who[0], people, "place", "", s, why,
                            f"{len(pids)} event{'s' if len(pids) > 1 else ''}, {len(who)} "
                            f"{'people' if len(who) > 1 else 'person'}"))
    return out


def parent_tasks(people, families, children, births=None):
    """Empty parent slots: an ancestor with no parents in the tree, and
    anyone whose parents' family has one parent of two. families: {family:
    (husband, wife)}; children: {family: [children]}; births: {person: birth
    place as written}, the next hint."""
    births = births or {}
    of = {}
    for f, ks in children.items():
        for k in ks:
            of.setdefault(k, []).append(families.get(f, (None, None)))
    out = []
    for pid, p in people.items():
        fams = of.get(pid)
        if not fams:
            if p.get("kin") == "ancestor":
                out.append(_row(pid, people, "parent", str(p.get("born") or ""), "both parents unknown", "",
                                births.get(pid, "")))
            continue
        h, w = fams[0]
        if bool(h) != bool(w):
            out.append(_row(pid, people, "parent", str(p.get("born") or ""),
                            "mother unknown" if h else "father unknown", "", births.get(pid, "")))
    return out


def link_tasks(people, parents, levels):
    """One task per parent link of an ancestor (or the proband, kin "self") that no one
    has read in a record (relations.py): what the check found, and how many
    ancestors the tree holds above the parent, all resting on the link.
    parents: {child: (father, mother)}; levels: relations.levels()."""
    from sg.records import relations
    out = []
    for c, pair in parents.items():
        for p, word in zip(pair, ("father", "mother")):
            if not p or (people.get(c) or {}).get("kin") not in ("self", "ancestor"):
                continue        # the direct line only: a sibling of an ancestor shares the parents
            level, why = levels.get((c, p), ("tree", ""))
            if level == "seen":
                continue
            n = relations.above(parents, p)
            name = (people.get(p) or {}).get("name", p).replace("*", "")
            out.append(_row(c, people, "link", str((people.get(c) or {}).get("born") or ""),
                            f"{word} {name}: {level}", "a record disagrees" if level == "conflict" else "",
                            "; ".join(x for x in (why, f"{n} ancestors above {name.split()[0] if name else p}" if n else "") if x)))
    return out


def research_tasks(entries, people):
    """One task per research-log entry (research_log.entries()), on the
    ancestor of its shortest lineage code (MF before MFMM), else the first
    tree person of its evidence, else no one: what is "kind (status)", the
    key its id, the text its title."""
    by_code = {p.get("lineage"): pid for pid, p in people.items() if p.get("kin") in ("self", "ancestor")}
    out = []
    for rid, h in sorted(entries.items()):
        codes = sorted(h.get("lineage") or [], key=len)
        tree = [e[5:] for e in h.get("evidence") or [] if e.startswith("tree:") and e[5:] in people]
        pid = next((by_code[c] for c in codes if c in by_code), tree[0] if tree else "")
        out.append(_row(pid, people, "research", str(h.get("updated") or h.get("created") or ""),
                        f"{h.get('kind')} ({h.get('status')})", rid, h.get("title", "")))
    return out


def gap_tasks(path, people):
    """The gaps between record stays in residences.csv (residences.py),
    with the volumes it names to open."""
    import csv
    from pathlib import Path
    if not Path(path).exists():
        return []
    with open(path, encoding="utf-8") as f:
        return [_row(r["mh_id"], people, "gap", f"{r['start']}–{r['end']}", r["place"], "", r["detail"])
                for r in csv.DictReader(f) if r["kind"] == "gap"]


def anchors(data):
    """{lineage code: name} of the proband and every ancestor, for the
    headings of the page's by-generation order."""
    return {p.lineage or "": p.name for p in (MapPerson(*p) for p in data["people"]) if p.kin in ("self", "ancestor")}


def write(path, data, work=()):
    page = viewkit.template("worklist").replace("__NAV__", viewkit.nav("worklist.html"))
    path.write_text(viewkit.embed(page.replace("__NAMEJS__", viewkit.NAME_JS + "\n" + viewkit.FOLD_JS),
                                  dict(tasks=tasks(data) + list(work), kinds=KINDS, anchors=anchors(data))),
                    encoding="utf-8")
    return len(data["ends"]) + len(work)
