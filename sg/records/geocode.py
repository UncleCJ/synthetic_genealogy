"""
Coordinates for the gazetteer's places, at whatever precision the sources
allow, each recorded with its level and source:

    level    source                                   rough uncertainty
    farm     TORA, OpenStreetMap dwelling/farm/hamlet ~0.3 km
    village  TORA / OpenStreetMap village             ~1 km
    parent   the place it lies `within`               ~2 km
    parish   the parish's Wikidata coordinates        ~6 km
    town     OpenStreetMap town or city (outside)     ~5 km
    region   county, state or country                 ~50-300 km

A candidate must lie within MAX_KM of the parish's own coordinates (same-
named farms are common). TORA is queried by SPARQL; Nominatim at one
request a second, identified, cached, and searched inside a box around the
parish. Coordinates go into gazetteer/places.toml (lat, lon, geo_level,
geo_source); a place marked `checked`, or geo_source = "manual", is never
overwritten. A TORA point also brings `maps`: the 17th-century survey maps
(and later Lantmäteriet maps) TORA read it from, see map_ref. Lookups outside the gazetteer are cached privately in
data/geocode_private.json (place_store.py passes that cache to locality);
street names and numbers are never sent. Sketch status: run on one tree.

    sg geocode places          # fill gazetteer coordinates
    sg geocode show Mjölarp
"""
import difflib
import json
import math
import re
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path

from sg.records import gazetteer as gz
from sg.records import geonames
from sg.records import parish_names
from sg.common import textfix

TORA = "https://tora.entryscape.net/store/sparql"
NOMINATIM = "https://nominatim.openstreetmap.org/search"
UA = "synthetic-genealogy/0.1 (geocode.py; research sketch)"
MAX_KM = 12
OSM_LEVEL = {"isolated_dwelling": "farm", "farm": "farm", "hamlet": "farm",
             "locality": "farm", "neighbourhood": "village", "village": "village",
             "suburb": "village", "quarter": "village", "town": "town", "city": "town",
             "municipality": "town", "county": "region", "state": "region",
             "country": "country"}


def km(a, b):
    """Great-circle distance between (lat, lon) pairs."""
    (la1, lo1), (la2, lo2) = [(math.radians(x), math.radians(y)) for x, y in (a, b)]
    h = math.sin((la2 - la1) / 2) ** 2 + math.cos(la1) * math.cos(la2) * math.sin((lo2 - lo1) / 2) ** 2
    return 6371 * 2 * math.asin(math.sqrt(h))


class Cache:
    def __init__(self, path):
        self.path = Path(path)
        self.d = json.loads(self.path.read_text(encoding="utf-8")) if self.path.exists() else {}

    def save(self):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(json.dumps(self.d, ensure_ascii=False, indent=0, sort_keys=True),
                             encoding="utf-8")


def _get(url, params, accept=None):
    req = urllib.request.Request(url + "?" + urllib.parse.urlencode(params),
                                 headers={"User-Agent": UA, **({"Accept": accept} if accept else {})})
    for attempt in range(4):
        try:
            return urllib.request.urlopen(req, timeout=90).read().decode("utf-8")
        except OSError:
            time.sleep(5 * (attempt + 1))
    raise RuntimeError(f"unreachable: {url}")


# -- TORA ------------------------------------------------------------------------------

def tora(cache, names):
    """name -> [dict(id, lat, lon, accuracy, parish)] for each name, in
    batches (one SPARQL query per 40 names). Exact label match."""
    todo = sorted({n for n in names if f"tora:{n}" not in cache.d})
    for i in range(0, len(todo), 40):
        batch = todo[i:i + 40]
        values = " ".join(json.dumps(n) for n in batch)
        q = ("PREFIX skos: <http://www.w3.org/2004/02/skos/core#> "
             "PREFIX geo: <http://www.w3.org/2003/01/geo/wgs84_pos#> "
             "PREFIX dct: <http://purl.org/dc/terms/> "
             "SELECT DISTINCT ?l ?s ?lat ?long ?acc ?pl WHERE { VALUES ?l { " + values + " } "
             "?s skos:prefLabel ?l ; geo:lat ?lat ; geo:long ?long . "
             "OPTIONAL { ?s dct:coverage ?acc } "
             "OPTIONAL { ?s dct:isPartOf ?par . ?par skos:prefLabel ?pl } }")
        xml = _get(TORA, dict(query=q, output="json"))
        found = {n: {} for n in batch}
        for r in re.findall(r"<result>(.*?)</result>", xml, re.S):
            b = dict(re.findall(r"<binding name='(\w+)'>\s*<(?:uri|literal)[^>]*>([^<]*)<", r))
            n = b.get("l")
            if n not in found:
                continue
            tid = b["s"].rsplit("/", 1)[-1]
            e = found[n].setdefault(tid, dict(id=tid, lat=float(b["lat"].replace(",", ".")),
                                              lon=float(b["long"].replace(",", ".")),
                                              accuracy=b.get("acc", "").rsplit("/", 1)[-1],
                                              parish=[]))
            if b.get("pl"):
                p = re.sub(r"\s+(socken|församling)$", "", b["pl"])
                if p not in e["parish"]:
                    e["parish"].append(p)
        for n in batch:
            cache.d[f"tora:{n}"] = list(found[n].values())
        time.sleep(1)
    return {n: cache.d.get(f"tora:{n}", []) for n in names}


def map_ref(year, title, image):
    """One map a TORA point was read from: "1639 D10a:114-115 R0000166_00065"
    (year, shelf mark, Riksarkivet image id), or "HK J112-36-6" when TORA
    gives no year or image. Year first, so a sorted list runs oldest first."""
    return " ".join(x for x in (year, title, image) if x)


def tora_maps(cache, ids):
    """TORA id -> its map references (map_ref), from TORA's coordinate
    sources, one SPARQL query per 40 ids."""
    todo = sorted({i for i in ids if f"tora-maps:{i}" not in cache.d})
    for k in range(0, len(todo), 40):
        batch = todo[k:k + 40]
        values = " ".join(f"<https://data.riksarkivet.se/tora/{i}>" for i in batch)
        q = ("PREFIX dct: <http://purl.org/dc/terms/> "
             "SELECT ?f ?t ?d ?img WHERE { VALUES ?f { " + values + " } "
             "?cs a <https://data.riksarkivet.se/tora/schema/CoordinateSource> ; "
             "dct:references ?f ; dct:title ?t . OPTIONAL { ?cs dct:date ?d } "
             "OPTIONAL { ?cs dct:source ?img FILTER(!STRSTARTS(STR(?img), 'http')) } }")
        res = json.loads(_get(TORA, dict(query=q), accept="application/sparql-results+json"))
        found = {i: set() for i in batch}
        for b in res["results"]["bindings"]:
            i = b["f"]["value"].rsplit("/", 1)[-1]
            found[i].add(map_ref(*(b.get(v, {}).get("value", "") for v in ("d", "t", "img"))))
        for i in batch:
            cache.d[f"tora-maps:{i}"] = sorted(found[i])
        time.sleep(1)
    return {i: cache.d.get(f"tora-maps:{i}", []) for i in ids}


def fill_maps(g, cache, network=True):
    """`maps` for every place whose point is TORA's, checked ones too (it adds
    references, never moves a point); dropped where the point is not TORA's.
    Returns how many places have maps."""
    ids = {pid: p["geo_source"].split(":", 1)[1] for pid, p in g.places.items()
           if str(p.get("geo_source", "")).startswith("tora:")}
    if network:
        tora_maps(cache, set(ids.values()))
    for pid, p in g.places.items():
        refs = cache.d.get(f"tora-maps:{ids[pid]}", []) if pid in ids else []
        if refs:
            p["maps"] = refs
        else:
            p.pop("maps", None)
    return sum(1 for p in g.places.values() if p.get("maps"))


# -- Nominatim --------------------------------------------------------------------------

_last = [0.0]
# The names a hit is known by besides its own: local languages, old and other names
# (Kuolajärvi is the old name of Salla, Inkoo the Finnish name of Ingå).
_NAME_TAG = re.compile(r"^(?:name|old_name|alt_name|official_name|short_name|loc_name)"
                       r"(?::(?:fi|sv|se|smn|no|nb|nn|da|en|de))?$")
OFFLINE = [False]          # set True to use cached answers only


def nominatim(cache, q, around=None, box_km=15, country="se", refresh=False):
    """OpenStreetMap search; inside a box around (lat, lon) when given. Each
    hit keeps its other names too (`names`: name:fi, name:sv, old_name, ...);
    refresh asks again for an answer cached before they were kept."""
    key = f"osm:{q}|{country}|{around and (round(around[0], 2), round(around[1], 2))}"
    if OFFLINE[0] or (key in cache.d and not (refresh and any("names" not in o for o in cache.d[key]))):
        return cache.d.get(key, [])
    params = dict(q=q, format="jsonv2", limit=5, namedetails=1)
    if country:
        params["countrycodes"] = country
    if around:
        dlat = box_km / 111
        dlon = box_km / (111 * math.cos(math.radians(around[0])))
        params.update(viewbox=f"{around[1] - dlon},{around[0] + dlat},{around[1] + dlon},{around[0] - dlat}",
                      bounded=1)
    wait = 1.1 - (time.time() - _last[0])
    if wait > 0:
        time.sleep(wait)
    out = json.loads(_get(NOMINATIM, params))
    _last[0] = time.time()
    cache.d[key] = [dict(name=x.get("name", ""), type=x.get("addresstype") or x.get("type"),
                         lat=float(x["lat"]), lon=float(x["lon"]),
                         osm=f"{x.get('osm_type')}/{x.get('osm_id')}",
                         names=sorted({v for k, v in (x.get("namedetails") or {}).items()
                                       if _NAME_TAG.match(k)}))
                    for x in out]
    return cache.d[key]


# -- gazetteer places --------------------------------------------------------------------

# Old spellings that maps and TORA write in the modern form (gz.modern keeps
# the gazetteer's own display names; these are search forms only).
_OLD = ((r"\b([Pp])rest", r"\1räst"),                       # Prestgården -> Prästgården
        (r"(?<=[aeiouyåäölr])f(?=s)", "v"))                 # Säfsjömåla -> Sävsjömåla, Ulfstorp
# A prefix telling neighbouring farms of one name apart, abbreviated or not.
_PREFIX = {"st": "Stora", "l": "Lilla", "lill": "Lilla", "n": "Norra", "s": "Södra",
           "ö": "Östra", "v": "Västra", "öfr": "Övre", "övr": "Övre", "nedr": "Nedre"}
_ABBR = re.compile(r"^(\w{1,4})\.\s*(\S.*)$")
_FULL = re.compile(r"^(?:Stora|Lilla|Norra|Södra|Östra|Västra|Övre|Nedre)\s+(\S.*)$", re.I)


def _spellings(n):
    """Forms a search may know a written name by, as (name, whole): the
    modern spelling, an abbreviated prefix written out ('St. Torpesta' ->
    'Stora Torpesta'), and the name without its prefix, which is the
    neighbouring farm or the village at best (not whole)."""
    s = n
    for a, b in _OLD:
        s = re.sub(a, b, s)
    out = [(n, True), (s, True)]
    m = _ABBR.match(s)
    if m and m[1].lower() in _PREFIX:
        s = f"{_PREFIX[m[1].lower()]} {m[2]}"
        out.append((s, True))
    m = _FULL.match(s)
    if m:
        out.append((m[1], False))
    return out


def _names(p):
    """Names to try for a place, as (name, whole): its display name, then
    variants, each also in its search spellings (_spellings); whole is False
    for a name of a larger or neighbouring place. For an 'X Y' name also
    its first word (the farm in 'Uppgrenna Bultagård' is under the village
    Uppgrenna, so try the village too)."""
    name = p.get("name", "")
    out = [(name, True)] + [(gz.parse(v)[-1][0], True) for v in p.get("variants", [])]
    # "Rysseryd eller Falarp", "Duve Eller Dårebo": two names for one place
    out += [(x.strip(" ."), False) for n, _ in list(out) for x in re.split(r"\s+eller\.?\s+", n, flags=re.I)
            if re.search(r"\beller\b", n, re.I)]
    words = name.split()
    if len(words) > 1 and not _ABBR.match(name) and not _FULL.match(name):
        out.append((words[0], False))
    at, res = {}, []
    for n, whole in out:
        for m, w in _spellings(re.sub(r"\s*\(.*?\)", "", n).strip()):
            k = gz.fold(m)
            if not m or m.lower().endswith(" rote"):
                continue
            if k not in at:
                at[k] = len(res)
                res.append((m, w and whole))
            elif w and whole:
                res[at[k]] = (res[at[k]][0], True)
    return res


def fill_places(g, cache, network=True):
    """Coordinates for gazetteer places: TORA, then OpenStreetMap, then the
    place it lies within, each checked against the parish; else nothing
    (the parish's own point is used at display time)."""
    centre = {n: (p["lat"], p["lon"]) for n, p in g.parishes.items() if p.get("lat")}
    places = [(pid, p) for pid, p in g.places.items()
              if not p.get("checked") and p.get("geo_source") != "manual"]
    if network:
        tora(cache, {n for _, p in places for n, _ in _names(p)})
    stats = {}
    for pid, p in sorted(places):
        par = p.get("parish")
        if gz.generic(p.get("name")):
            for f in ("lat", "lon", "geo_level", "geo_source"):    # "Sörgården": no point of its own
                p.pop(f, None)
            continue
        c = centre.get(par)
        hit = None
        for n, whole in _names(p):
            for t in cache.d.get(f"tora:{n}", []):
                same = par in t["parish"] or (c and km(c, (t["lat"], t["lon"])) <= MAX_KM)
                if same:
                    hit = (t["lat"], t["lon"], "farm" if whole else "village", f"tora:{t['id']}")
                    break
            if hit:
                break
            if c and network:
                for o in nominatim(cache, n, around=c):
                    if gz.fold(o["name"]) == gz.fold(n) and km(c, (o["lat"], o["lon"])) <= MAX_KM:
                        lvl = OSM_LEVEL.get(o["type"], "farm")
                        hit = (o["lat"], o["lon"], lvl if whole else "village", f"osm:{o['osm']}")
                        break
            if hit:
                break
        if hit:
            p.update(lat=round(hit[0], 5), lon=round(hit[1], 5), geo_level=hit[2], geo_source=hit[3])
        stats[hit[3].split(":")[0] if hit else "none"] = stats.get(hit[3].split(":")[0] if hit else "none", 0) + 1
    # crofts and farms without a point take the place they lie within
    for pid, p in g.places.items():
        if not p.get("lat") and p.get("within") in g.places and g.places[p["within"]].get("lat"):
            w = g.places[p["within"]]
            p.update(lat=w["lat"], lon=w["lon"], geo_level="parent", geo_source=f"within:{p['within']}")
            stats["parent"] = stats.get("parent", 0) + 1
    return stats


# -- any place string (life paths) ----------------------------------------------------------

_STREET = re.compile(r"\d|gatan\b|vägen\b|gränd\b|kvarteret|\bkv\.|\bnr\b|street|\bst\.|road|avenue|\bave\b",
                     re.I)
# Short forms of a country that the gazetteer's list leaves out ("Swdn").
_COUNTRY_ABBR = {"swdn": "se", "swed": "se", "sw": "se", "sv": "se", "nor": "no", "dan": "dk"}
# Danish and Norwegian kinds after a name: "Føns By og Sogn", "Odense Amt".
_DANO_NORWEGIAN_KIND = re.compile(r"\s+(?:by\s+og\s+)?(?:sogn|amt|herred|fylke|kommune|kirkegård|kirkegaard)$",
                                  re.I)


def _letters(s):
    """Loose letters-only key: Sturkoe = Sturkö, Gränna = Granna."""
    s = gz.fold(s)
    for a, b in (("oe", "o"), ("ae", "a"), ("aa", "a"), ("ö", "o"), ("ä", "a"), ("å", "a"),
                 ("é", "e"), ("ü", "u")):
        s = s.replace(a, b)
    return re.sub(r"[^a-z]", "", s)


def _swedish(s):
    """Undo the spelling records abroad use for å/ä/ö: Sturkoe, Jaerna, Aamaal."""
    for a, b in (("oe", "ö"), ("ae", "ä"), ("aa", "å"), ("Oe", "Ö"), ("Ae", "Ä"), ("Aa", "Å")):
        s = s.replace(a, b)
    return s


# Latin letters back to Cyrillic, for a Russian name written transliterated
# (the map has it only in Cyrillic): longest first.
_TO_CYRILLIC = [("shch", "щ"), ("zh", "ж"), ("kh", "х"), ("ts", "ц"), ("ch", "ч"), ("sh", "ш"), ("ya", "я"),
                ("yu", "ю"), ("yo", "ё"), ("ye", "е"), ("a", "а"), ("b", "б"), ("v", "в"), ("w", "в"),
                ("g", "г"), ("d", "д"), ("e", "е"), ("z", "з"), ("i", "и"), ("j", "й"), ("k", "к"), ("c", "к"),
                ("l", "л"), ("m", "м"), ("n", "н"), ("o", "о"), ("p", "п"), ("r", "р"), ("s", "с"), ("t", "т"),
                ("u", "у"), ("f", "ф"), ("h", "х"), ("y", "ы")]


def _cyrillic(name):
    """A transliterated Russian name in Cyrillic: Kuoloyarvi -> Куолоярви."""
    s, out = name.lower(), ""
    while s:
        lat, cyr = next(((a, b) for a, b in _TO_CYRILLIC if s.startswith(a)), (s[0], s[0]))
        if lat == "y" and out and out[-1] in "аеёиоуыэюя":
            cyr = "й"                          # after a vowel: Kuoloyarvi's y is in я; Nikolay
        elif lat == "y" and len(s) == 1 and out:
            cyr = "ий"                         # a word's end after a consonant: Zelenoborsky
        out += cyr
        s = s[len(lat):]
    return out[:1].upper() + out[1:]


# A Finnish name as Russian maps write it (the ceded parishes: Salla's east,
# Karelia, Petsamo): Kuolajärvi -> Куолаярви, Kylä -> Кюля.
_FI_TO_CYRILLIC = [("jä", "я"), ("ja", "я"), ("ju", "ю"), ("jy", "ю"), ("jo", "йо"), ("je", "йе"), ("ä", "я"),
                   ("ö", "ё"), ("y", "ю"), ("j", "й"), ("h", "х"), ("w", "в"), ("c", "к"), ("q", "к"), ("x", "кс")]


def _finnish_cyrillic(name):
    """A Finnish place name in Cyrillic, as maps of the ceded areas have it."""
    s, out = name.lower(), ""
    while s:
        if s[0] == "ä" and not out:
            lat, cyr = "ä", "э"                # a word's start: Äkäslompolo
        else:
            lat, cyr = next(((a, b) for a, b in _FI_TO_CYRILLIC + _TO_CYRILLIC if s.startswith(a) and len(a) <= 2
                             and a not in ("zh", "kh", "ts", "ch", "sh", "ya", "yu", "yo", "ye")), (s[0], s[0]))
        out += cyr
        s = s[len(lat):]
    return out[:1].upper() + out[1:]


def near_ceded(private_cache, name, anchors, box_km=30):
    """A Finnish village name looked up across the border near anchors, in
    Cyrillic (Sotkajärvi as Соткаярви in old Salla, now Russia): the one
    village, farm or lake of exactly that name in their boxes, else None."""
    cy = _finnish_cyrillic(name)
    hits = {}
    for a in anchors:
        for o in nominatim(private_cache, cy, around=a, box_km=box_km, country="ru"):
            if ((o["type"] in NATURAL or OSM_LEVEL.get(o["type"]) in ("farm", "village", "town"))
                    and any(n.lower() == cy.lower() for n in [o.get("name", ""), *o.get("names", [])])):
                hits[o["osm"]] = o
    if len(hits) != 1:
        return None
    o = next(iter(hits.values()))
    return o["lat"], o["lon"], "village", f"osm:{o['osm']}", name, ""


def _in_cyrillic(private_cache, written):
    """Map hits in Russia for a transliterated name, searched in Cyrillic and
    kept when one of their names is that name; each carries the name as
    written, so it fits what was asked."""
    cy = _cyrillic(written)
    return [dict(o, names=[*o.get("names", []), written]) for o in nominatim(private_cache, cy, country="ru")
            if any(n.lower() == cy.lower() for n in [o.get("name", ""), *o.get("names", [])])]


def _name_fits(found, asked):
    """A hit counts only if its name is one of the words asked for
    (Nominatim matches loosely: "W. Ryr" finds Deir Jarir in Palestine)."""
    f = _letters(found)
    words = [_letters(w) for w in re.split(r"[\s/]+", asked) if len(_letters(w)) >= 3]
    return bool(f) and any(f == w or (len(w) >= 4 and (f.startswith(w) or w.startswith(f)))
                           or w in f.split() for w in words + [_letters(asked)])


def _hit_fits(hit, asked):
    """_name_fits for any name the hit is known by."""
    return any(_name_fits(n, asked) for n in [hit.get("name", ""), *hit.get("names", [])])


def _latin(name):
    return bool(name) and all(not c.isalpha() or ord(c) < 0x250 for c in name)


def _latin_name(hit, written):
    """The name a map hit is shown by: the map's own in Latin letters
    ("Sturkoe" in a record is Sturkö), else one of its other names that fits
    what was written (Лемболово is Lempaala by its name:fi), else as written."""
    if _latin(hit.get("name", "")):
        return hit["name"]
    return next((n for n in hit.get("names", []) if _latin(n) and _name_fits(n, written)), written)


def _county_name(part):
    """Whether a part is a Swedish county or province written in full
    ("Gävleborgs län", "Blekinge", "Älvsborg"; not "Sthlm", which is the
    town as often)."""
    k = re.sub(r"\s+län$", "", re.sub(r"\s+", " ", (part or "").lower().strip(" .,")))
    return k in gz.PROVINCES or k in gz.COUNTIES or k + "s" in gz.COUNTIES


def _finnish_parish(private_cache, core):
    """A Finnish string's parish, by any of its names (Kuolajärvi is Salla):
    the broadest part the list knows, since a house may share a parish's
    name ("Alatalo, Kuusamo, Salla": a house Kuusamo in Salla), spelt right
    before misspelt ("Utsijoki"); a finer part found near it (nearby)
    before the parish itself."""
    fi = parish_names.finnish()
    j, par = next(((j, r) for loose in (False, True) for j in range(len(core) - 1, -1, -1)
                   if not (loose and geonames.dump("fi").populated(core[j]))      # a village of that name
                   for r in [fi.find(core[j], loose)] if r), (0, None))
    if not par:
        return None
    c = fi.coords(par["qid"])
    finer = core[:j] + core[j + 1:]            # "Finland, Nousu, Kemikylä, Sodankylä": written fine to broad
    return (next(filter(None, (nearby(private_cache, n, c, country="fi", parish=par["label"])
                               for n in finer)), None)
            or next(filter(None, (_far_in_parish(n, c, par["label"]) for n in finer)), None)
            or (*c, "parish", f"wikidata:{par['qid']}", par["label"], par["label"]))


PARISH_KM = 120           # Lapland's old parishes ran far: Savukoski was Sodankylä's until 1925


def _far_in_parish(name, around, parish):
    """A village of that name farther from the parish's point than nearby()
    looks, within PARISH_KM, when it is the only village of the name there
    ("Nousu, Kemikylä, Sodankylä": Nousu 90 km off, now in Savukoski)."""
    hit = geonames.dump("fi").only_village(name, around, PARISH_KM)
    return hit and (*hit, parish)


def _core(parts, country):
    """The parts worth searching, finest first: the country's words off
    ("Chicago Nord Amerika") and a historical region ("Inkeri"), a US state written out ("NE", "Conneticut"),
    Danish and Norwegian kinds dropped, the modern spelling of a town;
    streets and numbers never."""
    words = parts[-1].split()                  # "Chicago Nord Amerika": the country's words off
    for i in range(len(words)):                # the longest reading: "Nord Amerika" is a country
        if gz.country_code(" ".join(words[i:])):
            parts[-1] = " ".join(words[:i])
            break
    core = []
    for i, p in enumerate(parts):
        k = p.lower().strip(". ")
        if gz.country_code(p) or k in _COUNTRY_ABBR or k in gz.HISTORIC_REGIONS:
            continue                           # Ingria gives the country, not a place on today's map
        if country == "us":
            st = gz.us_state(p) or (i and next(iter(difflib.get_close_matches(
                p.title(), gz.US_STATES.values(), n=1, cutoff=0.85)), ""))
            if st:
                core.append(st)
                continue
        if country in ("dk", "no", "dk,no"):
            p = _DANO_NORWEGIAN_KIND.sub("", re.sub(r"^.*\s+i\s+", "", p)).strip(' "')
        p = gz.modern_town(p)
        if p and not _STREET.search(p):
            core.append(p)
    return core


def locality(private_cache, plac):
    """(lat, lon, level, source, name, parish) for a place string outside
    the gazetteer, at town level at best, or a village near a town or
    parish it names; name is OpenStreetMap's spelling. A Finnish parish
    comes from the Finnish list (parish_names.finnish), by any of its
    names, at level parish; parish is its name, for it and the villages
    found in it, else "".
    Parts with digits or street words are dropped before anything is sent.
    The country is the gazetteer's reading (gazetteer.country): without
    one the search stays in Sweden; a US state means the USA, misspelt
    ones included ("Conneticut"); Danish and Norwegian kinds are dropped
    ("Føns Sogn" -> Føns, "Vestergade i Hasle" -> Hasle); a Swedish county
    or province alone finds only a county, unless a kommun bears its name
    ("Älvsborg" no village, Uppsala the town); a string with the
    country first is read from its last part ("Finland, Kuusamo, Alakitka").
    A hit must carry one of the names asked for, in any of its names
    (Inkoo is Ingå). When no part is found, the country alone
    ("USA", "Norge", "Nordamerika"), at level country."""
    parts = [re.sub(r"\([^()]*\)|\?", " ", p).strip()
             for p in re.split(r"[,;]", textfix.fix(plac or ""))]
    parts = [p for p in parts if p]
    if not parts:
        return None
    country = gz.country(parts) or "se"
    parts = gz.finest_first(parts)             # "Finland, Kuusamo, Alakitka"
    core = _core(parts, country)
    if country == "fi":
        hit = _finnish_parish(private_cache, core)
        if hit:
            return hit
    for i in range(len(core)):
        q = ", ".join(dict.fromkeys(core[i:i + 3]))
        if not q:
            continue
        county = country == "se" and i == len(core) - 1 and _county_name(q) and not parish_names.is_kommun(q)
        hits = nominatim(private_cache, q, country=country)
        if hits and not any(_hit_fits(o, core[i]) for o in hits):     # Inkoo is Ingå's other name
            hits = nominatim(private_cache, q, country=country, refresh=True)
        sv = _swedish(q) if country == "se" else q
        if not any(_hit_fits(o, core[i]) for o in hits) and sv != q:
            hits = nominatim(private_cache, sv, country=country)     # "Sturkoe" -> "Sturkö"
        if not any(_hit_fits(o, core[i]) for o in hits) and country == "ru":
            hits = _in_cyrillic(private_cache, core[i])          # "Kuoloyarvi" is Куолоярви
        for o in hits:
            lvl = OSM_LEVEL.get(o["type"])
            if county and lvl != "region":     # a county alone is the county, no village: "Älvsborg"
                continue
            if lvl and _hit_fits(o, core[i]):
                if i and country != "se" and lvl in ("farm", "village", "town"):
                    # a finer part not found alone: near the place found ("Kellokumpu" in Kuolajärvi)
                    for n in core[:i]:
                        hit = nearby(private_cache, n, (o["lat"], o["lon"]), country)
                        if hit:
                            return hit
                # the map's own spelling: "Sturkoe" in a record is Sturkö
                return (o["lat"], o["lon"], "town" if lvl in ("farm", "village") else lvl,
                        f"osm:{o['osm']}", _latin_name(o, core[i]), "")
    if country != "se" and country in gz.COUNTRY_NAMES:
        for o in nominatim(private_cache, gz.COUNTRY_NAMES[country][0], country=country):
            if o["type"] == "country":
                return (o["lat"], o["lon"], "country", f"osm:{o['osm']}",
                        _latin_name(o, gz.COUNTRY_NAMES[country][0]), "")    # "Россия" as Russia
    return None


# What a village abroad may be mapped as only: Finnish villages are often named
# after their hill or lake (Vallovaara, Märkäjärvi), and the map has the hill.
NATURAL = {"peak", "hill", "ridge", "water", "lake", "bay", "island", "islet", "wood", "farmyard",
           "wetland", "river", "stream", "cape"}
NEAR_KM = 30


def nearby(private_cache, name, around, country, box_km=NEAR_KM, parish="", dump_only=False, slip=False):
    """(lat, lon, level, source, name, parish) for a village, farm or natural
    feature of that name in a box around a place already found (a
    municipality the string names, or one the tree lives in), else None:
    a GeoNames dump where there is one (geonames.py), then OpenStreetMap
    unless dump_only.
    The name must be one of the hit's names exactly: the box is the guard,
    not the spelling."""
    if not name or _STREET.search(name):
        return None
    hit = geonames.dump(country).near(name, around, box_km, slip)     # the dump first: no request
    if hit or dump_only:
        return hit and (*hit, parish)
    for o in nominatim(private_cache, name, around=around, box_km=box_km, country=country):
        if (((o["type"] in NATURAL and country != "se") or OSM_LEVEL.get(o["type"]) in ("farm", "village"))
                and any(_letters(n) == _letters(name) for n in [o.get("name", ""), *o.get("names", [])])):
            return o["lat"], o["lon"], "village", f"osm:{o['osm']}", name, parish
    return None


def in_municipality(hit, country):
    """A village, farm or town with no parish takes the municipality it lies
    in from the GeoNames dump ("Salmivaara" in Salla), where the dump's
    admin3 is one (geonames.MUNICIPAL). Applied after every lookup: a hit
    with no parish is what place_store retries near the family."""
    if hit[5] or country not in geonames.MUNICIPAL or hit[2] not in ("village", "farm", "town"):
        return hit
    return (*hit[:5], geonames.dump(country).municipality(hit[3], hit[:2]))


def near_anchor(private_cache, plac, anchors, dump_only=False, box_km=NEAR_KM, slip=False):
    """locality's answer for a string it could place only at its country or
    a region, looked up again near the places the tree already has there
    (anchors: (lat, lon) of its towns): its finest part first, and only
    when the towns agree on one place of the best kind found (a village
    named Salmivaara near one town before a hill near another; "Niemelä",
    a house near each of three towns, is none of them)."""
    parts = [re.sub(r"\([^()]*\)|\?", " ", p).strip() for p in re.split(r"[,;]", textfix.fix(plac or ""))]
    country = gz.country([p for p in parts if p]) or "se"
    first = len(parts) > 1 and gz.country_code(parts[0])
    parts = [p for p in parts if p and not gz.country_code(p) and not gz.region(p)]
    if not parts or "," in country:
        return None
    for n in parts[::-1] if first else parts:
        hits = {h[3]: h for a in anchors for h in [nearby(private_cache, n, a, country, box_km, dump_only=dump_only, slip=slip)] if h}
        if hits:                               # a village near one town outranks a hill near another
            best = min(geonames.rank(k, country) for k in hits)
            hits = [h for k, h in hits.items() if geonames.rank(k, country) == best]
            return hits[0] if len(hits) == 1 else None
    return None


def _main(argv):
    g = gz.Gazetteer()
    cache = Cache(gz.CACHE / "geocode.json")
    cmd = argv[0] if argv else "places"
    try:
        if cmd == "places":
            stats = fill_places(g, cache, network="--offline" not in argv)
            mapped = fill_maps(g, cache, network="--offline" not in argv)
            g.save()
            have = sum(1 for p in g.places.values() if p.get("lat"))
            print(f"{have} of {len(g.places)} places have coordinates, {mapped} old maps; this run: {stats}")
        elif cmd == "show":
            rx = re.compile(" ".join(argv[1:]), re.I)
            for pid, p in sorted(g.places.items()):
                if rx.search(pid):
                    print(pid, p.get("lat"), p.get("lon"), p.get("geo_level"), p.get("geo_source"))
                    for m in p.get("maps", []):
                        print("   ", m)
        else:
            print(__doc__)
    finally:
        cache.save()


if __name__ == "__main__":
    _main(sys.argv[1:])
