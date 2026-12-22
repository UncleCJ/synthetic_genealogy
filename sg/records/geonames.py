"""
Villages, houses and the hills and lakes villages are named after, from a
GeoNames country dump (CC BY 4.0, https://www.geonames.org), for countries
whose villages no gazetteer of ours lists: Finland's register villages are
not on Wikidata, GeoNames has them from the National Land Survey.

The dump is fetched by hand, once, into geonames/ among the web caches (webcache.py):

    curl -o ../Data/Shared/cache/geonames/FI.zip https://download.geonames.org/export/dump/FI.zip

and read from the zip (no other copy). Without it nothing is found and
geocode falls back to OpenStreetMap. Each place carries its municipality
(admin3), so a village found names the kunta it lies in.
"""
import math
import zipfile

from sg.common import webcache
from sg.records import gazetteer as gz

# feature codes kept, and the level each gives: a populated place is a
# village, a house (talo) a farm; a hill or lake only names a village near it
KEEP = {"PPL": "village", "PPLX": "village", "PPLL": "village", "PPLQ": "village", "PPLH": "village",
        "HSE": "farm", "HLL": "village", "LK": "village"}
_ORDER = {"HSE": 1, "HLL": 2, "LK": 2}
MUNICIPAL = {"fi"}                              # where admin3 is the municipality (kunta); Denmark's is a district          # populated places first (0), then houses


def _km(a, b):
    (la1, lo1), (la2, lo2) = [(math.radians(x), math.radians(y)) for x, y in (a, b)]
    h = math.sin((la2 - la1) / 2) ** 2 + math.cos(la1) * math.cos(la2) * math.sin((lo2 - lo1) / 2) ** 2
    return 6371 * 2 * math.asin(math.sqrt(h))


class Dump:
    """name (folded, the name and its Latin-letter alternates) -> places
    (id, name, code, lat, lon), from <country>.zip."""

    def __init__(self, country, path=None, lines=None):
        self.index = {}
        self.code = {}                          # id -> feature code
        self.admin = {}                         # id -> its municipality's code (admin3)
        self.admin_name = {}                    # admin3 code -> the municipality's name
        self.points = []                        # (lat, lon, admin3 code) of the places kept
        if lines is None:
            path = path or webcache.find(webcache.path("geonames")) / f"{country.upper()}.zip"
            if not path.exists():
                return
            with zipfile.ZipFile(path) as z, z.open(f"{country.upper()}.txt") as f:
                self._read(line.decode("utf-8") for line in f)
        else:
            self._read(lines)

    def _read(self, lines):
        for line in lines:
            r = line.rstrip("\n").split("\t")
            adm = r[12] if len(r) > 12 else ""
            if len(r) > 7 and r[7] == "ADM3" and adm:
                self.admin_name[adm] = r[1]
            if len(r) < 8 or r[7] not in KEEP:
                continue
            place = (r[0], r[1], r[7], float(r[4]), float(r[5]))
            self.code[r[0]] = r[7]
            if adm:
                self.admin[r[0]] = adm
                self.points.append((place[3], place[4], adm))
            for n in {r[1], r[2], *r[3].split(",")}:
                k = gz.fold(n)
                if k and all((c.isalpha() and ord(c) < 0x250) or c in " -'" for c in n):    # Latin letters
                    self.index.setdefault(k, []).append(place)

    def only_village(self, name, around, km):
        """(lat, lon, "village", "geonames:<id>", name) for the one populated
        place of that name within km of around; None if none or several."""
        ps = [p for p in self.index.get(gz.fold(name), ())
              if _ORDER.get(p[2], 0) == 0 and p[2] in KEEP and _km(around, p[3:5]) <= km]
        if len({p[0] for p in ps}) != 1:
            return None
        gid, gname, code, lat, lon = ps[0]
        return lat, lon, KEEP[code], f"geonames:{gid}", gname

    def municipality(self, source, around, km=5):
        """The name of the municipality a place lies in (GeoNames admin3; in
        Finland the kunta, as the parish list names it): a place of the dump
        by its own, another (an OpenStreetMap village) by the nearest place
        of the dump within km. "" when unknown."""
        adm = self.admin.get(source.removeprefix("geonames:"), "")
        if not adm:
            near = min(((_km(around, p[:2]), p[2]) for p in self.points), default=(km + 1, ""))
            adm = near[1] if near[0] <= km else ""
        return self.admin_name.get(adm, "")

    def populated(self, name):
        """Whether a village (populated place) of that name is in the dump."""
        return any(_ORDER.get(p[2], 0) == 0 for p in self.index.get(gz.fold(name), ()))

    def near(self, name, around, km, slip=False):
        """(lat, lon, level, "geonames:<id>", name) for the place of that
        name within km of around: a populated place before a house before
        a hill or lake, the nearest of each kind. With slip, a name one
        letter dropped, added or two swapped from it ("Tuohinkylä" for
        Tuohikylä) when none is spelt so: only in a small box."""
        key = gz.fold(name)
        cands = [(_ORDER.get(p[2], 0), _km(around, p[3:5]), p) for p in self.index.get(key, ())]
        cands = [c for c in cands if c[1] <= km]
        if not cands and slip and len(key) > 5:
            from sg.records.parish_names import _one_slip
            low = name.lower()                 # as written: fold merges doubled letters (Kalliainen, Kalkiainen)
            cands = [(_ORDER.get(p[2], 0), _km(around, p[3:5]), p) for k, ps in self.index.items()
                     if abs(len(k) - len(key)) <= 2 and k[:1] == key[:1] for p in ps
                     if _one_slip(p[1].lower(), low)]
            cands = [c for c in cands if c[1] <= km]
        if not cands:
            return None
        _, _, (gid, gname, code, lat, lon) = min(cands)
        return lat, lon, KEEP[code], f"geonames:{gid}", gname


def rank(source, country):
    """How much a hit is the place itself: 0 a populated place (or not from
    a dump), 1 a house, 2 a hill or lake a village may be named after."""
    if not source.startswith("geonames:"):
        return 0
    return _ORDER.get(dump(country).code.get(source.split(":", 1)[1], ""), 0)


_DUMPS = {}


def dump(country):
    if country not in _DUMPS:
        _DUMPS[country] = Dump(country)
    return _DUMPS[country]
