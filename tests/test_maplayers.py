"""maplayers.py on synthetic input: grids, sheet names, print-out text, frame finding."""
import json
import math
import os
import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from sg.views import maplayers as ml


class Grids(unittest.TestCase):
    """Grids, sheet names, print-out text and the frame on a scan."""

    def test_central_meridian_and_scale(self):
        lat, lon = ml.grid_to_latlon(6600000, 500000, "SWEREF 99 TM")
        assert abs(lon - 15) < 1e-9 and 59 < lat < 60
        # a metre north on the central meridian is k0 metres of grid less than a metre of arc
        lat2, _ = ml.grid_to_latlon(6601000, 500000, "SWEREF 99 TM")
        metres = (lat2 - lat) * math.pi / 180 * 6378137 * (1 - 0.00669438) / (1 - 0.00669438 * math.sin(math.radians(lat)) ** 2) ** 1.5
        assert abs(metres - 1000 / 0.9996) < 0.5

    def test_grids_agree_roughly(self):
        # the same ground in both grids differs by its false easting and the meridian offset
        a = ml.grid_to_latlon(6700000, 1500000, "RT 90")
        b = ml.grid_to_latlon(6700000, 545000, "SWEREF 99 TM")
        assert abs(a[0] - b[0]) < 0.05 and abs(a[1] - b[1]) < 0.1

    def test_archive_id_and_sheet(self):
        name = "Example rak2_" + "RAK_J133-12F3b60".encode().hex() + "_1_1.jpg"
        assert ml.archive_id(name) == "RAK_J133-12F3b60"
        assert ml.sheet_square("RAK_J133-12F3b60") == ("RT 90", 6665000, 6670000, 1455000, 1460000, "60")
        assert ml.sheet_square("RAK_J243-67-1") is None

    def test_printout_frame(self):
        text = "  N 6400100\nE 401000\n   N\n      E 414200\n   N 6391400\n Skala 1:33 000, SWEREF 99 TM, RH 2000."
        assert ml.printout_frame(text) == ("SWEREF 99 TM", 6391400, 6400100, 401000, 414200)
        assert ml.printout_frame("Skala 1:10 000") is None

    def test_frame_corners_on_a_tilted_sheet(self):
        h, w = 600, 700
        img = np.full((h, w, 3), (250, 247, 235), np.uint8)              # paper
        ys, xs = np.mgrid[0:h, 0:w]
        tilt = 0.01
        u = xs - 100 + tilt * (ys - 50)                                   # map square, turned a little
        v = ys - 50 - tilt * (xs - 100)
        inside = (u >= 0) & (u < 450) & (v >= 0) & (v < 450)
        img[inside] = (90, 160, 60)
        img[(u > 100) & (u < 160) & (v > 100) & (v < 200)] = (245, 245, 240)   # a pale field inside
        img[200:215, 600:620] = (220, 200, 40)                             # a legend swatch
        got = ml.frame_corners(img)
        want = []
        for uu, vv in [(0, 0), (0, 450), (450, 450), (450, 0)]:
            # invert the small rotation
            d = 1 + tilt * tilt
            x = (uu - tilt * vv) / d + 100
            y = (vv + tilt * uu) / d + 50
            want.append((x, y))
        for (gx, gy), (wx, wy) in zip(got, want):
            assert abs(gx - wx) < 2 and abs(gy - wy) < 2, (got, want)


class OldMaps(unittest.TestCase):
    """Old maps from the shelf, placed by matched points (synthetic)."""

    @staticmethod
    def drawn(x, y):
        """A made-up map: 1 px = 2 m, turned 30 degrees, north-west corner at (58.1, 14.5)."""
        _, to_ll = ml._plane(58.1, 14.5)
        c, s = math.cos(math.radians(30)), math.sin(math.radians(30))
        return to_ll(2 * (c * x + s * y), -2 * (-s * x + c * y))

    def points(self, xys):
        return [(x, y, *self.drawn(x, y)) for x, y in xys]

    def test_parse_ref(self):
        self.assertEqual(ml.parse_ref("1639 D10a:114-115 R0000166_00065"), (1639, "D10a:114-115", "R0000166_00065"))
        self.assertEqual(ml.parse_ref("HK J112-36-6"), (None, "HK J112-36-6", None))

    def test_fit_recovers_an_affine_map(self):
        to_ll, miss = ml.fit_points(self.points([(0, 0), (900, 50), (100, 700), (800, 800)]))
        self.assertLess(max(miss), 0.5)
        lat, lon = to_ll(450, 400)
        want = self.drawn(450, 400)
        self.assertAlmostEqual(lat, want[0], places=6)
        self.assertAlmostEqual(lon, want[1], places=6)

    def test_fit_shows_a_bad_point(self):
        pts = self.points([(0, 0), (900, 50), (100, 700)]) + [(800, 800, *self.drawn(800, 700))]  # 200 m off
        self.assertGreater(max(ml.fit_points(pts)[1]), 40)

    def test_fit_needs_three_spread_points(self):
        with self.assertRaises(ValueError):
            ml.fit_points(self.points([(0, 0), (10, 10)]))
        with self.assertRaises(ValueError):
            ml.fit_points(self.points([(0, 0), (10, 10), (20, 20)]))

    def test_old_maps_from_a_shelf(self):
        from PIL import Image
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            vol = tmp / "shelf" / "Projekt Äldre geometriska kartor" / "1 D1 Lantmäteriet (1600-tal) R0000001"
            vol.mkdir(parents=True)
            Image.new("RGB", (1000, 800), (230, 220, 190)).save(vol / "Bild 0005.jpg")
            dest = tmp / "maps"
            dest.mkdir()
            places = {"A/By": {"maps": ["1639 D1:5 R0000001_00005", "1688 D2:9 R0000002_00009", "HK J1-2-3"]},
                      "A/Torp": {}}
            pts = [[x, y, *self.drawn(x - 100, y - 50)] for x, y in [(100, 50), (900, 100), (200, 750)]]
            matched = {"R0000001_00005": {"crop": [100, 50, 1000, 800], "points": pts}}
            layers, by_place = ml.old_maps(places, matched, tmp / "shelf", dest)
            self.assertEqual(list(by_place), ["A/By"])
            held, missing, lm = by_place["A/By"]
            self.assertEqual(held["thumb"], "old-thumb-R0000001_00005.jpg")
            self.assertTrue((dest / held["thumb"]).exists())
            self.assertTrue(held["full"].endswith("R0000001/Bild 0005.jpg"))
            self.assertEqual(held["layer"], layers[0]["id"])
            self.assertNotIn("thumb", missing)
            self.assertEqual(lm, {"year": None, "mark": "HK J1-2-3", "image": None})
            (layer,) = layers
            self.assertEqual((layer["year"], layer["label"]), (1639, "By (D1:5)"))
            self.assertAlmostEqual(layer["nw"][0], 58.1, places=5)
            self.assertAlmostEqual(layer["nw"][1], 14.5, places=5)
            ne = self.drawn(900, 0)
            self.assertAlmostEqual(layer["ne"][0], ne[0], places=5)
            self.assertAlmostEqual(layer["ne"][1], ne[1], places=5)
            with Image.open(dest / layer["img"]) as im:
                self.assertEqual(im.size, (900, 750))


class Matching(unittest.TestCase):
    """mapmatch on a made-up patch of OpenStreetMap: a road crossing a boundary
    that bends, a side road, a building."""

    @staticmethod
    def osm():
        from sg.views import maplayers as m
        _, to_ll = m._plane(58.1, 14.5)
        n = lambda i, x, y: dict(type="node", id=i, **dict(zip(("lat", "lon"), to_ll(x, y))))
        nodes = [n(1, 0, -300), n(2, 0, 300), n(3, -300, 0), n(4, 0, 100), n(5, 300, -100),
                 n(6, 0, 0), n(7, 200, 0), n(8, 50, -50), n(9, 70, -50), n(10, 70, -30), n(11, 50, -30)]
        ways = [dict(type="way", id=100, nodes=[1, 6, 2], tags={"highway": "unclassified"}),
                dict(type="way", id=101, nodes=[6, 7], tags={"highway": "track"}),
                dict(type="way", id=200, nodes=[3, 4, 5], tags={"boundary": "administrative"}),
                dict(type="way", id=300, nodes=[8, 9, 10, 11, 8], tags={"building": "yes"})]
        return {"elements": nodes + ways}

    def ground(self):
        from sg.views import mapmatch
        return mapmatch.Ground(self.osm(), 58.1, 14.5)

    def test_named_points(self):
        from sg.views import mapmatch
        g = self.ground()
        x, y = g.to_m(*mapmatch.resolve("cross:way/100,way/200", g, {}))
        self.assertAlmostEqual(x, 0, places=3)
        self.assertAlmostEqual(y, 100, places=3)          # the road meets the boundary at its bend
        x, y = g.to_m(*mapmatch.resolve("osm:way/300", g, {}))
        self.assertAlmostEqual(x, 60, places=3)
        self.assertAlmostEqual(y, -40, places=3)
        self.assertEqual(mapmatch.resolve("osm:node/6", g, {}), g.nodes[6])
        self.assertEqual(mapmatch.resolve("tora:9", g, {"9": (58.2, 14.6)}), (58.2, 14.6))
        with self.assertRaises(ValueError):
            mapmatch.resolve("cross:way/100,way/200#2", g, {})
        with self.assertRaises(ValueError):
            mapmatch.resolve("church:Ödeshög", g, {})
        pts = mapmatch.numeric_points({"points": [[1, 2, "osm:node/6"], [3, 4, 58.0, 14.0]]}, g, {})
        self.assertEqual(pts[1], (3, 4, 58.0, 14.0))

    def test_candidates(self):
        from sg.views import mapmatch
        got = {(k, n) for k, n, _, _ in mapmatch.candidates(self.ground(), [("9", (58.1, 14.5))])}
        for want in [("TORA point", "tora:9"), ("road x boundary", "cross:way/100,way/200"),
                     ("boundary bend", "osm:node/4"), ("road junction", "osm:node/6"),
                     ("building=yes", "osm:way/300")]:
            self.assertIn(want, got)

    def test_fit_summary_reads_scale_and_turn(self):
        from sg.views import mapmatch
        pts = [(x, y, *OldMaps.drawn(x, y)) for x, y in [(0, 0), (900, 50), (100, 700), (800, 800)]]
        _, from_ll, miss, across, down, turn = mapmatch.fit_summary(pts)
        self.assertAlmostEqual(across, 2, places=3)
        self.assertAlmostEqual(down, 2, places=3)
        self.assertAlmostEqual(turn, -30, places=1)        # drawn turned 30 degrees: north is 30 to the left of up
        x, y = from_ll(*OldMaps.drawn(450, 400))
        self.assertAlmostEqual(x, 450, places=2)
        self.assertAlmostEqual(y, 400, places=2)

    def test_cache_and_check_image(self):
        from PIL import Image
        from sg.views import mapmatch
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            s, w, n, e = mapmatch._box(58.1, 14.5)
            (tmp / f"{s}_{w}_{n}_{e}.json").write_text(json.dumps(self.osm()), encoding="utf-8")
            self.assertEqual(mapmatch.osm_around(tmp, 58.1, 14.5, network=False), self.osm())
            self.assertEqual(mapmatch.osm_around(tmp, 59.0, 15.0, network=False), {})
            scan = tmp / "scan.jpg"
            Image.new("RGB", (800, 800), (230, 220, 190)).save(scan)
            g = self.ground()
            pts = [(400, 400, *g.to_ll(0, 0)), (700, 400, *g.to_ll(300, 0)), (400, 100, *g.to_ll(0, 300))]
            _, from_ll, *_ = mapmatch.fit_summary(pts)
            mapmatch.check_image(scan, g, pts, from_ll, tmp / "check.jpg", width=400)
            with Image.open(tmp / "check.jpg") as im:
                self.assertEqual(im.size, (400, 400))


class DrawnScale(unittest.TestCase):
    def test_scale_and_turn_place_a_map_from_two_points(self):
        from sg.views import mapmatch
        from sg.views import maplayers as m
        _, to_ll = m._plane(58.0, 15.0)
        t = math.radians(20)            # drawn turned 20 degrees: up points north-north-east
        drawn = lambda x, y: to_ll(0.5 * (x * math.cos(t) - y * math.sin(t)), 0.5 * (-x * math.sin(t) - y * math.cos(t)))
        pts = [(100, 100, *drawn(100, 100)), (900, 700, *drawn(900, 700))]
        to, miss = m.fit_points(pts, scale=0.5, turn=20)
        self.assertLess(max(miss), 0.01)
        for a, b in zip(to(400, 300), drawn(400, 300)):
            self.assertAlmostEqual(a, b, places=7)
        _, from_ll, _, across, down, up = mapmatch.fit_summary(pts, 0.5, 20)
        self.assertAlmostEqual(across, 0.5, places=4)
        self.assertAlmostEqual(up, 20, places=2)
        self.assertAlmostEqual(from_ll(*drawn(400, 300))[0], 400, places=2)
