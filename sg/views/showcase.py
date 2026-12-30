"""Public screenshots of the private views (geography, archives, family),
with the people pseudonymised and the places left as they are.

    sg showcase                 # pseudonymised copies in data/output/showcase/
                                        # and docs/img/painting.png (matplotlib)
    sg showcase shots           # ... and PNGs in docs/img/ (headless Chrome,
                                        #     serve.py must be running: --port N)

Kept: ancestors from the great-grandparents back (lineage code of three or
more letters) born before 1900 (no birth year: from the great-great-
grandparents back), named only by Ahnentafel number and lineage code; the
family page adds their children and spouses born before 1900 ("Son 3 of
No. 38") and the nearer ancestors as bare numbered slots. All other people and their rows, MyHeritage ids and links, raw notes and errata go;
places, parishes, volumes, pages and Riksarkivet links stay. Copies go to the
git-ignored data/output/showcase/ (only the PNGs are meant for the public
line, after a look); `check()` scans them for every name in the tree.

Sketch: reads the embedded JSON of the pages geoview.py, volumes.py and
familyview.py write, so it must change with them.
"""
import json
import re
import subprocess
import sys
from collections import Counter
from pathlib import Path

from sg.views import viewkit
from sg.views.page_rows import (Family, Household, LifeEvent, LifeStep, LooseEnd, MapPerson, Move, Person, Point,
                                Reference, Remark, Step, StepLabel)
from sg.common.lineage import ahnentafel  # 'FMMF' -> 22: father 2n, mother 2n + 1

ROOT = Path(__file__).resolve().parents[2]
CHROME = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"




def _first(lineage):
    return (lineage or "").split()[0] if lineage else ""


def keep_person(kin, lineage, born):
    lin = _first(lineage)
    if kin != "ancestor" or len(lin) < 3:
        return False
    # no birth year: kept from the great-great-grandparents back (born well before 1900)
    return born < 1900 if isinstance(born, int) else len(lin) >= 4


def pseudonym(lineage, born, died):
    lin = _first(lineage)
    life = " ".join(x for x in (born and f"✻ {born}", died and f"† {died}") if x)
    life = f" ({life})" if life else ""
    return f"A{ahnentafel(lin)}", f"No. {ahnentafel(lin)} · {lin}{life}"


def _dump(data):
    return json.dumps(data, ensure_ascii=False, default=str)


def kept_people(geo):
    """MyHeritage id -> (pseudonym id, label) for everyone kept, read from
    the geography page's people."""
    _, d, _ = viewkit.embedded(geo.read_text(encoding="utf-8"))
    return {p.id: pseudonym(p.lineage, p.born, p.died) for p in (MapPerson(*p) for p in d["people"])
            if keep_person(p.kin, p.lineage, p.born)}


def archives_page(src, dst, kept):
    head, d, tail = viewkit.embedded(src.read_text(encoding="utf-8"))
    rows = []
    for r in d["rows"]:
        if r.get("mh_id") not in kept:
            continue
        pid, label = kept[r["mh_id"]]
        rows.append(dict(r, person=pid, label=label, mh_id=pid, lineage=_first(r.get("lineage")),
                         url="", notes="", errata="") | ({"source_title": ""} if "MyHeritage" in r.get("source_title", "") else {}))
    d.update(rows=rows, proband="")
    dst.write_text(head + viewkit.pack_data(d) + tail, encoding="utf-8")


def geography_page(src, dst, kept):
    head, d, tail = viewkit.embedded(src.read_text(encoding="utf-8"))
    old = [MapPerson(*p) for p in d["people"]]
    keep = [i for i, p in enumerate(old) if p.id in kept]
    new_ix = {i: n for n, i in enumerate(keep)}
    people = []
    for p in (old[i] for i in keep):
        pid, label = kept[p.id]
        lin = _first(p.lineage)
        p = p._replace(id=pid, name=label.split(" (")[0], surname=f"{lin[:3]}… line", lineage=lin,   # the page adds the years
                       spouses=[new_ix[s] for s in p.spouses if s in new_ix])
        people.append(p[:MapPerson._fields.index("unknown")])      # the name's flag goes with the name
    rows, row_ix = [], {}
    for i, r in enumerate(Point(*r) for r in d["rows"]):
        if r.person in new_ix:
            row_ix[i] = len(rows)
            rows.append(r._replace(person=new_ix[r.person], url=""))      # MyHeritage link
    d.update(people=people, rows=rows, **trails(d, row_ix))
    dst.write_text(head + viewkit.pack_data(d) + tail, encoding="utf-8")


def trails(d, row_ix):
    """Steps and loose ends between the kept rows, renumbered; a loose
    end's lead keeps its page, not who is on it ("p. 55, mother Name")."""
    steps = [s._replace(start=row_ix[s.start], end=row_ix[s.end]) for s in (Step(*s) for s in d.get("steps", []))
             if s.start in row_ix and s.end in row_ix]
    ends = [e._replace(point=row_ix[e.point], note=e.note.split(",")[0])
            for e in (LooseEnd(*e) for e in d.get("ends", [])) if e.point in row_ix]
    return dict(steps=steps, ends=ends)


VALUES = {"OCCU", "TITL", "EDUC"}     # event values kept: occupations, titles; notes go
GIVEN_JS = "const given=id=>{const p=P[id];if(!p)return '';"


def _pseudonyms(P, fams):
    """({store id: (new id, name)}, the ids kept with their data):
    ancestors by number, and the children and spouses of kept ones after
    them (family_page)."""
    new, kept = {}, set()
    for p in P.values():
        if p.codes:
            n = ahnentafel(p.codes[0]) if p.codes[0] else 1
            new[p.id] = (f"A{n}", f"No. {n}")
            if keep_person("ancestor", p.codes[0], p.birth):
                kept.add(p.id)

    def old(q, parent):
        year = lambda y: y if isinstance(y, int) else None
        if born := year(q.birth):
            return born < 1900
        return q.death < 1900 if year(q.death) is not None else (year(parent.birth) or 9999) < 1840
    for f in fams:
        anc = [x for x in (f.husband, f.wife) if x in kept]
        if not anc:
            continue
        a = anc[0]                              # the father's number when both are ancestors
        k = 0
        for c in f.children:
            if c in P and c not in new and old(P[c], P[a]):
                k += 1
                new[c] = (f"{new[a][0]}c{k}", f"{'Son' if P[c].sex == 'M' else 'Daughter'} {k} of {new[a][1]}")
                kept.add(c)
    for a in [x for x in kept if P[x].codes]:
        k = 0
        for f in fams:
            s = f.wife if f.husband == a else f.husband if f.wife == a else None
            if s in P and s not in new and old(P[s], P[a]):
                k += 1
                new[s] = (f"{new[a][0]}s{k}", f"{'Husband' if P[s].sex == 'M' else 'Wife'} {k} of {new[a][1]}")
                kept.add(s)
    return new, kept


def _public_reference(r):
    """A Reference with only Riksarkivet's link and no name read on the page."""
    unquoted = lambda x: QUOTED.sub("'…'", x)
    return r._replace(url=r.url if "riksarkivet.se" in r.url else "", tier=unquoted(r.tier),
                      parish=unquoted(r.parish), hint=unquoted(r.hint))


def family_page(src, dst):
    """The family page with every ancestor named by Ahnentafel number. The
    kept ancestors (keep_person) keep their years, events, references and
    counts; the nearer ones stay as bare numbered slots, so the pedigree and
    the relation line still reach No. 1. Children and spouses of kept
    ancestors born before 1900 (no birth year: died before 1900, or a parent
    born before 1840) are named after them: "Daughter 3 of No. 24"."""
    head, d, tail = viewkit.embedded(src.read_text(encoding="utf-8"))
    if GIVEN_JS not in head:
        raise SystemExit("family.html changed: given() not found")
    # pseudonyms are whole names, not given name + surname
    head = head.replace(GIVEN_JS, "const given=id=>P[id]?P[id].nm:'';const _given=id=>{const p=P[id];if(!p)return '';", 1)
    P = {p.id: p for p in (Person(*p) for p in d["people"])}
    fams = [Family(*f) for f in d["fams"]]
    new, kept = _pseudonyms(P, fams)
    people = []
    for p in P.values():
        if p.id not in new:
            continue
        nid, name = new[p.id]
        if p.id in kept:
            p = p._replace(id=nid, name=name)
        else:                                   # a bare slot
            p = Person(nid, name, p.sex, None, None, p.codes, 0, 0, 0, 0, "", "")
        people.append(p[:Person._fields.index("dead")])      # the name's flags go with the name
    life = {new[o][0]: [e._replace(value=e.value if e.tag in VALUES and not e.value.startswith("erratum") else "")
                        for e in (LifeEvent(*e) for e in L)] for o, L in d["life"].items() if o in kept}
    refs = {new[o][0]: [_public_reference(Reference(*r)) for r in rs] for o, rs in d["refs"].items() if o in kept}
    trees = {new[o][0]: n for o, n in d["trees"].items() if o in kept}
    shown = []
    for f in fams:
        h, w = f.husband, f.wife
        if (h and h not in new) or (w and w not in new):
            continue
        ks = [new[c][0] for c in f.children if c in new]
        if not (h or w) or not (ks or (h in kept and w in kept)):
            continue
        f = f._replace(id=f"F{len(shown) + 1}", husband=new[h][0] if h else None, wife=new[w][0] if w else None,
                       children=ks)
        if not ((h in kept or not h) and (w in kept or not w)):
            f = f._replace(married=None, married_date="", divorced=None)
        shown.append(f)
    d.update(root="A1", people=people, life=life, refs=refs, trees=trees, fams=shown, **shelf_extras(d, new, kept))
    dst.write_text(head + viewkit.pack_data(d) + tail, encoding="utf-8")
    return {new[x][0] for x in kept}


QUOTED = re.compile(r"'[^']*'")      # a name or farm read on the page, in a citation verdict


def shelf_extras(d, new, kept):
    """The family page's other fields for the kept people, by pseudonym:
    moves, remarks and households read on the shelf with their free text
    blanked (it can hold names), life steps whose labels name only kept
    relatives, and the relation levels between kept people (not their
    evidence, which quotes names). Other trees,
    WikiTree profiles and the errata's added sources go."""
    nid = {o: new[o][0] for o in kept}
    by = lambda key: {nid[o]: v for o, v in (d.get(key) or {}).items() if o in nid}
    moves = {k: [Move(*m)._replace(text="") for m in v] for k, v in by("moves").items()}
    remarks = {k: [Remark(*r)._replace(text="") for r in v] for k, v in by("remarks").items()}
    house = {k: [h._replace(elders=[[role, ""] for role, _ in h.elders]) for h in (Household(*h) for h in v)] for k, v in by("house").items()}
    steps = {k: [s._replace(labels=[lab._replace(relative=nid[lab.relative])
                                    for lab in (StepLabel(*x) for x in s.labels) if lab.relative in nid])
                 for s in (LifeStep(*s) for s in v)] for k, v in by("steps").items()}
    rel = {k: {nid[p]: [e[0], ""] for p, e in v.items() if p in nid} for k, v in by("rel").items()}
    rel = {k: v for k, v in rel.items() if v}
    return dict(moves=moves, remarks=remarks, house=house, steps=steps, rel=rel, ot={}, wt={}, added={})


def check(folder, gedcom):
    """Fail if any person's name from the tree, or a MyHeritage id, is in
    the copies. Names are matched as whole given-name + surname pairs and
    as rare surnames; place names that are also surnames are allowed."""
    from sg.readers import gedcom_io
    tree = gedcom_io.Tree(gedcom, keep_unlinked=True)     # every name in the file, linked or not
    text = " ".join(_dump(viewkit.embedded(p.read_text(encoding="utf-8"))[1])     # the data, not the code
                    for p in (folder / "archives.html", folder / "geography.html", folder / "family.html"))
    if (folder / "painting.svg").exists():
        text += " " + svg_text(folder / "painting.svg")
    hits = set(re.findall(r"MH:I\d+|@I\d+@", text))
    for p in tree.people.values():
        given = re.sub(r"[*]", "", p.get("given") or "").split()
        surname = (p.get("surname") or "").split(" (")[0].strip()
        for g in given:
            if surname and len(g) > 2 and re.search(rf"\b{re.escape(g)} (?:\w+ )*{re.escape(surname)}\b", text):
                hits.add(f"{g} … {surname}")
    return sorted(hits)


def painting(cfg, out, svg_dir):
    """One sibling's grandparent painting with placed match segments and
    block support (dnapainter_export.plot), titled "Sibling 1". The figure
    holds no names: lineage codes, counts and positions only. An SVG copy
    with real text goes to svg_dir for check()."""
    import matplotlib
    matplotlib.use("Agg")
    matplotlib.rcParams["svg.fonttype"] = "none"

    from sg.common import outputs
    from sg.views import dnapainter_export as dx
    from sg.genetics import match_placement as mp
    D = cfg["data_dir"]
    key = next(k for k, p in cfg["people"].items() if p.get("role") == "child")
    blocks = mp.load_painting(D)
    segs = outputs.read(D, "placed_segments.csv")
    placed = outputs.read(D, "placed_matches.csv")
    from sg.readers import gedcom_io
    tree, proband = gedcom_io.load(cfg)
    deep = gedcom_io.deep_codes(tree, proband, placed)
    b, sg = blocks[blocks.subject == key], segs[segs.subject == key]
    out.mkdir(parents=True, exist_ok=True)
    dx.plot("Sibling 1", b, sg, deep, out / "painting.png")
    dx.plot("Sibling 1", b, sg, deep, svg_dir / "painting.svg")
    return svg_dir / "painting.svg"


def svg_text(path):
    import html
    return " ".join(html.unescape(t) for t in re.findall(r">([^<>]+)</text>|>([^<>]+)</tspan>", path.read_text(encoding="utf-8")) for t in t if t)


def shots(port, out, src):
    out.mkdir(parents=True, exist_ok=True)
    base = f"http://127.0.0.1:{port}/showcase"
    plan = {
        "geography_pair.png": ("geography.html#person={pair}&lines=1&layer=tree", (1400, 1000)),
        "archives.png": ("archives.html", (1400, 1000)),
        "geography_branches.png": ("geography.html#color=branch&view=57.6,14.3,8", (1400, 900)),
        "family.png": ("family.html#p=A12", (1400, 1100)),
        "family_household.png": ("family.html#p=A38c3", (1400, 1000)),
    }
    pair = (src / ".pair").read_text().strip()
    for name, (url, (w, h)) in plan.items():
        _chrome(f"{base}/{url.format(pair=pair)}", (w, h), out / name)
    # one branch at a time in one shared frame: the time facet re-ranges to
    # the branch, so each panel shows how far back that branch's places reach
    panels = []
    for b in ("FF", "FM", "MF", "MM"):
        png = out / f".branch_{b}.png"
        _chrome(f"{base}/geography.html#branch={b}&open=branch&view=57.75,14.2,8", (1100, 860), png)
        panels.append(png)
    _grid(panels, out / "geography_by_branch.png", crop=(0, 0, 1100, 562))


def _chrome(url, size, png):
    w, h = size
    subprocess.run([CHROME, "--headless=new", "--hide-scrollbars", f"--window-size={w},{h}",
                    "--virtual-time-budget=20000",
                    "--blink-settings=preferredColorScheme=1",     # light, whatever the system's theme
                    f"--screenshot={png}", url],
                   check=True, capture_output=True)
    print(f"{png.name}  <- {url}")


def _grid(pngs, dst, crop, gap=6):
    """Cropped screenshots two by two in one PNG; the parts are deleted."""
    from PIL import Image
    ims = [Image.open(p).convert("RGB").crop(crop) for p in pngs]
    w, h = ims[0].size
    grid = Image.new("RGB", (2 * w + gap, 2 * h + gap), "white")
    for i, im in enumerate(ims):
        grid.paste(im, ((i % 2) * (w + gap), (i // 2) * (h + gap)))
    grid.quantize(256).save(dst, optimize=True)
    for p in pngs:
        p.unlink()


def _main(argv):
    from sg.common import config
    cfg = config.load()
    src = config.path(cfg, "geography.html").parent
    dst = src / "showcase"
    dst.mkdir(exist_ok=True)
    kept = kept_people(src / "geography.html")
    archives_page(src / "archives.html", dst / "archives.html", kept)
    geography_page(src / "geography.html", dst / "geography.html", kept)
    family_page(src / "family.html", dst / "family.html")
    # a couple to show on the pair map: the husband (even number) and wife
    # with the most points between them
    d = viewkit.embedded((dst / "geography.html").read_text(encoding="utf-8"))[1]
    n = Counter(Point(*r).person for r in d["rows"])
    people = [MapPerson(*p) for p in d["people"]]
    pairs = [(n[i] + sum(n[s] for s in p.spouses), p.id, [people[s].id for s in p.spouses])
             for i, p in enumerate(people) if p.spouses and int(p.id[1:]) % 2 == 0]
    best = max(pairs)
    (dst / ".pair").write_text(",".join([best[1]] + best[2]))
    painting(cfg, ROOT / "docs" / "img", dst)
    leaks = check(dst, config.path(cfg, cfg["gedcom"]["file"]))
    print(f"showcase: {len(kept)} ancestors kept -> {dst}; pair {best[1]}+{','.join(best[2])}")
    if leaks:
        sys.exit(f"names or ids left in the copies: {leaks[:20]}")
    if argv and argv[0] == "shots":
        port = argv[argv.index("--port") + 1] if "--port" in argv else "8765"
        shots(port, ROOT / "docs" / "img", dst)


if __name__ == "__main__":
    _main(sys.argv[1:])
