"""
Dated map layers for the geography view: old maps and aerial photos from
data/input/maps, placed on the map so the view can draw them under its
events (a layer switcher and an opacity slider).

    sg maplayers            # data/input/maps -> data/cache/maps (images + maps.json)
    sg maplayers --list     # what each input file would become, without writing

Each layer is one image, cut to its map frame and axis-aligned in a Swedish
grid, plus the latitude and longitude of three of its corners; the view
places it with an affine transform (exact enough over a few kilometres).
No GDAL: the grids are converted with Lantmäteriet's Gauss-Krüger formulas.

Two kinds of input are recognised (anything else is listed and skipped):

- Lantmäteriet print-outs (PDF, "Skala 1:..., SWEREF 99 TM"): the frame's
  corner coordinates are in the text layer, and the map is the page's
  embedded raster, which fills the frame exactly (checked by aspect).
- Ekonomiska kartan scans from "Historiska kartor" (JPEG or TIFF named
  rak2_<hex>, the hex spelling an archive id RAK_J133-<sheet><yy>): the
  sheet name gives its 5 x 5 km square in RT 90 2.5 gon V, and the frame is
  found in the scan as the edges of the coloured map image. Unvalidated
  beyond the 1:10 000 sheets of south and central Sweden, and the 1950s
  sheets are drawn in RT 38, taken here as RT 90 (metres apart at most).

Labels and years come from the file name (a four-digit year), else the
sheet's edition (yy), else the PDF's creation year (a print-out of today's
map). Generalstaben and häradskartan scans need control points: not yet.

Old maps on the archive shelf (the shared store's archive/, shelf(1)): the gazetteer's
`maps` (geocode(1)) name the Riksarkivet images TORA read a farm's point
from. Each one held on the shelf gets a thumbnail, listed per place in
oldmaps.json for the view's popups. A map with three or more matched points
in gazetteer/oldmaps.toml (image pixel -> latitude, longitude) also becomes
a layer: cut to its crop box, placed by the affine transform that fits the
points best (least squares), with each point's miss in metres printed when
there are more than three. A drawn map is no survey: the fit shows how far
it can be trusted.
"""

import argparse
import json
import math
import re
import subprocess
import sys
import tempfile
import tomllib
from pathlib import Path

GRS80 = (6378137.0, 1 / 298.257222101)
# Transverse Mercator parameters. RT 90 is given directly on GRS80
# (Lantmäteriet's "RT 90 2.5 gon V 0:-15" approximation, about a metre).
GRIDS = {
    "SWEREF 99 TM": dict(lon0=15.0, k0=0.9996, fn=0.0, fe=500000.0),
    "RT 90": dict(lon0=15 + 48 / 60 + 22.624306 / 3600, k0=1.00000561024, fn=-667.711, fe=1500064.274),
}
SCAN_WIDTH = 3000       # pixels across a warped ekonomiska kartan sheet (about 1.7 m each)


def grid_to_latlon(n, e, grid):
    """Northing, easting in a grid of GRIDS -> (lat, lon) in degrees.
    Lantmäteriet's inverse Gauss-Krüger series."""
    g = GRIDS[grid]
    a, f = GRS80
    e2 = f * (2 - f)
    m = f / (2 - f)
    ar = a / (1 + m) * (1 + m ** 2 / 4 + m ** 4 / 64)
    d = (m / 2 - 2 * m ** 2 / 3 + 37 * m ** 3 / 96 - m ** 4 / 360,
         m ** 2 / 48 + m ** 3 / 15 - 437 * m ** 4 / 1440,
         17 * m ** 3 / 480 - 37 * m ** 4 / 840,
         4397 * m ** 4 / 161280)
    A = e2 + e2 ** 2 + e2 ** 3 + e2 ** 4
    B = -(7 * e2 ** 2 + 17 * e2 ** 3 + 30 * e2 ** 4) / 6
    C = (224 * e2 ** 3 + 889 * e2 ** 4) / 120
    D = -(4279 * e2 ** 4) / 1260
    xi = (n - g["fn"]) / (g["k0"] * ar)
    eta = (e - g["fe"]) / (g["k0"] * ar)
    xp = xi - sum(d[i] * math.sin(2 * (i + 1) * xi) * math.cosh(2 * (i + 1) * eta) for i in range(4))
    ep = eta - sum(d[i] * math.cos(2 * (i + 1) * xi) * math.sinh(2 * (i + 1) * eta) for i in range(4))
    phi = math.asin(math.sin(xp) / math.cosh(ep))
    dlon = math.atan(math.sinh(ep) / math.cos(xp))
    s2 = math.sin(phi) ** 2
    lat = phi + math.sin(phi) * math.cos(phi) * (A + B * s2 + C * s2 ** 2 + D * s2 ** 3)
    return math.degrees(lat), g["lon0"] + math.degrees(dlon)


def corners(nmin, nmax, emin, emax, grid):
    """The three corners the view needs (north-west, north-east, south-west)."""
    r = lambda n, e: [round(v, 7) for v in grid_to_latlon(n, e, grid)]
    return {"nw": r(nmax, emin), "ne": r(nmax, emax), "sw": r(nmin, emin)}


# --- print-outs ---------------------------------------------------------

def printout_frame(text):
    """(grid, nmin, nmax, emin, emax) from a print-out's text layer, or None.
    The frame is labelled 'N 6400100' / 'E 401000' at its corners."""
    if "SWEREF 99 TM" not in text:
        return None
    ns = [int(v) for v in re.findall(r"\bN (\d{7})\b", text)]
    es = [int(v) for v in re.findall(r"\bE (\d{6})\b", text)]
    if len(set(ns)) != 2 or len(set(es)) != 2:
        return None
    return "SWEREF 99 TM", min(ns), max(ns), min(es), max(es)


def printout(pdf, out_jpg):
    """Extract the print-out's map raster to out_jpg; returns its frame."""
    from PIL import Image
    text = subprocess.run(["pdftotext", "-layout", str(pdf), "-"], capture_output=True, text=True, check=True).stdout
    frame = printout_frame(text)
    if not frame:
        raise ValueError("no SWEREF 99 TM frame in the text layer")
    _, nmin, nmax, emin, emax = frame
    with tempfile.TemporaryDirectory() as tmp:
        subprocess.run(["pdfimages", "-png", "-f", "1", "-l", "1", str(pdf), f"{tmp}/i"], check=True)
        imgs = [Image.open(p) for p in sorted(Path(tmp).glob("i-*.png"))]
        im = max((i for i in imgs if i.mode != "L"), key=lambda i: i.width * i.height)
        w, h = im.size
        if abs((w / h) / ((emax - emin) / (nmax - nmin)) - 1) > 0.01:
            raise ValueError(f"the page's raster ({w}x{h}) does not fill the frame; frame detection not done for print-outs")
        im.convert("RGB").save(out_jpg, quality=85)
    return frame


# --- ekonomiska kartan scans -------------------------------------------

def archive_id(name):
    """'..rak2_52414b5f4a3133332d31324633623630_1_1.jpg' -> 'RAK_J133-12F3b60'."""
    m = re.search(r"rak2_([0-9a-f]+)_", name)
    if not m:
        return None
    try:
        return bytes.fromhex(m.group(1)).decode("ascii")
    except ValueError:
        return None


def sheet_square(aid):
    """Ekonomiska kartan id -> (grid, nmin, nmax, emin, emax, yy), or None.
    'RAK_J133-12F3b60': 50 km square 12F (row 12 from 6100 km north, column
    F from 1200 km east), 5 km square 3b within it (row 3, column b),
    edition 60."""
    m = re.fullmatch(r"RAK_J133-(\d{1,2})([A-Z])(\d)([a-j])(\d{2})?", aid or "")
    if not m:
        return None
    row, col, sub, subcol, yy = m.groups()
    n0 = 6100000 + (int(row) - 1) * 50000 + int(sub) * 5000
    e0 = 1200000 + (ord(col) - ord("A")) * 50000 + (ord(subcol) - ord("a")) * 5000
    return "RT 90", n0, n0 + 5000, e0, e0 + 5000, yy


def _fit_edge(mask, side, near=0.03):
    """One straight edge of the coloured map image. The rough edge is where
    the share of coloured pixels per column (or row) first passes a third;
    within `near` of it, each row's first coloured pixel from that side;
    then a line through those, with outliers (pale patches at the edge)
    dropped. Returns (a, b): position = a + b * t, t the row (or column)."""
    import numpy as np
    m = mask if side in ("left", "right") else mask.T
    if side in ("right", "bottom"):
        m = m[:, ::-1]
    rows, width = m.shape
    prof = m[rows // 5:rows - rows // 5].mean(axis=0)
    rough = int(np.argmax(prof > 1 / 3))
    w = max(3, int(width * near))
    lo, hi = max(0, rough - w), min(width - 3, rough + w)
    hit = m[:, lo:hi] * m[:, lo + 1:hi + 1] * m[:, lo + 2:hi + 2]     # three coloured in a row
    t = np.arange(rows // 10, rows - rows // 10)
    t = t[hit[t].any(axis=1)]
    pos = lo + np.argmax(hit[t], axis=1).astype(float)
    a, b = float(np.median(pos)), 0.0
    for _ in range(5):
        keep = np.abs(pos - (a + b * t)) < 2.5
        b, a = np.polyfit(t[keep], pos[keep], 1)
    if side in ("right", "bottom"):
        a, b = width - 1 - a, -b
    return a, b


def frame_corners(rgb, sat=0.25):
    """Corners (top-left, bottom-left, bottom-right, top-right) of the
    coloured map image in a scanned sheet, as (x, y) pixels of `rgb` (an
    H x W x 3 array). Coloured: saturation above `sat`; the paper, text
    and the legend's small swatches cover too little of any column."""
    import numpy as np
    a = rgb.astype(float)
    mx, mn = a.max(axis=2), a.min(axis=2)
    mask = ((mx - mn) / np.maximum(mx, 1) > sat).astype(float)
    L, R = _fit_edge(mask, "left"), _fit_edge(mask, "right")      # x = a + b*y
    T, B = _fit_edge(mask, "top"), _fit_edge(mask, "bottom")      # y = a + b*x

    def meet(v, h):
        # x = v0 + v1*y and y = h0 + h1*x
        y = (h[0] + h[1] * v[0]) / (1 - h[1] * v[1])
        return v[0] + v[1] * y, y
    return [meet(L, T), meet(L, B), meet(R, B), meet(R, T)]


def scan(path, out_jpg, square):
    """Cut the sheet's map image out of the scan, squared to its 5 x 5 km."""
    import numpy as np
    from PIL import Image
    Image.MAX_IMAGE_PIXELS = None
    im = Image.open(path).convert("RGB")
    k = max(1, im.width // 1500)
    small = np.asarray(im.reduce(k))
    cs = [(x * k, y * k) for x, y in frame_corners(small)]
    sides = [math.dist(cs[i], cs[(i + 1) % 4]) for i in range(4)]
    if max(sides) / min(sides) > 1.03:
        raise ValueError(f"the frame found is not square (sides {', '.join(f'{s:.0f}' for s in sides)} px)")
    quad = [v for c in cs for v in c]
    im.transform((SCAN_WIDTH, SCAN_WIDTH), Image.Transform.QUAD, quad, Image.Resampling.BICUBIC).save(out_jpg, quality=85)
    return square[:5]


# --- the folder ---------------------------------------------------------

def _year(name, fallback=None):
    m = re.search(r"\b(1[6-9]\d\d|20\d\d)\b", name)
    return int(m.group(1)) if m else fallback


def _slug(s):
    return re.sub(r"[^a-z0-9]+", "-", s.lower().translate(str.maketrans("åäöé", "aaoe"))).strip("-")


def plan(folder):
    """One entry per input file: (path, kind, label, year) or a skip reason."""
    out = []
    files = sorted(p for p in folder.iterdir() if p.is_file() and not p.name.startswith("."))
    sheets = {}
    for p in files:
        aid = archive_id(p.name)
        if aid is not None and p.suffix.lower() in (".jpg", ".jpeg", ".tif", ".tiff"):
            sq = sheet_square(aid)
            if not sq:
                out.append((p, None, f"{aid}: not an ekonomiska kartan sheet (needs control points)", None))
                continue
            # one file per sheet: the TIFF when both are there
            if aid not in sheets or p.suffix.lower() in (".tif", ".tiff"):
                sheets[aid] = p
        elif p.suffix.lower() == ".pdf" and aid is None:
            date = subprocess.run(["pdfinfo", str(p)], capture_output=True, text=True).stdout
            created = re.search(r"CreationDate:.*?(\d{4})\s*\S*$", date, re.M)
            year = _year(p.stem, int(created.group(1)) if created else None)
            label = re.sub(r"\s*\d{4}\s*|-\d+$", " ", p.stem).strip()
            out.append((p, "printout", label, year))
        else:
            out.append((p, None, "not a print-out or ekonomiska kartan scan", None))
    for aid, p in sheets.items():
        sq = sheet_square(aid)
        year = _year(p.stem, 1900 + int(sq[5]) if sq[5] else None)
        out.append((p, "scan", f"Ekonomiska kartan {aid.split('-')[1][:-2] if sq[5] else aid.split('-')[1]}", year))
    return out


def build(folder, dest):
    dest.mkdir(parents=True, exist_ok=True)
    layers = []
    for p, kind, label, year in plan(folder):
        if kind is None:
            continue
        lid = _slug(f"{label} {year or ''}")
        img = f"{lid}.jpg"
        try:
            if kind == "printout":
                grid, nmin, nmax, emin, emax = printout(p, dest / img)
            else:
                grid, nmin, nmax, emin, emax = scan(p, dest / img, sheet_square(archive_id(p.name)))
        except (ValueError, subprocess.CalledProcessError) as e:
            print(f"  skipped {p.name}: {e}", file=sys.stderr)
            continue
        layers.append({"id": lid, "label": label, "year": year, "img": img, "src": p.name,
                       "grid": grid, "frame": [nmin, nmax, emin, emax], **corners(nmin, nmax, emin, emax, grid)})
        print(f"  {label} ({year}): {p.name} -> {img}")
    return layers


# --- old maps from the shelf -------------------------------------------------

THUMB_WIDTH = 480
OLD_MAX = 4000          # longest side of a cut old map, in pixels
EARTH = 6371008.8
_REF = re.compile(r"^(?:(1[5-9]\d\d) )?(.*?)(?: ([A-Z0-9]+_\d{5}))?$")


def parse_ref(ref):
    """A gazetteer map reference ("1639 D10a:114-115 R0000166_00065", or a
    bare Lantmäteriet shelf mark) -> (year or None, shelf mark, image id or None)."""
    year, mark, image = _REF.match(ref).groups()
    return (int(year) if year else None), mark, image


def shelf_image(root, image):
    """The shelf's full-size file for a Riksarkivet image id, or None."""
    vol, n = image.rsplit("_", 1)
    for pat in (f"*/* {vol}/Bild {int(n):04d}.jpg", f"*/* {vol}/Bild {int(n):04d} - *.jpg"):
        hit = sorted(root.glob(pat))
        if hit:
            return hit[0]
    return None


def _plane(lat0, lon0):
    """Metres east and north of (lat0, lon0), and back: flat enough for a farm."""
    k = math.pi / 180 * EARTH
    c = math.cos(math.radians(lat0))
    return (lambda lat, lon: ((lon - lon0) * k * c, (lat - lat0) * k),
            lambda x, y: (lat0 + y / k, lon0 + x / (k * c)))


def fit_points(points, scale=None, turn=0.0):
    """Matched points [(x, y, lat, lon), ...] -> (pixel -> (lat, lon), each
    point's miss in metres). Affine by least squares from three or more points;
    or, given the map's drawn scale (metres a pixel, from its scale bar) and
    turn (degrees its up lies clockwise from north), only shifted into place,
    which one point does and two can check."""
    import numpy as np
    if scale:
        return _fit_scaled(points, scale, turn)
    if len(points) < 3:
        raise ValueError(f"{len(points)} matched points; three or more are needed")
    lat0 = sum(p[2] for p in points) / len(points)
    lon0 = sum(p[3] for p in points) / len(points)
    to_m, to_ll = _plane(lat0, lon0)
    a = np.array([[x, y, 1.0] for x, y, _, _ in points])
    g = np.array([to_m(lat, lon) for _, _, lat, lon in points])
    coef, _, rank, _ = np.linalg.lstsq(a, g, rcond=None)
    if rank < 3:
        raise ValueError("the matched points lie on one line")
    miss = [round(float(d), 1) for d in np.hypot(*(a @ coef - g).T)]
    return (lambda x, y: to_ll(*(np.array([x, y, 1.0]) @ coef))), miss


def _fit_scaled(points, scale, turn):
    import numpy as np
    if not points:
        raise ValueError("no matched points")
    lat0 = sum(p[2] for p in points) / len(points)
    lon0 = sum(p[3] for p in points) / len(points)
    to_m, to_ll = _plane(lat0, lon0)
    t = math.radians(turn)
    lin = scale * np.array([[math.cos(t), -math.sin(t)], [-math.sin(t), -math.cos(t)]])   # (x, y) -> (E, N)
    a = np.array([[x, y] for x, y, _, _ in points]) @ lin
    g = np.array([to_m(lat, lon) for _, _, lat, lon in points])
    shift = (g - a).mean(axis=0)
    miss = [round(float(d), 1) for d in np.hypot(*(a + shift - g).T)]
    return (lambda x, y: to_ll(*(np.array([x, y]) @ lin + shift))), miss


def _corner(ll):
    return [round(float(ll[0]), 6), round(float(ll[1]), 6)]


def old_layer(src, entry, dest, lid):
    """Cut an old map to its crop box and place it by its matched points:
    the layer dict for maps.json, and the points' misses in metres."""
    from PIL import Image
    Image.MAX_IMAGE_PIXELS = None
    to_ll, miss = fit_points([tuple(p) for p in entry["points"]], entry.get("scale"), entry.get("turn", 0.0))
    with Image.open(src) as im:
        x0, y0, x1, y1 = entry.get("crop") or (0, 0, im.width, im.height)
        cut = im.crop((x0, y0, x1, y1))
    cut.thumbnail((OLD_MAX, OLD_MAX))
    cut.convert("RGB").save(dest / f"{lid}.jpg", quality=85)
    return {"id": lid, "img": f"{lid}.jpg", "src": src.name, "grid": "matched points",
            "nw": _corner(to_ll(x0, y0)), "ne": _corner(to_ll(x1, y0)), "sw": _corner(to_ll(x0, y1)),
            "miss_m": miss}, miss


def _thumb(src, crop, out):
    from PIL import Image
    Image.MAX_IMAGE_PIXELS = None
    if not crop and out.exists() and out.stat().st_mtime > src.stat().st_mtime:
        return                                   # a cropped one is remade: its box may have changed
    with Image.open(src) as im:
        if crop:
            im = im.crop(tuple(crop))
        else:
            im.draft("RGB", (THUMB_WIDTH * 2, THUMB_WIDTH * 2))
        im.thumbnail((THUMB_WIDTH, THUMB_WIDTH * 4))
        im.convert("RGB").save(out, quality=80)


def old_maps(places, matched, shelf, dest):
    """Gazetteer places' `maps` -> (layers for the maps with matched points,
    {place id: [map entry]} for oldmaps.json). Images not on the shelf are
    listed without a thumbnail; the view links them to Riksarkivet."""
    layers, by_place, done = [], {}, {}
    for pid, p in sorted(places.items()):
        for ref in p.get("maps", []):
            year, mark, image = parse_ref(ref)
            e = {"year": year, "mark": mark, "image": image}
            src = shelf_image(shelf, image) if image and shelf else None
            m = matched.get(image or "")
            if src:
                e["full"] = src.relative_to(shelf).as_posix()
                e["thumb"] = f"old-thumb-{image}.jpg"
                _thumb(src, m.get("crop") if m else None, dest / e["thumb"])
            if src and m and m.get("points"):
                if image not in done:
                    lid = _slug(f"old {image}")
                    try:
                        layer, miss = old_layer(src, m, dest, lid)
                    except ValueError as err:
                        print(f"  skipped {image}: {err}", file=sys.stderr)
                        done[image] = None
                    else:
                        name = (m.get("place") or pid).split("/")[-1]
                        layers.append(dict(layer, label=f"{name} ({mark})", year=year))
                        done[image] = lid
                        far = f", misses {', '.join(f'{d:g}' for d in miss)} m" if len(miss) > (1 if m.get("scale") else 3) else ""
                        print(f"  {name} {year} ({image}): {len(miss)} points{far}")
                if done.get(image):
                    e["layer"] = done[image]
            by_place.setdefault(pid, []).append(e)
    return layers, by_place


def _write_maps(dest, layers):
    layers.sort(key=lambda d: (d["year"] or 9999, d["label"]))
    (dest / "maps.json").write_text(json.dumps(layers, ensure_ascii=False, indent=1), encoding="utf-8")


def _ground_for(entry, g, osm_dir, network):
    """Today's features around an entry's place (mapmatch.Ground)."""
    from sg.views import mapmatch
    place = g.places.get(entry.get("place", ""), {})
    if not place.get("lat"):
        raise ValueError(f"{entry.get('place')}: the gazetteer has no point for this place")
    return mapmatch.Ground(mapmatch.osm_around(osm_dir, place["lat"], place["lon"], network),
                           place["lat"], place["lon"])


def _tora_points(g):
    return {p["geo_source"][5:]: (p["lat"], p["lon"]) for p in g.places.values()
            if str(p.get("geo_source", "")).startswith("tora:") and p.get("lat")}


def resolve_matched(matched, g, osm_dir, network=True):
    """oldmaps.toml with every named point (tora:, osm:, cross:) as latitude
    and longitude (mapmatch(…)); an entry that cannot be resolved is dropped
    with a message."""
    from sg.views import mapmatch
    tora = _tora_points(g)
    out = {}
    for image, entry in matched.items():
        if not entry.get("points"):
            out[image] = entry
            continue
        try:
            ground = _ground_for(entry, g, osm_dir, network) if mapmatch.needs_ground(entry) else None
            out[image] = dict(entry, points=[list(p) for p in mapmatch.numeric_points(entry, ground, tora)])
        except (KeyError, ValueError, RuntimeError) as err:
            print(f"  skipped {image}: {err}", file=sys.stderr)
    return out


def _check(image, entry, g, shelf, osm_dir, dest, network):
    """Print how an old map's matched points fit, and draw the check picture."""
    from sg.views import mapmatch
    ground = _ground_for(entry, g, osm_dir, network)
    pts = mapmatch.numeric_points(entry, ground, _tora_points(g))
    _, from_ll, miss, across, down, turn = mapmatch.fit_summary(pts, entry.get("scale"), entry.get("turn", 0.0))
    for p, raw, m in zip(pts, entry["points"], miss):
        print(f"  ({p[0]:5.0f}, {p[1]:5.0f})  {raw[2] if isinstance(raw[2], str) else '':42} "
              f"{p[2]:.6f} {p[3]:.6f}  misses {m:g} m")
    print(f"  {across:.3f} m a pixel across, {down:.3f} down; the map's up is {turn:+.1f}° from north"
          + ("" if len(pts) > (1 if entry.get("scale") else 3) else
             "; the points fit exactly: add one to measure the misses"))
    src = shelf_image(shelf, image)
    if src:
        out = dest / f"check-{image}.jpg"
        mapmatch.check_image(src, ground, pts, from_ll, out)
        print(f"  -> {out}")


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.strip().split("\n\n")[0])
    ap.add_argument("--list", action="store_true", help="show what each input file would become; write nothing")
    ap.add_argument("--candidates", metavar="PLACE",
                    help="list today's spots worth matching around a gazetteer place (Parish/Farm)")
    ap.add_argument("--check", metavar="IMAGE",
                    help="fit an old map's matched points (a Riksarkivet image id), print the misses, "
                         "draw today's features onto the scan")
    ap.add_argument("--offline", action="store_true", help="use cached OpenStreetMap data only")
    a = ap.parse_args(argv)
    from sg.common import config
    cfg = config.load()
    data = cfg["data_dir"]
    folder, dest = data.layer("input") / "maps", data.layer("cache") / "maps"
    if a.list:
        for p, kind, label, year in plan(folder) if folder.is_dir() else []:
            print(f"{p.name}: {kind or 'skip'} {label}{f' ({year})' if year else ''}")
        return
    from sg.records import gazetteer as gz
    g = gz.Gazetteer()
    shelf = config.shelf(cfg)
    osm_dir = (cfg["shared_dir"] / "reference" if cfg.get("shared_dir") else data.layer("cache")) / "osm"
    matched_file = gz.ROOT / "oldmaps.toml"
    matched = tomllib.loads(matched_file.read_text(encoding="utf-8")) if matched_file.exists() else {}
    dest.mkdir(parents=True, exist_ok=True)
    if a.candidates:
        from sg.views import mapmatch
        place = g.places.get(a.candidates)
        if not place or not place.get("lat"):
            sys.exit(f"{a.candidates}: not a gazetteer place with a point")
        ground = _ground_for({"place": a.candidates}, g, osm_dir, not a.offline)
        tora = [(i, ll) for i, ll in _tora_points(g).items() if place.get("geo_source") == f"tora:{i}"]
        mapmatch.print_candidates(mapmatch.candidates(ground, tora))
        return
    if a.check:
        if a.check not in matched or not matched[a.check].get("points"):
            sys.exit(f"{a.check}: no matched points in {matched_file}")
        _check(a.check, matched[a.check], g, shelf, osm_dir, dest, not a.offline)
        return
    layers = build(folder, dest) if folder.is_dir() else []
    matched = resolve_matched(matched, g, osm_dir, network=not a.offline)
    old, by_place = old_maps(g.places, matched, shelf if shelf.is_dir() else None, dest)
    (dest / "oldmaps.json").write_text(json.dumps(by_place, ensure_ascii=False, indent=0), encoding="utf-8")
    _write_maps(dest, layers + old)
    thumbs = sum(1 for es in by_place.values() for e in es if e.get("thumb"))
    print(f"maplayers: {len(layers)} map layers and {len(old)} old maps -> {dest / 'maps.json'}; "
          f"{thumbs} old-map thumbnails for {len(by_place)} places -> oldmaps.json")

if __name__ == "__main__":
    main()
