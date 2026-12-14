# MAPLAYERS(1)

## NAME

sg maplayers — dated map layers (old maps, aerial photos) for the geography view

## SYNOPSIS

    sg maplayers [--list] [--offline]
    sg maplayers --candidates PLACE [--offline]
    sg maplayers --check IMAGE [--offline]

## DESCRIPTION

Reads the downloaded maps in `data/input/maps/`, cuts each to its map
frame and places it: an image per layer in `data/cache/maps/` and
`maps.json`, which lists each layer's label, year, source file, grid,
frame and the latitude and longitude of its north-west, north-east and
south-west corners. serve(1) serves the folder under `/maps/`; the
geography view then offers the layers in a switcher at its top right, with
one opacity slider for all, drawn under the events. Without the folder the
view is as before. Rebuild after adding maps; the run replaces the folder's
`maps.json`.

Two kinds of input are recognised; other files are listed and skipped:

- **Lantmäteriet print-outs** (PDF with "SWEREF 99 TM" in the text): the
  corners come from the text layer (`N 6400100`, `E 401000`), the map from
  the page's embedded raster, which must fill the frame (aspect within 1 %).
- **Ekonomiska kartan scans** from Lantmäteriet's "Historiska kartor"
  (JPEG or TIFF named `…rak2_<hex>_…`; the hex spells the archive id, e.g.
  `RAK_J133-12F3b60`): the sheet name gives its 5 × 5 km square in RT 90
  (50 km square 12F, 5 km square 3b, edition 60). The map image's edges
  are found by colour and the sheet is warped square, 3000 px across. The
  TIFF is used when both it and a JPEG are there.

Year: a four-digit year in the file name, else the sheet's edition, else
the PDF's creation year (a print of today's map). Grids are converted with
Lantmäteriet's Gauss–Krüger formulas on GRS80; no GDAL.

Unvalidated: sheets other than 1:10 000 (northern Sweden's 1:20 000), and
the 1950s sheets' RT 38 grid, taken as RT 90. Generalstabskartan and
häradsekonomiska kartan scans need control points and are skipped.

**Old maps on the shelf.** The gazetteer's `maps` (geocode(1)) name the
Riksarkivet images TORA read each farm's point from: the geometric maps
of the 1630s–1650s and 1680s–1690s. Each one held on the archive shelf
(`data/archive`, shelf(1); fetch one with `sg shelf rush <viewer URL>`)
gets a thumbnail, 480 px wide, and `oldmaps.json` lists them per
gazetteer place: year, shelf mark, image id, thumbnail, the scan's path on
the shelf, and its layer if it has one. The view shows them in a point's
popup, each linked to the full scan (served under `/archive/`) and to
Riksarkivet's viewer; maps not on the shelf get the link only.

A map becomes a layer once `gazetteer/oldmaps.toml` gives it three or more
matched points: a spot on the scan (pixels of the full-size image) and the
same spot today (latitude, longitude), and optionally a crop box that drops
the book around the map. The map is cut to the box (at most 4000 px
across) and placed by the affine transform that fits the points best by
least squares. With more than three points the run prints how many metres
each one misses: a drawn map is no survey, and a large miss means a wrong
match or a map drawn unevenly there. A fair copy with a compass rose and a
scale bar (D10b rather than the D10a draft, or the 1680s maps) fits best.
A map with too few spots for three points can give its drawn scale
instead: `scale` (metres a pixel, read off its scale bar; an aln is
0.594 m) and `turn` (degrees its up lies clockwise from north, 0 for north
up). The points then only shift it into place: one is enough, and two
measure the misses.

**Matching.** Which pixel shows the farmstead or a field corner is a
reading of the map, done by eye. Where that spot is today can be named
instead of typed, so the entry says why a point is where it is
(`sg/views/mapmatch.py`):

| Today's spot | Meaning |
|---|---|
| `58.1091, 14.5542` | latitude and longitude as given |
| `"tora:3263"` | TORA's point for a settlement (from the gazetteer) |
| `"osm:node/123"` | an OpenStreetMap node: a boundary bend, a road junction |
| `"osm:way/456"` | the middle of a closed way: a building |
| `"cross:way/1,way/2"` | where two ways cross; `#2` takes the second crossing along the first |

The OpenStreetMap data (roads, streams, buildings, boundaries, 1.5 km each
way around the entry's `place`) is fetched once from OSM's API and kept in
the shared store's `reference/osm/`, so reruns need no network.
`--candidates` lists the spots worth matching around a place: TORA's
point, where roads, streams and boundaries cross, boundary bends, road
junctions and buildings, each with its name, distance and direction from
the place. `--check` fits one map's points, prints each point's miss, the
metres per pixel across and down and how far the map's up is turned from
north, and draws today's roads (red), streams (blue), boundaries (purple)
and buildings onto the scan, each point ringed in green with a line to
where its spot falls: `check-<image>.jpg` beside the layers. Parish and
county lines often follow the old farm boundaries, and an old road often
survives as today's small road: those make the best points.

## OPTIONS

`--list` — print what each input file would become (kind, label, year);
write nothing.

`--candidates PLACE` — list today's spots worth matching around a
gazetteer place (`Ödeshög/Porsarp`); write nothing.

`--check IMAGE` — fit an old map's matched points (a Riksarkivet image id
in `oldmaps.toml`), print the misses, scale and turn, and write the check
picture.

`--offline` — use cached OpenStreetMap data only.

## FILES

Reads `data/input/maps/`, `gazetteer/places.toml` (`maps`),
`gazetteer/oldmaps.toml` (matched points), the shelf (shelf(1)) and the
OpenStreetMap cache in the shared store's `reference/osm/` (filled on a
miss). Writes `data/cache/maps/` (images, `maps.json`, the
`old-thumb-*.jpg` thumbnails, `oldmaps.json`, and `check-*.jpg`). Either input may be
missing. The maps show family property: they stay in `data/`.
Needs `pdftotext`, `pdfimages` and `pdfinfo` (poppler), Pillow and numpy.

## ENVIRONMENT

`FAMILY_CONFIG` — another family's `family.toml` (and so its folders).

## EXAMPLES

    sg maplayers --list
    sg maplayers && sg serve
    sg maplayers --candidates Ödeshög/Porsarp
    sg maplayers --check 90003018_00040

## SEE ALSO

serve(1), geocode(1), shelf(1), `geoview.py`, `docs/data.md`
