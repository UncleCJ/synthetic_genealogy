"""
Every Swedish parish name, so that a place string can name a parish the
family's own citations never mention.

`gazetteer/parish_names.tsv` holds every socken (Q1523821) and församling
(Q615980) item on Wikidata in Sweden: label, aliases, archive code
(P5324), county, coordinates, successors (P1366) and predecessors (P1365).
Public data (CC0), built once with `python3 parish_names.py build` and
committed.

`Names` indexes the folded forms a parish is written in (label without its
kind or genitive s, aliases, a town's congregation without the town,
abbreviations such as "Ö. Eneby"). A name gives candidates, each a parish
group (a socken and the församlingar it became); `candidates(name,
counties)` narrows them by a county written in the same string. Forms and
rules: docs/records.md, "Parishes, congregations and towns".

Sketch status: unvalidated beyond two family trees. The county is today's
(Wikidata's P131 has no dates), so a parish that moved county is narrowed
wrongly.
"""
import csv
import difflib
import json
import re
import sys
import unicodedata
import urllib.parse
import urllib.request
from collections import defaultdict
from pathlib import Path

from sg.records import gazetteer

PATH = gazetteer.ROOT / "parish_names.tsv"
KOMMUNER = gazetteer.ROOT / "kommuner.txt"
SPARQL = "https://query.wikidata.org/sparql"
UA = "synthetic-genealogy/0.1 (https://github.com/UncleCJ/synthetic_genealogy)"
COLUMNS = ["qid", "kind", "label", "aliases", "archive", "county", "lat", "lon",
           "succ", "pred"]

# What follows a parish's own name in its label or in a place string.
KIND = re.compile(r"\s+(?:lands- och stadsförsamling|(?:stads|lands|domkyrko|kyrko|slotts|amiralitets)?"
                  r"(?:församling|förs\.?)|socken|sn\.?|kyrka|kyrkobokföringsdistrikt|distrikt|"
                  r"stads?f(?:[öo]rs\w*)?\.?|landsf\.?|fs\.?|f[öo]rsamling)$", re.I)
# A label whose parish is a town's own ("Ystads stadsförsamling",
# "Linköpings domkyrkoförsamling"): the town's name alone does not name it.
TOWN_KIND = re.compile(r"\s+(?:lands- och stadsförsamling|stadsförsamling|domkyrkoförsamling)$", re.I)
# A congregation named after its town: "Norrköpings Östra Eneby",
# "Ystads Sankta Maria", "Sigtuna Sankt Olof och Sankt Per" is not one
# (no genitive), nor "Västra Eneby" (a direction, not a town).
TOWN_PREFIX = re.compile(r"^(?P<town>[A-ZÅÄÖ][\wåäöé\-]+?s)\s+(?P<rest>[A-ZÅÄÖ].+)$")
NOT_TOWN = {"norras", "södras", "östras", "västras", "storas", "lillas", "sankt", "sankta"}
# Written regions -> today's counties (Wikidata's P131 is today's), folded,
# without "län" and a final s. Historical counties map to their successors,
# provinces to the counties they lie in; a country is no constraint.
_C = lambda *xs: set(xs)
REGION_COUNTIES = {
    "malmöhu": _C("skåne"), "kristianstad": _C("skåne"), "skåne": _C("skåne"),
    "älvsborg": _C("västra götaland"), "skaraborg": _C("västra götaland"),
    "göteborg och bohu": _C("västra götaland"), "västra götaland": _C("västra götaland"),
    "kopparberg": _C("dalarna"), "dalarna": _C("dalarna"),
    "stockholm": _C("stockholm"), "stockholms stad": _C("stockholm"), "uppsala": _C("uppsala"),
    "södermanland": _C("södermanland", "stockholm"), "östergötland": _C("östergötland"),
    "jönköping": _C("jönköping"), "kronoberg": _C("kronoberg"), "kalmar": _C("kalmar"),
    "gotland": _C("gotland"), "blekinge": _C("blekinge"), "halland": _C("halland", "västra götaland"),
    "värmland": _C("värmland"), "örebro": _C("örebro"), "västmanland": _C("västmanland", "örebro"),
    "gävleborg": _C("gävleborg"), "västernorrland": _C("västernorrland"), "jämtland": _C("jämtland"),
    "västerbotten": _C("västerbotten"), "norrbotten": _C("norrbotten"),
    # provinces
    "småland": _C("jönköping", "kronoberg", "kalmar"), "öland": _C("kalmar"),
    "västergötland": _C("västra götaland", "jönköping", "halland"), "bohuslän": _C("västra götaland"),
    "dalsland": _C("västra götaland"), "uppland": _C("uppsala", "stockholm", "västmanland"),
    "närke": _C("örebro"), "gästrikland": _C("gävleborg"), "hälsingland": _C("gävleborg", "jämtland"),
    "härjedalen": _C("jämtland"), "medelpad": _C("västernorrland"),
    "ångermanland": _C("västernorrland", "västerbotten"), "lappland": _C("norrbotten", "västerbotten"),
}


_REGION_ASCII = {}


def counties_of(region):
    """Today's counties a written region stands for, folded; empty for a
    country or a name not known as a region."""
    k = gazetteer.fold(re.sub(r"\s+län$", "", (region or "").strip(" ."), flags=re.I)).rstrip("s")
    k = re.sub(r"\s+county$", "", k)
    k = re.sub(r"\s+(?:och\s+)?", " ", k)          # "Göteborg Bohus", "Göteborgs och Bohus"
    out = _REGION_ASCII.get(ascii(k).replace(" och ", " "), set())
    short = "" if out else gazetteer.region_abbrev(region)     # "Älvsb. l.", "Krist."
    return counties_of(short) if short and short != region else out


def _fill_regions():
    for k, v in REGION_COUNTIES.items():
        _REGION_ASCII[ascii(gazetteer.fold(k)).replace(" och ", " ")] = {gazetteer.fold(x) for x in v}
    _REGION_ASCII["goteborg bohu"] = _REGION_ASCII[ascii(gazetteer.fold("göteborg och bohu")).replace(" och ", " ")]


def _county_key(c):
    return gazetteer.fold(re.sub(r"\s+län$", "", c or "")).rstrip("s")


# Över in old spelling or short, in front of a name written with it as one
# word (Överselö, Överenhörna, Övergran).
OVER = re.compile(r"^(?:Öfver|Öfre|Övre|Öfv\.|Öv\.)\s*(?P<rest>\S.*)$")
JOINED = {"över"}
# Written short in front of a name: with a dot, or a capital direction
# alone ("N Unnaryd"). "St." is Stora or Sankt/Sankta, whichever exists.
ABBREV = {"n": ("norra",), "s": ("södra",), "ö": ("östra", "över"), "o": ("östra",), "v": ("västra",),
          "w": ("västra",), "st": ("stora", "sankt", "sankta"), "l": ("lilla",)}


def ascii(key):
    """A folded key without diacritics, for names whose å/ä/ö were lost."""
    return unicodedata.normalize("NFKD", key).encode("ascii", "ignore").decode()


degenitive = gazetteer.degenitive


def bare(name):
    """'Barkeryds socken' -> 'Barkeryds'; 'Källeryds församling (F)' -> 'Källeryds'."""
    return KIND.sub("", gazetteer.drop_county_code(name or "").strip()).strip()


def forms(name):
    """The folded keys a written parish name is looked up by."""
    b = bare(name)
    b = re.sub(r"\bS:ta\b", "Sankta", re.sub(r"\bS:t\b", "Sankt", b))
    m = OVER.match(b)                   # "Öfver Enhörna", "Öfreselö", "Öfv. Gran": Över-, written together
    if m:
        b = "Över" + m["rest"].replace(" ", "").lower()
    out = {gazetteer.fold(b), gazetteer.fold(degenitive(b))}
    m = re.match(r"^(?P<abbr>[A-Za-zÅÄÖåäö]{1,2})(?P<dot>\.)?\s+(?P<rest>\S.*)$", b)
    if m and m["abbr"].lower() in ABBREV and (m["dot"] or (len(m["abbr"]) == 1 and m["abbr"] in "NSÖOVW")):
        for word in ABBREV[m["abbr"].lower()]:
            full = f"{word}{m['rest'].lower()}" if word in JOINED else f"{word} {m['rest']}"
            out |= {gazetteer.fold(full), gazetteer.fold(degenitive(full))}
    return {k for k in out if k}


# -- building the list ----------------------------------------------------

QUERY_NAMES = """
SELECT ?p ?t ?label (GROUP_CONCAT(DISTINCT ?alias; SEPARATOR="|") AS ?aliases)
       (SAMPLE(?code) AS ?archive) (SAMPLE(?coord) AS ?coords)
WHERE {
  VALUES ?t { wd:Q1523821 wd:Q615980 }
  ?p wdt:P31 ?t ; wdt:P17 wd:Q34 ; rdfs:label ?label . FILTER(LANG(?label) = "sv")
  OPTIONAL { ?p skos:altLabel ?alias . FILTER(LANG(?alias) = "sv") }
  OPTIONAL { ?p wdt:P5324 ?code }
  OPTIONAL { ?p wdt:P625 ?coord }
} GROUP BY ?p ?t ?label
"""
QUERY_LINKS = """
SELECT ?p (GROUP_CONCAT(DISTINCT STRAFTER(STR(?s),"entity/"); SEPARATOR="|") AS ?succ)
       (GROUP_CONCAT(DISTINCT STRAFTER(STR(?r),"entity/"); SEPARATOR="|") AS ?pred)
       (SAMPLE(?lanLabel) AS ?lan)
WHERE {
  VALUES ?t { wd:Q1523821 wd:Q615980 }
  ?p wdt:P31 ?t ; wdt:P17 wd:Q34 .
  OPTIONAL { ?p wdt:P1366 ?s }
  OPTIONAL { ?p wdt:P1365 ?r }
  OPTIONAL { ?p wdt:P131+ ?l . ?l wdt:P31 wd:Q200547 . ?l rdfs:label ?lanLabel .
             FILTER(LANG(?lanLabel)="sv") }
} GROUP BY ?p
"""


QUERY_KOMMUNER = """
SELECT DISTINCT ?label WHERE { ?k wdt:P31 wd:Q127448 ; rdfs:label ?label . FILTER(LANG(?label)="sv") }
"""


def _sparql(query, endpoint=SPARQL):
    url = endpoint + "?" + urllib.parse.urlencode(dict(query=query))
    req = urllib.request.Request(url, headers={"User-Agent": UA,
                                               "Accept": "application/sparql-results+json"})
    rows = json.load(urllib.request.urlopen(req, timeout=300))["results"]["bindings"]
    return [{k: v["value"] for k, v in r.items()} for r in rows]


def build(path=PATH, names=None, links=None, kommuner=None):
    """Fetch (or take) the query results and write the parish list and the
    kommun names (kommuner.txt beside it)."""
    kommuner = kommuner if kommuner is not None else [r["label"] for r in _sparql(QUERY_KOMMUNER)]
    Path(path).with_name(KOMMUNER.name).write_text("\n".join(sorted(set(kommuner))) + "\n",
                                                   encoding="utf-8")
    names = names if names is not None else _sparql(QUERY_NAMES)
    links = links if links is not None else _sparql(QUERY_LINKS)
    qid = lambda u: u.rsplit("/", 1)[-1]
    link = {qid(r["p"]): r for r in links}
    out = []
    for r in names:
        q = qid(r["p"])
        lk = link.get(q, {})
        lat = lon = ""
        m = re.match(r"Point\(([-\d.]+) ([-\d.]+)\)", r.get("coords", ""))
        if m:
            lon, lat = m[1], m[2]
        out.append(dict(qid=q, kind="socken" if r["t"].endswith("Q1523821") else "församling",
                        label=r["label"], aliases=r.get("aliases", ""), archive=r.get("archive", ""),
                        county=lk.get("lan", ""), lat=lat, lon=lon,
                        succ=lk.get("succ", ""), pred=lk.get("pred", "")))
    out.sort(key=lambda d: (d["label"], d["qid"]))
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, COLUMNS, delimiter="\t", lineterminator="\n")
        w.writeheader()
        w.writerows(out)
    return out


# -- the index -------------------------------------------------------------

_fill_regions()


def _kommun_keys(kommuner):
    """Modern kommun names, folded: "Aneby kommun" -> aneby, "Region Gotland" -> gotland."""
    return {gazetteer.fold(degenitive(re.sub(r"^Region\s+|\s+kommun$", "", k.strip()))) for k in kommuner if k.strip()}


_KOMMUNER = None


def is_kommun(name):
    """Whether a name is a modern kommun's (a county's name may be a town's
    too: Uppsala, Kalmar; Älvsborg is not one)."""
    global _KOMMUNER
    if _KOMMUNER is None:
        _KOMMUNER = _kommun_keys(KOMMUNER.read_text(encoding="utf-8").split("\n") if KOMMUNER.exists() else [])
    return bool(_kommun_keys([name or ""]) & _KOMMUNER)               # "Osby kommun" too


class Names:
    def __init__(self, rows=None, path=PATH, kommuner=None):
        if kommuner is None:
            k = Path(path).with_name(KOMMUNER.name)
            kommuner = k.read_text(encoding="utf-8").split("\n") if k.exists() else []
        self.kommuner = _kommun_keys(kommuner)
        if rows is None:
            rows = []
            if Path(path).exists():
                with open(path, encoding="utf-8") as f:
                    rows = list(csv.DictReader(f, delimiter="\t"))
        self.items = {r["qid"]: r for r in rows}
        # parish groups: a socken with the församlingar it became, and back
        parent = {q: q for q in self.items}

        def find(q):
            while parent[q] != q:
                parent[q] = parent[parent[q]]
                q = parent[q]
            return q
        for q, r in self.items.items():
            for o in (r.get("succ", "") + "|" + r.get("pred", "")).split("|"):
                if o in self.items and self._same_parish(r, self.items[o]):
                    parent[find(q)] = find(o)
        self.group = {q: find(q) for q in self.items}
        self.index = defaultdict(set)          # folded form -> qids
        self.town = {}                         # qid -> folded town its name starts with
        self.town_names = set()                # folded towns with a congregation of their own
        for q, r in self.items.items():
            names = [r["label"]] + [a for a in r.get("aliases", "").split("|") if a]
            for n in names:
                for k in forms(n):
                    self.index[k].add(q)
                if TOWN_KIND.search(n):
                    self.town_names |= forms(n)
                m = TOWN_PREFIX.match(bare(n))
                first = bare(n).split(" ", 1)
                if len(first) == 2 and first[0] not in ("Norra", "Södra", "Östra", "Västra", "Stora", "Lilla") \
                        and gazetteer.fold(first[0]) in self.kommuner and first[1][:1].isupper():
                    # "Malmö Caroli", "Lund Sankt Peters kloster": a town without the genitive
                    self.town[q] = gazetteer.fold(first[0])
                    self.town_names.add(self.town[q])
                    for k in forms(first[1]):
                        self.index[k].add(q)
                if m and m["town"].lower() not in NOT_TOWN:
                    self.town[q] = gazetteer.fold(degenitive(m["town"]))
                    self.town_names.add(self.town[q])
                    for k in forms(m["rest"]):
                        self.index[k].add(q)

    @staticmethod
    def _same_parish(a, b):
        """A socken and the församling it became share a name (one may carry
        its town); a merger into a differently named parish is not the
        same parish."""
        def keys(r):
            b = bare(r["label"])
            m = TOWN_PREFIX.match(b)
            out = {gazetteer.fold(degenitive(b))}
            if m and m["town"].lower() not in NOT_TOWN:
                out.add(gazetteer.fold(degenitive(m["rest"])))
            return out
        return bool(keys(a) & keys(b))

    def candidates(self, name, counties=(), towns=()):
        """Parish groups a written name may mean: {group qid: [qids]},
        narrowed by the counties written beside it (strictly: a namesake in
        another county is no candidate) and by towns (when that leaves any). A name a town's congregation shares without its town ("Östra
        Eneby" for "Norrköpings Östra Eneby") counts as one with it."""
        if self.is_town(name):
            return {}
        qs = set()
        for k in forms(name):
            qs |= self.index.get(k, set())
        if not qs:                     # letters lost: "Granna", "Brakne-Hoby"
            for k in forms(name):
                qs |= self.ascii_index.get(ascii(k), set())
        groups = defaultdict(list)
        for q in qs:
            groups[self.group[q]].append(q)
        allowed = set().union(*(counties_of(c) for c in counties)) if counties else set()
        if allowed:                   # a county written beside it rules others out
            keep = {g: v for g, v in groups.items()
                    if any(_county_key(self.items[q]["county"]) in allowed for q in v)}
            if not keep:              # only items without a county on Wikidata left
                keep = {g: v for g, v in groups.items() if not any(self.items[q]["county"] for q in v)}
            groups = keep
        if len(groups) > 1 and re.search(r"\bstads?f", name or "", re.I):    # "Karlskrona Stadsf."
            keep = {g: v for g, v in groups.items()
                    if any(TOWN_KIND.search(n) for q in v
                           for n in [self.items[q]["label"]] + self.items[q].get("aliases", "").split("|"))}
            groups = keep or groups
        if len(groups) > 1 and towns:
            ts = {gazetteer.fold(degenitive(t)) for t in towns}
            keep = {g: v for g, v in groups.items() if any(self.town.get(q) in ts for q in v)}
            groups = keep or groups
        return dict(groups)

    def _keys(self):
        """(group, bare name without genitive) for every label and alias."""
        if not hasattr(self, "_names"):
            self._names = []
            for q, r in self.items.items():
                for n in [r["label"]] + [a for a in r.get("aliases", "").split("|") if a]:
                    b = degenitive(bare(n))
                    m = TOWN_PREFIX.match(b)
                    for x in {b} | ({degenitive(m["rest"])} if m and m["town"].lower() not in NOT_TOWN else set()):
                        self._names.append((self.group[q], x))
        return self._names

    def loose(self, name):
        """Parish groups whose name differs from a written one only in old
        spelling (Jerfsö/Järvsö, Skepsås/Skeppsås, Sexdräga/Sexdrega):
        gazetteer.old_spelling. For a last resort; a unique hit
        only means something."""
        key = gazetteer.old_spelling
        if not hasattr(self, "_loose"):
            self._loose = defaultdict(set)
            for k, qs in self.index.items():
                self._loose[key(k)] |= {self.group[q] for q in qs}
        ks = {key(degenitive(bare(name)))} | {key(x) for x in forms(name)}     # "Ö Sönnarslöf"
        return set().union(*(self._loose.get(k, set()) for k in ks if len(k) >= 4))

    def prefixed(self, name):
        """Parish groups a short form may stand for ("Sexdr." -> Sexdrega,
        "Masth Fs" -> Masthugg): names that begin with its letters, at
        least four, cut with a dot or followed by the parish's kind."""
        b = bare(name).strip()
        kind = b != gazetteer.drop_county_code(name or "").strip()
        if not (b.endswith(".") or kind) or " " in b:
            return set()
        k = gazetteer.fold(b)
        if len(k) < 4:
            return set()
        return {g for g, n in self._keys() if gazetteer.fold(n).startswith(k)}

    @property
    def ascii_index(self):
        if not hasattr(self, "_ascii"):
            self._ascii = defaultdict(set)
            for k, qs in self.index.items():
                self._ascii[ascii(k)] |= qs
        return self._ascii

    def is_town(self, name):
        """A town's name written alone ("Ystad", "Norrköping"): the town,
        not one of its congregations. Written as a parish ("Ystads
        stadsförsamling") it is not."""
        n = gazetteer.drop_county_code(name or "").strip()
        if KIND.search(n):
            return False
        if not hasattr(self, "_town_ascii"):
            self._town_ascii = {ascii(t) for t in self.town_names}
        return bool(forms(n) & self.town_names) or bool({ascii(k) for k in forms(n)} & self._town_ascii)

    def is_kommun(self, name):
        """A modern kommun's name ("Aneby", "Tranås kommun")."""
        n = re.sub(r"\s+kommun$", "", (name or "").strip(), flags=re.I)
        return bool({gazetteer.fold(n), gazetteer.fold(degenitive(n))} & self.kommuner)

    def _base_label(self, group):
        qs = self.members(group)
        qs.sort(key=lambda q: (self.items[q]["kind"] != "församling", self.items[q]["label"]))
        return degenitive(bare(self.items[qs[0]]["label"])) if qs else ""

    def label(self, group):
        """A readable name for a parish group, unique in the list: its
        församling's name without its kind or genitive ("Gärdhem"), else
        its socken's; with the county when another parish has the same
        name ("Skog (Gävleborgs län)")."""
        if not hasattr(self, "_labels"):
            base = {g: self._base_label(g) for g in set(self.group.values())}
            count = defaultdict(int)
            for b in base.values():
                count[b] += 1
            self._labels = {}
            for g, b in base.items():
                county = next((self.items[q]["county"] for q in self.members(g) if self.items[q]["county"]), "")
                self._labels[g] = f"{b} ({county})" if count[b] > 1 and county else b
            self._by_label = {}
            for g, lab in self._labels.items():
                self._by_label.setdefault(lab, set()).add(g)
        return self._labels.get(group, "")

    def by_label(self, label):
        """The parish group a label from `label` names, or None."""
        self.label(next(iter(self.group.values()), None))
        gs = self._by_label.get(label, set())
        return next(iter(gs)) if len(gs) == 1 else None

    def coords(self, name):
        """(lat, lon, "parish", source) for a parish name that names one
        parish group, from its församling's point (else its socken's)."""
        g = self.by_label(name)
        if g is None:
            groups = self.candidates(name)
            if len(groups) != 1:
                return None
            g = next(iter(groups))
        qs = sorted(self.members(g),
                    key=lambda q: self.items[q]["kind"] != "församling")
        q = next((q for q in qs if self.items[q].get("lat")), None)
        return (float(self.items[q]["lat"]), float(self.items[q]["lon"]), "parish",
                "wikidata parish list") if q else None

    def members(self, group):
        if not hasattr(self, "_members"):
            self._members = defaultdict(list)
            for q, g in self.group.items():
                self._members[g].append(q)
        return list(self._members.get(group, []))

    def towns(self):
        """Folded names of towns that have congregations of their own."""
        return set(self.town_names)


_DEFAULT = None


def load():
    global _DEFAULT
    if _DEFAULT is None:
        _DEFAULT = Names()
    return _DEFAULT


# -- Finland ---------------------------------------------------------------
# A Finnish parish (pitäjä) was a municipality too, and Wikidata keeps the
# parishes as the municipalities, current (Q856076) and former (Q17468533),
# their old names as aliases (Kuolajärvi is Salla); the church's parish
# items (seurakunta) have no coordinates.

PATH_FI = gazetteer.ROOT / "parish_names_fi.tsv"
COLUMNS_FI = ["qid", "kind", "label", "label_sv", "aliases", "lat", "lon", "succ"]
QUERY_FI = """
PREFIX wd: <http://www.wikidata.org/entity/>
PREFIX wdt: <http://www.wikidata.org/prop/direct/>
PREFIX rdfs: <http://www.w3.org/2000/01/rdf-schema#>
PREFIX skos: <http://www.w3.org/2004/02/skos/core#>
SELECT ?p ?t (SAMPLE(?fi) AS ?lfi) (SAMPLE(?sv) AS ?lsv)
       (GROUP_CONCAT(DISTINCT ?alias; SEPARATOR="|") AS ?aliases) (SAMPLE(?coord) AS ?coords)
       (GROUP_CONCAT(DISTINCT STRAFTER(STR(?s),"entity/"); SEPARATOR="|") AS ?succ)
WHERE {
  VALUES ?t { wd:Q856076 wd:Q17468533 }
  ?p wdt:P31 ?t .
  OPTIONAL { ?p rdfs:label ?fi FILTER(LANG(?fi) = "fi") }
  OPTIONAL { ?p rdfs:label ?sv FILTER(LANG(?sv) = "sv") }
  OPTIONAL { ?p skos:altLabel ?alias FILTER(LANG(?alias) IN ("fi", "sv")) }
  OPTIONAL { ?p wdt:P625 ?coord }
  OPTIONAL { ?p wdt:P1366 ?s }
} GROUP BY ?p ?t
"""
# What follows a Finnish name in an alias or a place string: "Sallan kunta",
# "Kemin maalaiskunta" (the rural parish around the town keeps it), "Enare kommun".
KIND_FI = re.compile(r"\s+(?:kunta|kaupunki|pitäjä|seurakunta|kommun|socken|församling|stad)$", re.I)


def build_fi(path=PATH_FI, rows=None, endpoint=SPARQL):
    """Fetch (or take) the Finnish municipalities and write the list.
    WDQS rate-limits at times; the QLever mirror answers the same query
    (endpoint=https://qlever.cs.uni-freiburg.de/api/wikidata)."""
    rows = rows if rows is not None else _sparql(QUERY_FI, endpoint)
    qid = lambda u: u.rsplit("/", 1)[-1]
    out = []
    for r in rows:
        m = re.match(r"Point\(([-\d.]+) ([-\d.]+)\)", r.get("coords", ""), re.I)
        out.append(dict(qid=qid(r["p"]), kind="kunta" if r["t"].endswith("Q856076") else "entinen kunta",
                        label=r.get("lfi") or r.get("lsv", ""), label_sv=r.get("lsv", ""),
                        aliases=r.get("aliases", ""), lat=m[2] if m else "", lon=m[1] if m else "",
                        succ=r.get("succ", "")))
    out.sort(key=lambda d: (d["label"], d["qid"]))
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, COLUMNS_FI, delimiter="\t", lineterminator="\n")
        w.writeheader()
        w.writerows(out)
    return out


class FinnishParishes:
    """Finnish parish names (fold of label, Swedish label, aliases, without
    a kind word) -> rows; a former parish without coordinates takes its
    successor's."""

    def __init__(self, rows=None, path=PATH_FI):
        if rows is None:
            with open(path, encoding="utf-8") as f:
                rows = list(csv.DictReader(f, delimiter="\t"))
        self.items = {r["qid"]: r for r in rows}
        self.index = defaultdict(list)
        for r in rows:
            for n in {r["label"], r["label_sv"], *filter(None, r["aliases"].split("|"))}:
                k = self.key(n)
                if k and r["qid"] not in self.index[k]:
                    self.index[k].append(r["qid"])

    @staticmethod
    def key(name):
        return gazetteer.fold(KIND_FI.sub("", re.sub(r"\s*\(.*?\)", "", name or "").strip()))

    def coords(self, qid, depth=3):
        r = self.items.get(qid)
        if not r:
            return None
        if r["lat"]:
            return float(r["lat"]), float(r["lon"])
        for s in r["succ"].split("|") if depth else ():
            c = self.coords(s, depth - 1)
            if c:
                return c
        return None

    def find(self, name, loose=False):
        """The parish a written name is, with coordinates: a current one
        before a former one of the same name; None when unknown or when two
        of one kind share it. loose: a misspelt name of six letters or more
        is the one name it is a slip from (_one_slip: "Utsijoki", "Juotseno";
        not "Sotkajärvi", a village, for Sonkajärvi)."""
        k = self.key(name)
        if loose and k not in self.index and len(k) >= 6:
            close = [c for c in difflib.get_close_matches(k, self.index, n=5, cutoff=0.8) if _one_slip(k, c)]
            k = close[0] if len(close) == 1 else k
        qs = [q for q in self.index.get(k, []) if self.coords(q)]
        for kind in ("kunta", "entinen kunta"):
            of = [q for q in qs if self.items[q]["kind"] == kind]
            if len(of) == 1:
                return self.items[of[0]]
            if of:
                return None
        return None


def _one_slip(a, b):
    """b is a with one letter dropped or added, or two neighbours swapped
    (not one letter for another: Finnish names differ so)."""
    if len(a) == len(b):
        d = [i for i in range(len(a)) if a[i] != b[i]]
        return len(d) == 2 and d[1] == d[0] + 1 and a[d[0]] == b[d[1]] and a[d[1]] == b[d[0]]
    short, long = sorted((a, b), key=len)
    return len(long) - len(short) == 1 and any(long[:i] + long[i + 1:] == short for i in range(len(long)))


_FI = None


def finnish():
    global _FI
    if _FI is None:
        _FI = FinnishParishes() if PATH_FI.exists() else FinnishParishes(rows=[])
    return _FI


if __name__ == "__main__":
    if sys.argv[1:2] == ["build"]:
        rows = build()
        print(f"wrote {len(rows)} parishes to {PATH}")
    elif sys.argv[1:2] == ["build-fi"]:
        rows = build_fi(endpoint=(sys.argv[2:3] or [SPARQL])[0])
        print(f"wrote {len(rows)} Finnish parishes to {PATH_FI}")
    else:
        n = load()
        for name in sys.argv[1:]:
            for g, qs in n.candidates(name).items():
                print(name, "->", n.label(g), [f"{q} {n.items[q]['label']} ({n.items[q]['county']})" for q in qs])
