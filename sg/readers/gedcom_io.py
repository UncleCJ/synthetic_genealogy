"""
Read a GEDCOM 5.5.1 tree (as exported by Gramps or MyHeritage) into a
pedigree graph, and address people from the donors' point of view.

The tree file stays private in `data/`; `family.toml` names it:

    [gedcom]
    file = "tree.ged"
    proband = "MH:I1"        # xref ("@I0001@") or a FACT value; a donor

A person's lineage code is the path from the proband up to them ("FM" is
the father's mother); codes address paths, not people (concepts.md, "Paths,
not people"). Only biological links (PEDI "birth" or unset) are followed
for genetics; adopted and foster links are kept, flagged, left out of paths.

Unlinked people (islands with no family link to the proband) are dropped
by default: `parse` keeps the connected part holding the proband;
`[gedcom] keep_unlinked = true` keeps everyone.

Sketch status: run on a Gramps 5.1 and a raw MyHeritage export (IDs as RIN,
_MARNM, CONC splits inside UTF-8 characters handled). Dates are kept as
written; `year` is the first four-digit number. Not handled: name variants
beyond the first NAME, sources and citations, places as entities, GEDCOM 7.
"""
import re
import sys
from collections import deque

from sg.common import identity, status, textfix
from sg.common import lineage as lin

LINE = re.compile(r"^\s*(\d+)\s+(@[^@]+@\s+)?(\S+)(?:\s(.*))?$")
YEAR = re.compile(r"\b(\d{4})\b")
BIOLOGICAL = {None, "", "birth"}


def options(cfg):
    """parse/Tree keyword arguments from family.toml's [gedcom] table, and
    the donors' display names (display_names)."""
    g = (cfg or {}).get("gedcom") or {}
    return dict(keep_unlinked=bool(g.get("keep_unlinked", False)), root=g.get("proband"),
                names=display_names(cfg))


def display_names(cfg):
    """{tree key: GEDCOM name} from family.toml people with `display`
    ("Anna /Example/"): the name a donor goes by, where the tree has
    another (a double surname, all given names). Keyed by `mh`, an xref or
    a MyHeritage id, as the person's other keys are."""
    return {p["mh"]: p["display"] for p in (cfg or {}).get("people", {}).values()
            if p.get("display") and p.get("mh")}


def _xref(indi, key):
    """The INDI xref a key names: an xref with or without @, or a FACT/RIN
    value ("MH:I1"), or a bare MyHeritage id ("I1" as "MH:I1")."""
    return next((x for x in (key, f"@{key}@") if x in indi), None) or next(
        (x for x, r in indi.items() for s in r["sub"]
         if s["tag"] in ("FACT", "RIN") and s["value"] in (key, f"MH:{key}")), None)


def _rename(records, names):
    """Put each display name first among the person's NAMEs, the tree's own
    kept after it (as a GEDCOM program shows a second name)."""
    indi = {r["xref"]: r for r in records if r["tag"] == "INDI" and r["xref"]}
    for key, name in (names or {}).items():
        r = indi.get(_xref(indi, key))
        if r is None:
            status.warn(f"gedcom_io: display name for {key}: no such person in the tree", "fix the key in family.toml")
            continue
        r["sub"].insert(0, {"tag": "NAME", "xref": None, "value": name, "sub": []})
    return records


def linked(records, root=None):
    """Keep the people (and families) connected to `root` through any
    family link; root is an xref or a FACT/RIN value such as "MH:I1".
    Without a root, or one not in the tree, the largest connected part is
    kept. Records other than INDI and FAM (sources, notes, media) stay.
    Returns (kept records, xrefs of the dropped people)."""
    indi = {r["xref"]: r for r in records if r["tag"] == "INDI" and r["xref"]}
    fams = [r for r in records if r["tag"] == "FAM"]
    adj = {i: set() for i in indi}
    for f in fams:
        members = [s["value"] for s in f["sub"] if s["tag"] in ("HUSB", "WIFE", "CHIL")
                   and s["value"] in indi]
        for a in members:
            adj[a].update(members)
    seen, parts = set(), []
    for start in indi:
        if start in seen:
            continue
        part, todo = {start}, [start]
        while todo:
            for y in adj[todo.pop()] - part:
                part.add(y)
                todo.append(y)
        seen |= part
        parts.append(part)
    if not parts:
        return records, []
    keep = None
    if root:
        xref = _xref(indi, root)
        if xref:
            keep = next(p for p in parts if xref in p)
        else:
            status.warn(f"gedcom_io: proband {root} not in the tree; keeping its largest connected part",
                        "fix the proband in family.toml")
    keep = keep or max(parts, key=len)

    def kept(r):
        if r["tag"] == "INDI":
            return r["xref"] in keep
        if r["tag"] == "FAM":
            return any(s["value"] in keep for s in r["sub"] if s["tag"] in ("HUSB", "WIFE", "CHIL"))
        return True
    return [r for r in records if kept(r)], sorted(set(indi) - keep)


def parse(path, keep_unlinked=False, root=None, names=None):
    """GEDCOM lines -> list of top-level records, each a nested dict
    {tag, xref, value, sub}. CONT/CONC are folded into the value. People
    not linked to `root` are left out unless keep_unlinked (see `linked`);
    names: display names (display_names) put before the tree's own."""
    records = _rename(_parse(path), names)
    return records if keep_unlinked else linked(records, root)[0]


def _parse(path):
    root = {"tag": None, "xref": None, "value": "", "sub": []}
    stack = [root]
    # MyHeritage splits long values with CONC in the middle of a multi-byte
    # UTF-8 character, so single lines may not decode. Read with
    # surrogateescape, fold, then decode the joined bytes.
    # MyHeritage's raw export also writes bare line breaks inside a value
    # ("Bok: <newline><tab>LandSwedenBokDand" then "4 CONC eryd AIIa1"): a
    # line without a level number, or with a level deeper than one below
    # the current node, continues the value written last.
    last = root
    with open(path, encoding="utf-8-sig", errors="surrogateescape") as f:
        for raw in f:
            line = raw.rstrip("\r\n")
            m = LINE.match(line)
            if not m or int(m[1]) > len(stack) - 1:
                if line.strip() and last is not root:
                    last["value"] += "\n" + line
                continue
            level, xref, tag, value = int(m[1]), (m[2] or "").strip() or None, m[3], m[4] or ""
            parent = stack[min(level, len(stack) - 1)]
            if tag == "CONC":
                parent["value"] += value
                last = parent
                continue
            if tag == "CONT":
                parent["value"] += "\n" + value
                last = parent
                continue
            node = {"tag": tag, "xref": xref, "value": value, "sub": []}
            stack[level]["sub"].append(node)
            del stack[level + 1:]
            stack.append(node)
            last = node
    # repair å/ä/ö after folding: a CONC can split "Ka" from "¨lleryd"
    todo = list(root["sub"])
    while todo:
        n = todo.pop()
        v = n["value"]
        if any("\udc80" <= ch <= "\udcff" for ch in v):
            v = v.encode("utf-8", "surrogateescape").decode("utf-8", "replace")
        n["value"] = textfix.fix(v)
        todo.extend(n["sub"])
    return root["sub"]


def _first(node, tag):
    return next((s for s in node["sub"] if s["tag"] == tag), None)


def _event(node, tag):
    e = _first(node, tag)
    if e is None:
        return None
    d, p = _first(e, "DATE"), _first(e, "PLAC")
    date = d["value"] if d else ""
    y = YEAR.search(date)
    return {"date": date, "year": int(y[1]) if y else None,
            "place": p["value"] if p else ""}


def _name(node):
    n = _first(node, "NAME")
    if n is None:
        return "", "", ""
    given, _, rest = n["value"].partition("/")
    surname = rest.split("/")[0]
    call = next((w.rstrip("*") for w in given.split() if w.endswith("*")), "")
    return given.replace("*", "").strip(), surname.strip(), call


class Tree:
    def __init__(self, path, keep_unlinked=False, root=None, names=None):
        self.people, self.families, self.alias = {}, {}, {}
        famc_pedi = {}
        records = _rename(_parse(path), names)
        self.unlinked = []           # xrefs of the people left out
        if not keep_unlinked:
            records, self.unlinked = linked(records, root)
        for r in records:
            if r["tag"] == "INDI":
                given, surname, call = _name(r)
                # MyHeritage IDs: Gramps exports carry them as FACT, MyHeritage's own as RIN
                facts = [s["value"] for s in r["sub"] if s["tag"] in ("FACT", "RIN")]
                married = [m["value"] for n in r["sub"] if n["tag"] == "NAME"
                           for m in n["sub"] if m["tag"] == "_MARNM"]
                sex = _first(r, "SEX")
                for s in r["sub"]:          # GEDCOM 5.5.1: PEDI under FAMC
                    pedi = _first(s, "PEDI") if s["tag"] == "FAMC" else None
                    if pedi:
                        famc_pedi[(r["xref"], s["value"])] = pedi["value"].lower()
                self.people[r["xref"]] = dict(
                    id=r["xref"], given=given, surname=surname, call=call,
                    sex=sex["value"] if sex else "U",
                    birth=_event(r, "BIRT"), death=_event(r, "DEAT"),
                    facts=facts, married=married,
                    famc=[s["value"] for s in r["sub"] if s["tag"] == "FAMC"],
                    fams=[s["value"] for s in r["sub"] if s["tag"] == "FAMS"])
                for fct in facts:
                    self.alias.setdefault(fct, r["xref"])
            elif r["tag"] == "FAM":
                kids = []
                for s in r["sub"]:
                    if s["tag"] == "CHIL":
                        pedi = _first(s, "PEDI")   # some exporters put it here
                        kids.append((s["value"], pedi["value"].lower() if pedi else None))
                husb, wife = _first(r, "HUSB"), _first(r, "WIFE")
                self.families[r["xref"]] = dict(
                    id=r["xref"], husb=husb["value"] if husb else None,
                    wife=wife["value"] if wife else None, children=kids,
                    marriage=_event(r, "MARR"))
        self._parents, self._children, self.nonbio = {}, {}, []
        self._born_in = {}           # child -> unions it was born into (biological links)
        for f in self.families.values():
            for c, pedi in f["children"]:
                pedi = pedi or famc_pedi.get((c, f["id"]))
                if pedi in BIOLOGICAL:
                    self._born_in.setdefault(c, []).append(f["id"])
                for par in (f["husb"], f["wife"]):
                    if not par:
                        continue
                    if pedi in BIOLOGICAL:
                        self._parents.setdefault(c, []).append(par)
                        self._children.setdefault(par, []).append(c)
                    else:
                        self.nonbio.append((c, par, pedi))

    # -- lookup ---------------------------------------------------------
    def id(self, ref):
        """xref, "@I1@"-less xref, or a FACT value such as "MH:I1"."""
        if ref in self.people:
            return ref
        if f"@{ref}@" in self.people:
            return f"@{ref}@"
        if ref in self.alias:
            return self.alias[ref]
        raise KeyError(ref)

    def start(self, proband):
        """The id of the person the tree starts from ([gedcom] proband)."""
        if not proband:
            status.fail("family.toml doesn't say whom the tree starts from",
                        'under [gedcom], set proband = "@I1@", an id from the tree')
        return self.id(proband)

    def who(self, i):
        """Name and life years, as a reader wants them: no id."""
        p = self.people[i]
        b, d = ((p[e] or {}).get("year") for e in ("birth", "death"))
        life = " ".join(x for x in (b and f"✻ {b}", d and f"† {d}") if x)
        return f"{p['given']} {p['surname']}{f' ({life})' if life else ''}".replace("  ", " ").strip()

    def label(self, i):
        """who(), and the id to work from: MyHeritage's, else the xref."""
        mh = next((f for f in self.people[i]["facts"] if f.startswith("MH:")), "")
        return f"{self.who(i)} {mh or i}".strip()

    def find(self, pattern):
        rx = re.compile(pattern, re.I)
        return [i for i, p in self.people.items()
                if rx.search(f"{p['given']} {p['surname']}")]

    # -- graph ----------------------------------------------------------
    def parents(self, i):
        return self._parents.get(i, [])

    def children(self, i):
        return self._children.get(i, [])

    def union_parents(self, i):
        """Biological parents with an unrecorded partner of a union standing
        in as "?<union>": the union is the evidence that its children share
        that parent, named or not. Unions of the same couple count once."""
        out = []
        for fid in self._born_in.get(i, []):
            f = self.families[fid]
            for q in (f["husb"], f["wife"]):
                q = q or f"?{fid}"
                if q not in out:
                    out.append(q)
        return out

    def sibship(self, x, y, parent):
        """How x and y, both biological children of parent, are siblings by
        their unions with that parent: "full" (one union, or two of the same
        couple), "half" (unions with different recorded partners) or "open"
        (different unions, a partner unrecorded: at least half, maybe full)."""
        def unions(c):
            return [self.families[u] for u in self._born_in.get(c, [])
                    if parent in (self.families[u]["husb"], self.families[u]["wife"])]
        couple = lambda f: (f["husb"], f["wife"])
        ux, uy = unions(x), unions(y)
        if any(f is g or (None not in couple(f) and couple(f) == couple(g)) for f in ux for g in uy):
            return "full"
        return "open" if any(None in couple(f) for f in ux + uy) else "half"

    def ancestors(self, i, max_depth=12):
        """(person, lineage code) for every biological path upward; a person
        reached by several paths (pedigree collapse) appears once per path."""
        out, q = [], deque([(i, "")])
        while q:
            x, code = q.popleft()
            if len(code) >= max_depth:
                continue
            for par in self.parents(x):
                step = {"M": "F", "F": "M"}.get(self.people[par]["sex"], "?")
                out.append((par, code + step))
                q.append((par, code + step))
        return out

    def descendants(self, i, max_depth=6):
        """(person, generations below i, path of xrefs) by biological links,
        depth first, so each line of descent stays together."""
        out, stack = [], [(i, 0, (i,))]
        while stack:
            x, g, path = stack.pop()
            if x != i:
                out.append((x, g, path))
            if g < max_depth:
                kids = sorted(self.children(x), key=self._born)
                stack.extend((c, g + 1, path + (c,)) for c in reversed(kids))
        return out

    def _born(self, i):
        return (self.people[i]["birth"] or {}).get("year") or 9999

    def lineage(self, proband, person):
        """All lineage codes from proband up to person ('' if the same)."""
        proband, person = self.id(proband), self.id(person)
        if proband == person:
            return [""]
        return [code for x, code in self.ancestors(proband) if x == person]

    def relationship(self, a, b):
        """Closest shared ancestors of a and b: list of (ancestor, code from a,
        generations from b). Spouses of one couple both appear; the `via`
        node of a couple MRCA (lineage codes ending F and M) is the code
        without its last letter."""
        a, b = self.id(a), self.id(b)
        up_a = {}
        for x, code in [(a, "")] + self.ancestors(a):
            up_a.setdefault(x, []).append(code)
        best, out = None, []
        for x, gb in [(b, 0)] + [(x, len(c)) for x, c in self.ancestors(b)]:
            for code in up_a.get(x, []):
                d = len(code) + gb
                if best is None or d < best:
                    best, out = d, []
                if d == best and (x, code, gb) not in out:
                    out.append((x, code, gb))
        return out

    def facts(self, i):
        """The basic facts: name, sex, birth and death (date, place), parents."""
        p = self.people[i]
        ev = lambda e: " ".join(x for x in ((p[e] or {}).get("date", ""), (p[e] or {}).get("place", "")) if x)
        return dict(id=i, name=f"{p['given']} {p['surname']}".strip(), sex=p["sex"],
                    birth=ev("birth"), death=ev("death"),
                    parents=[self.label(q) for q in self.parents(i)])

    def relation(self, a, b, down=0, half=None):
        """How a is related to someone `down` generations below tree person b
        (down=0: b itself), by the closest shared ancestors: dict with
        ancestors, code (from a), up_a, up_b, half, name; None if unrelated.
        Half: one shared ancestor, not a couple (moot on a direct line),
        and its children on the two lines from different unions; open (named
        "at least half") when a partner of those unions is unrecorded.
        When the path goes down from b and b is the shared ancestor, the tree
        cannot say through which partner: a spouse of b who is also a's
        ancestor is assumed (full) unless half=True says otherwise."""
        rel = self.relationship(a, b)
        if not rel:
            return None
        anc = list(dict.fromkeys(x for x, _, _ in rel))
        code, gb = rel[0][1], rel[0][2]
        up_a, up_b = len(code), gb + down
        if down and gb == 0 and len(anc) == 1 and code and half is not True:
            mine = {x for x, c in self.ancestors(self.id(a)) if len(c) == len(code)}
            spouses = {f[k] for f in self.families.values() if anc[0] in (f["husb"], f["wife"])
                       for k in ("husb", "wife")} - {anc[0], None}
            anc += sorted(spouses & mine)
        kind = "full"
        if up_a and up_b and len(anc) == 1 and not (down and gb == 0):
            # one shared ancestor: full siblings below it if its children on the
            # two lines come from one union (the partner unrecorded)
            ca = [x for x, c in [(self.id(a), "")] + self.ancestors(self.id(a)) if c == code[:-1]]
            cb = [x for x, c in [(self.id(b), "")] + self.ancestors(self.id(b))
                  if len(c) == gb - 1 and anc[0] in self.parents(x)]
            kinds = {self.sibship(x, y, anc[0]) for x in ca for y in cb}
            kind = "full" if "full" in kinds else "open" if "open" in kinds else "half"
        elif up_a and up_b and len(anc) < 2:
            kind = "half"
        if half is None or not (up_a and up_b):
            half = kind != "full"
        open_ = half and kind == "open" and up_a and up_b
        # separate routes at this distance (double cousins): one per couple, or per ancestor if half
        paths = len({c[:-1] if not half else c for _, c, _ in rel}) if up_a and up_b else 1
        name = relationship_name(up_a, up_b, half)
        if open_:
            name = "at least " + name
        if paths > 1:
            name = f"{'double' if paths == 2 else f'{paths}x'} {name}"
        return dict(ancestors=anc, code=code, up_a=up_a, up_b=up_b, half=half, open=bool(open_),
                    paths=paths, name=name)


def relationship_name(up_a, up_b, half=False):
    """Plain name of a relationship by generations up to the shared ancestor(s):
    (1, 0) parent/child, (2, 2) 1C, (3, 2) 1C1R, half=True for one shared ancestor."""
    g, r = min(up_a, up_b), abs(up_a - up_b)
    if g == 0:
        direct = {0: "self", 1: "parent/child", 2: "grandparent", 3: "great-grandparent"}
        return direct.get(r, f"{r - 2}x great-grandparent")
    if g == 1:
        base = {0: "sibling", 1: "aunt/uncle", 2: "great-aunt/uncle"}.get(r, f"{r - 2}x great-aunt/uncle")
    else:
        base = f"{g - 1}C" + (f"{r}R" if r else "")
    return ("half " if half else "") + base


_norm = identity.name_key


def load_identities(cfg):
    """Confirmed match -> tree person links from data/notes/assertions.toml:

        [[identity]]
        match = "Erik Example"        # the match's display name at the vendor
        tree = "MH:I42"               # xref or MyHeritage ID
        by = "A. Researcher"          # who confirmed it
        date = 2026-01-31

    Returns {normalised match name: tree ref}. These are assertions (who
    said so, when) and take precedence over the name join."""
    smap = identity.successors_for(cfg["data_dir"].layer("notes")) if "data_dir" in cfg else {}
    return {_norm(x["match"]): identity.repoint(x["tree"], smap) for x in cfg.get("identity", [])}


def kinship(tree, a, b, _memo=None, twins=None):
    """Kinship coefficient over all paths (Malécot), by recursion on the
    parents of whichever of the two is not an ancestor of the other.
    Expected shared autosomal DNA is about 2 * kinship * 6800 cM. Pedigree
    collapse (cousin or uncle-niece marriages) adds up automatically. An
    unrecorded partner counts once per union (Tree.union_parents), so the
    children of one union are full siblings.
    `twins` maps one identical twin to the other: they count as one person."""
    memo = {} if _memo is None else _memo
    anc = {}
    tw = {tree.id(k): tree.id(v) for k, v in (twins or {}).items()}

    def ancestors(x):
        if x not in anc:
            s = set()
            for q in tree.union_parents(x):
                s |= {q, tw.get(q, q)} | ancestors(q)
            anc[x] = s
        return anc[x]

    def phi(x, y):
        if x is None or y is None:
            return 0.0
        x, y = tw.get(x, x), tw.get(y, y)      # identical twins: one genome
        k = (x, y) if x <= y else (y, x)
        if k in memo:
            return memo[k]
        if x == y:
            ps = tree.union_parents(x)
            r = 0.5 * (1 + (phi(ps[0], ps[1]) if len(ps) == 2 else 0.0))
        else:
            if x in ancestors(y):        # expand the descendant
                x, y = y, x
            ps = tree.union_parents(x)
            r = 0.5 * sum(phi(q, y) for q in ps) if ps else 0.0
        memo[k] = r
        return r

    import sys as _sys
    _sys.setrecursionlimit(max(_sys.getrecursionlimit(), 20000))
    return phi(tree.id(a), tree.id(b))


# A match is a person who gave a DNA sample. Consumer autosomal tests began
# in 2007, so a tree person who died before then, or who would have been
# older than MAX_DONOR_AGE by then, cannot be the match of that name.
DNA_TESTS_FROM = 2007
MAX_DONOR_AGE = 95     # a judgement call: older donors are rare, and a
                        # tree often lacks the death of someone born ~1905


def could_be_donor(person, until=None):
    """False when a tree person's dates rule them out as a DNA donor: died
    before DNA_TESTS_FROM, born too early to be alive then (MAX_DONOR_AGE),
    or born after `until` (the export's year, if known). Missing dates
    rule nothing out. A sample taken before death still counts, so a
    death after 2007 is no objection."""
    born = (person.get("birth") or {}).get("year")
    died = (person.get("death") or {}).get("year")
    if died is not None and died < DNA_TESTS_FROM:
        return False
    if born is not None and born < DNA_TESTS_FROM - MAX_DONOR_AGE:
        return False
    if born is not None and until is not None and born > until:
        return False
    return True


def _donors(tree, ids, until):
    """Those of the tree ids whose dates leave them a possible donor."""
    return [i for i in ids if could_be_donor(tree.people[i], until)]


def _variants(person):
    """(whole, part): the names a vendor might show for a tree person.
    Whole is every given name with a surname they carry (married surnames
    too, MyHeritage _MARNM); part drops the middle names, or takes one
    word of a surname made of two ("Anna Berg Lind", whom a vendor may
    show as Anna Lind). A part is the weaker join: see `how`."""
    given, surname = person["given"], person["surname"]
    first = given.split()[0] if given else ""
    surnames = [s for s in (surname, *person.get("married", [])) if s]
    whole = {f"{given} {s}" for s in surnames if given}
    words = {w for s in surnames for w in s.split()}
    return whole, {f"{g} {w}" for w in words for g in (given, first) if g} - whole


def matches_in_tree(tree, proband, placed, identities=None, until=None):
    """Join the tree to placed matches (data/output/placed_matches.csv) by full name.

    Name matching is weak: a hit is a candidate to confirm, not an identity.
    `how` says on what: "confirmed" for an identity, else "full name" when
    every given name and a whole surname match, "short name" when only a
    part did (`_variants`). Tree people whose dates rule them out as
    donors (`could_be_donor`) are not candidates, so a living match is not
    joined to a namesake who died in 1874.
    For each hit: the closest shared ancestors with the proband, the lineage
    code that predicts (the code of the MRCA couple minus its last letter,
    i.e. the `via` node, at grandparent depth), and where the DNA placed it."""
    import pandas as pd
    full, part = {}, {}
    for i, p in tree.people.items():
        whole, rest = _variants(p)
        for index, variants in ((full, whole), (part, rest)):
            for variant in variants:
                index.setdefault(identity.loose_key(variant), []).append(i)
    identities = identities or {}
    rows = []
    for _, m in placed.iterrows():
        key, how = _norm(str(m["match"])), "confirmed"
        if key in identities:              # confirmed: no name guessing
            cands = [tree.id(identities[key])]
        elif len(key.split()) < 2:         # a first name alone is no identity
            continue
        else:
            loose = identity.loose_key(m["match"])
            cands, how = _donors(tree, full.get(loose, []), until), "full name"
            if not cands:
                cands, how = _donors(tree, part.get(loose, []), until), "short name"
        for i in cands:
            rel = tree.relationship(proband, i)
            codes = sorted({c for _, c, _ in rel})
            rows.append(dict(match=m["match"], platform=m.get("platform"), match_key=m.get("match_key"),
                             subject=m.get("subject"), shared_cM=m.get("shared_cM"), how=how,
                             placement=m.get("placement"), pid=i, person=tree.label(i),
                             mrca=" & ".join(tree.label(x) for x, _, _ in rel),
                             tree_side=" ".join(sorted({c[:2] for c in codes if len(c) >= 2})),
                             mrca_code=" ".join(codes)))
    return pd.DataFrame(rows)


ahnentafel = lin.ahnentafel


def load(cfg=None):
    from sg.common import config
    cfg = cfg or config.load()
    g = cfg.get("gedcom") or {}
    if "file" not in g:
        raise KeyError("family.toml has no [gedcom] file")
    return Tree(config.path(cfg, g["file"]), **options(cfg)), g.get("proband")


def proband_id(cfg):
    """The proband's id as the store keys people: MyHeritage's, else the xref."""
    tree, proband = load(cfg)
    x = tree.start(proband)
    return identity.mh_id(tree.people[x]["facts"]) or x


def deep_codes(tree, proband, placed_matches):
    """match_key -> lineage code of the person the shared DNA came through,
    from tree persons named like the match (weak: a name join)."""
    if tree is None:
        return {}
    from sg.common import config
    df = matches_in_tree(tree, proband, placed_matches, load_identities(config.load()))
    out = {}
    for m in df.itertuples():
        codes = [c for c in str(m.mrca_code).split() if c]
        if not codes:
            continue
        # couple MRCA (codes differing in the last letter) -> their child's code
        pre = lin.common_prefix(codes)
        key = placed_matches.loc[placed_matches.match == m.match, "match_key"]
        for k in key.unique():
            out[k] = pre
    return out


def _main(argv):
    tree, proband = load()
    cmd, args = (argv[0], argv[1:]) if argv else ("summary", [])
    if cmd == "summary":
        print(f"{len(tree.people)} people, {len(tree.families)} families, "
              f"{len(tree.nonbio)} non-biological child links, "
              f"{len(tree.unlinked)} unlinked people left out")
        for c, par, pedi in tree.nonbio:
            print(f"  {pedi}: {tree.label(c)} <- {tree.label(par)}")
    elif cmd == "find":
        for i in tree.find(args[0]):
            codes = tree.lineage(proband, i) if proband else []
            print(tree.label(i), " ".join(f"{c} ({ahnentafel(c)})" for c in codes))
    elif cmd == "lineage":
        for c in tree.lineage(proband, args[0]):
            print(c, ahnentafel(c))
    elif cmd == "descendants":
        depth = int(args[1]) if len(args) > 1 else 6
        root = tree.id(args[0])
        print(tree.label(root))
        for x, g, _ in tree.descendants(root, depth):
            print("  " * g + tree.label(x))
    elif cmd == "matches":
        import pandas as pd

        from sg.common import config
        cfg = config.load()
        placed = pd.read_csv(config.path(cfg, "placed_matches.csv"))
        df = matches_in_tree(tree, proband, placed, load_identities(config.load()))
        if df.empty:
            print("no tree person matches a placed match by name")
        else:
            df["agrees"] = [(t and p and p[:2] in t.split()) for t, p in
                            zip(df.tree_side, df.placement.fillna(""))]
            cols = ["match", "platform", "subject", "shared_cM", "placement",
                    "tree_side", "agrees", "mrca_code"]
            print(df.sort_values("shared_cM", ascending=False)[cols].to_string(index=False))
    elif cmd == "rel":
        for x, code, gb in tree.relationship(args[0], args[1]):
            print(f"{tree.label(x)}: {code or 'self'} from {args[0]}, {gb} generations above {args[1]}")
    else:
        sys.exit("usage: gedcom_io.py [summary | find <regex> | lineage <ref> | "
                 "descendants <ref> [depth] | rel <ref> <ref> | matches]")


if __name__ == "__main__":
    _main(sys.argv[1:])
