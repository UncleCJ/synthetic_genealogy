"""
Matching an old map to today's ground, for maplayers(1): the deterministic
half of placing a map by matched points.

Which pixel of a 17th-century map shows the farmstead or a field corner is a
reading of the map (by eye, recorded in gazetteer/oldmaps.toml). Where that
spot is today can be named instead of typed, so the entry says why a point
is where it is and resolves the same way on every run:

    [x, y, 58.1091, 14.5542]          latitude and longitude as given
    [x, y, "tora:3263"]               TORA's point for a settlement
    [x, y, "osm:node/123"]            an OpenStreetMap node (a bend, a junction)
    [x, y, "osm:way/456"]             the middle of a closed way (a building)
    [x, y, "cross:way/1,way/2"]       where two ways cross; "#2" picks the second
                                      crossing along the first way

The OpenStreetMap features around a place (roads, streams, buildings,
boundaries) are fetched once from OSM's API and kept in the shared store
(reference/osm/), so reruns need no network.

    candidates()   today's spots worth matching near a place, each with its name
    check()        the fit: each point's miss, the map's scale and turn, and a
                   picture of today's features drawn back onto the scan
"""

import json
import math
import time
import urllib.request
from pathlib import Path

from sg.views import maplayers as ml

OSM_API = "https://api.openstreetmap.org/api/0.6/map.json?bbox={w},{s},{e},{n}"
UA = "synthetic-genealogy/0.1 (maplayers; research sketch)"
BOX_M = 1500            # half the side of the box fetched around a place
BEND_DEG = 35           # a boundary turning more than this at a node is a bend


# --- today's features -----------------------------------------------------------

def _box(lat, lon, half=BOX_M):
    dlat = half / (math.pi / 180 * ml.EARTH)
    dlon = dlat / math.cos(math.radians(lat))
    return round(lat - dlat, 4), round(lon - dlon, 4), round(lat + dlat, 4), round(lon + dlon, 4)


def osm_around(folder, lat, lon, network=True):
    """OSM's data (nodes and ways) in a box around (lat, lon): from the
    folder's cache, else fetched and kept. {} offline without a cache."""
    s, w, n, e = _box(lat, lon)
    path = Path(folder) / f"{s}_{w}_{n}_{e}.json"
    if path.exists():
        return json.loads(path.read_text(encoding="utf-8"))
    if not network:
        return {}
    req = urllib.request.Request(OSM_API.format(s=s, w=w, n=n, e=e), headers={"User-Agent": UA})
    for attempt in range(3):
        try:
            raw = json.loads(urllib.request.urlopen(req, timeout=120).read().decode("utf-8"))
            break
        except OSError:
            time.sleep(10 * (attempt + 1))
    else:
        raise RuntimeError("OpenStreetMap's API is unreachable")
    keep = {"elements": raw["elements"], "bbox": [s, w, n, e], "fetched": time.strftime("%Y-%m-%d"),
            "licence": "© OpenStreetMap contributors, ODbL"}
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(keep, ensure_ascii=False), encoding="utf-8")
    return keep


class Ground:
    """Today's features around a place, in metres east and north of it."""

    def __init__(self, osm, lat0, lon0):
        self.lat0, self.lon0 = lat0, lon0
        self.to_m, self.to_ll = ml._plane(lat0, lon0)
        els = osm.get("elements", [])
        self.nodes = {e["id"]: (e["lat"], e["lon"]) for e in els if e["type"] == "node"}
        self.ways = {e["id"]: e for e in els if e["type"] == "way"}
        self.relations = {e["id"]: e for e in els if e["type"] == "relation"}

    def line(self, ref):
        """The metre coordinates of a way, or of a relation's member ways, as
        a list of polylines."""
        kind, _, n = ref.partition("/")
        if kind == "way" and int(n) in self.ways:
            ids = [int(n)]
        elif kind == "relation" and int(n) in self.relations:
            ids = [m["ref"] for m in self.relations[int(n)]["members"] if m["type"] == "way"]
        else:
            raise KeyError(f"{ref} is not in the cached OpenStreetMap data")
        return [[self.to_m(*self.nodes[i]) for i in self.ways[w]["nodes"] if i in self.nodes]
                for w in ids if w in self.ways]

    def kind(self, way):
        t = way.get("tags", {})
        for k in ("highway", "waterway", "building", "landuse", "natural"):
            if k in t:
                return f"{k}={t[k]}"
        return "boundary" if t.get("boundary") == "administrative" else ""


def _crossings(a, b):
    """Points where polylines a and b cross, in a's order."""
    out = []
    for p1, p2 in zip(a, a[1:]):
        hits = []
        for p3, p4 in zip(b, b[1:]):
            den = (p1[0] - p2[0]) * (p3[1] - p4[1]) - (p1[1] - p2[1]) * (p3[0] - p4[0])
            if abs(den) < 1e-12:
                continue
            t = ((p1[0] - p3[0]) * (p3[1] - p4[1]) - (p1[1] - p3[1]) * (p3[0] - p4[0])) / den
            u = -((p1[0] - p2[0]) * (p1[1] - p3[1]) - (p1[1] - p2[1]) * (p1[0] - p3[0])) / den
            if 0 <= t <= 1 and 0 <= u <= 1:
                hits.append((t, (p1[0] + t * (p2[0] - p1[0]), p1[1] + t * (p2[1] - p1[1]))))
        out += [h for _, h in sorted(hits)]
    kept = []                       # a crossing at a shared vertex is found by both segments
    for h in out:
        if not kept or math.dist(h, kept[-1]) > 0.5:
            kept.append(h)
    return kept


# --- named points ------------------------------------------------------------------

def resolve(ref, ground, tora_points):
    """A named spot today -> (lat, lon). tora_points: {TORA id: (lat, lon)}."""
    if ref.startswith("tora:"):
        if ref[5:] not in tora_points:
            raise KeyError(f"{ref}: no gazetteer place has this TORA point")
        return tora_points[ref[5:]]
    if ref.startswith("osm:node/"):
        return ground.nodes[int(ref[9:])]
    if ref.startswith("osm:way/"):
        pts = ground.line(ref[4:])[0]
        ring = pts[:-1] if pts[0] == pts[-1] else pts
        return ground.to_ll(sum(p[0] for p in ring) / len(ring), sum(p[1] for p in ring) / len(ring))
    if ref.startswith("cross:"):
        pair, _, nth = ref[6:].partition("#")
        a, b = pair.split(",")
        hits = [h for la in ground.line(a) for lb in ground.line(b) for h in _crossings(la, lb)]
        k = int(nth or 1)
        if len(hits) < k:
            raise ValueError(f"{ref}: {len(hits)} crossing(s)")
        return ground.to_ll(*hits[k - 1])
    raise ValueError(f"{ref}: not a known kind of point (tora:, osm:node/, osm:way/, cross:)")


def numeric_points(entry, ground, tora_points):
    """An oldmaps.toml entry's points as (x, y, lat, lon), names resolved."""
    out = []
    for p in entry["points"]:
        out.append((p[0], p[1], *(resolve(p[2], ground, tora_points) if isinstance(p[2], str) else p[2:4])))
    return out


def needs_ground(entry):
    return any(isinstance(p[2], str) and not p[2].startswith("tora:") for p in entry.get("points", []))


# --- candidates ----------------------------------------------------------------------

def _bearing(x, y):
    return "N NE E SE S SW W NW".split()[round(math.degrees(math.atan2(x, y)) / 45) % 8]


def candidates(ground, tora_ids=(), radius=1200):
    """Today's spots near the place worth matching, as (kind, name, x, y):
    TORA's points, where roads, streams and boundaries cross, bends in
    boundaries, road junctions, and buildings."""
    out = [("TORA point", f"tora:{t}", *ground.to_m(*ll)) for t, ll in tora_ids]
    kinds = {w: ground.kind(e) for w, e in ground.ways.items()}
    lines = {f"way/{w}": ground.line(f"way/{w}")[0] for w in ground.ways}
    road = [w for w, k in kinds.items() if k.startswith("highway=")]
    water = [w for w, k in kinds.items() if k.startswith("waterway=")]
    bound = [w for w, k in kinds.items() if k == "boundary"]
    bound_rel = [r for r, e in ground.relations.items() if e.get("tags", {}).get("boundary") == "administrative"]
    edges = [f"way/{w}" for w in bound] + [f"relation/{r}" for r in bound_rel]
    for group, other, label in ((road, edges, "road x boundary"), (water, edges, "stream x boundary"),
                                (road, [f"way/{w}" for w in water], "road x stream")):
        for w in group:
            for o in other:
                for lo in ground.line(o):
                    for i, h in enumerate(_crossings(lines[f"way/{w}"], lo), 1):
                        out.append((label, f"cross:way/{w},{o}" + (f"#{i}" if i > 1 else ""), *h))
    for o in edges:
        for w in ([int(o[4:])] if o.startswith("way/") else
                  [m["ref"] for m in ground.relations[int(o[9:])]["members"] if m["type"] == "way"]):
            ids = [i for i in ground.ways.get(w, {}).get("nodes", []) if i in ground.nodes]
            for a, b, c in zip(ids, ids[1:], ids[2:]):
                pa, pb, pc = (ground.to_m(*ground.nodes[i]) for i in (a, b, c))
                turn = math.degrees(math.atan2(pc[1] - pb[1], pc[0] - pb[0]) - math.atan2(pb[1] - pa[1], pb[0] - pa[0]))
                if abs((turn + 180) % 360 - 180) > BEND_DEG:
                    out.append(("boundary bend", f"osm:node/{b}", *pb))
    seen = {}
    for w in road:
        for i in ground.ways[w]["nodes"]:
            seen[i] = seen.get(i, 0) + 1
    out += [("road junction", f"osm:node/{i}", *ground.to_m(*ground.nodes[i]))
            for i, n in seen.items() if n > 1 and i in ground.nodes]
    out += [(kinds[w], f"osm:way/{w}", *ground.to_m(*resolve(f"osm:way/{w}", ground, {})))
            for w in ground.ways if kinds[w].startswith("building")]
    best = {}                       # one per spot: a boundary way sits in several relations
    for c in out:
        key = (c[0], round(c[2]), round(c[3]))
        if key not in best or ("relation/" in best[key][1] and "relation/" not in c[1]):
            best[key] = c
    return [c for c in best.values() if math.hypot(c[2], c[3]) <= radius]


def print_candidates(cands):
    for kind, name, x, y in sorted(cands, key=lambda c: (c[0] != "TORA point", c[0], math.hypot(c[2], c[3]))):
        print(f"{kind:18} {name:42} {math.hypot(x, y):5.0f} m {_bearing(x, y):2}  ({x:+.0f} E, {y:+.0f} N)")


# --- checking a fit ------------------------------------------------------------------

def fit_summary(points, scale=None, turn=0.0):
    """(to_ll, from_ll, misses in metres, metres per pixel across and down,
    degrees the map's up is turned from north, clockwise). scale and turn as
    for maplayers.fit_points."""
    import numpy as np
    to_ll, miss = ml.fit_points(points, scale, turn)
    to_m, _ = ml._plane(*to_ll(0, 0))
    o = np.array(to_m(*to_ll(0, 0)))
    m = np.array([np.array(to_m(*to_ll(1000, 0))) - o, np.array(to_m(*to_ll(0, 1000))) - o]) / 1000
    inv = np.linalg.inv(m)                      # rows: what one pixel across / down moves, in metres
    from_ll = lambda lat, lon: tuple(float(v) for v in (np.array(to_m(lat, lon)) - o) @ inv)
    across, down = m
    up = math.degrees(math.atan2(-down[0], -down[1]))
    return to_ll, from_ll, miss, math.hypot(*across), math.hypot(*down), up


STYLE = {"highway": ("#c00000", 9), "waterway": ("#0050ff", 9), "boundary": ("#9000c0", 9)}


def check_image(src, ground, points, from_ll, out, width=1600):
    """The scan with today's roads (red), streams (blue), boundaries (purple)
    and buildings (black) drawn back onto it, each matched point ringed in
    green with a line to where its spot today falls under the fit."""
    from PIL import Image, ImageDraw
    Image.MAX_IMAGE_PIXELS = None
    with Image.open(src) as im:
        im = im.convert("RGB")
    dr = ImageDraw.Draw(im)
    for w in ground.ways.values():
        k = ground.kind(w).split("=")[0]
        xy = [from_ll(*ground.nodes[i]) for i in w["nodes"] if i in ground.nodes]
        if len(xy) < 2:
            continue
        if k == "building":
            dr.polygon(xy, fill="#202020")
        elif k in STYLE:
            dr.line(xy, fill=STYLE[k][0], width=STYLE[k][1])
    for x, y, lat, lon in points:
        dr.ellipse((x - 30, y - 30, x + 30, y + 30), outline="#00a000", width=10)
        dr.line((x, y, *from_ll(lat, lon)), fill="#00a000", width=8)
    im.thumbnail((width, width))
    im.save(out, quality=80)
