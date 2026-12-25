"""
Tests for the places and records layer, on synthetic data only:

    python3 -m unittest discover -s tests -v

text repair (textfix), place-name parsing and variant rules (gazetteer),
whole-string resolution against a tiny gazetteer, residence aggregation
(stays), and the place import into the tree store (place_store).
"""
import os
import sys
import tempfile
import unittest
from unittest import mock
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from sg.records import gazetteer as gz  # noqa: E402
from sg.records import stays  # noqa: E402
from sg.common import textfix  # noqa: E402


class TextFix(unittest.TestCase):
    def test_damaged_letters(self):
        cases = {"SkÃ¶vde": "Skövde", "Ã\x85kesson": "Åkesson", "Ã<br/>kesson": "Åkesson",
                 "GaÌ\x88stgivare": "Gästgivare", "Ka¨lleryd": "Källeryd", "Stora A°by": "Stora Åby",
                 "Gränna": "Gränna", "¨Skotte¨": "¨Skotte¨", "Ãx": "Ãx"}
        for raw, want in cases.items():
            self.assertEqual(textfix.fix(raw), want, raw)

    def test_html(self):
        self.assertEqual(textfix.fix("Rune&amp;lt;br&amp;gt;Födelse"), "Rune\nFödelse")
        self.assertEqual(textfix.fix("<p>&Ouml;desh&ouml;g</p>Ouml;desh&ouml;g"), "Ödeshög\nÖdeshög")
        self.assertEqual(textfix.fix("?s=1&amp;itemId=2"), "?s=1&itemId=2")
        self.assertEqual(textfix.fix("Smith & Co"), "Smith & Co")

    def test_cli(self):
        import contextlib, io
        out = io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(io.StringIO()):
            textfix.main(["SkÃ¶vde", "Ka¨lleryd"])
        self.assertEqual(out.getvalue(), "Skövde Källeryd\n")


class Names(unittest.TestCase):
    def test_parse_levels(self):
        self.assertEqual(gz.parse("Roten Ingarps Rote."), [("Ingarps rote", "rote")])
        self.assertEqual(gz.parse("Roten Ingarp Rote Swenshult"),
                         [("Ingarps rote", "rote"), ("Svenshult", "")])
        self.assertEqual(gz.parse("Swenshult Torpet Swenstorp"), [("Svenshult", ""), ("Svenstorp", "torp")])
        self.assertEqual(gz.parse("Moen under Askaremålen"), [("Askaremålen", ""), ("Moen", "torp")])
        self.assertEqual(gz.parse("Gettered Kollerö Rote"), [("Kollerö rote", "rote"), ("Gettered", "")])

    def test_unalias(self):
        self.assertEqual(gz.parse("Duve Eller Dårebo"), [("Dårebo", "")])
        self.assertEqual(gz.parse("Eller Kjellerö Högaberg"), [("Kjellerö Högaberg", "")])
        self.assertEqual(gz.parse("Gr. Landsförsaml. Björket"), [("Björket", "")])
        self.assertEqual(gz.parse("Rysseryd Eller. Fätorp"), [("Fätorp", "")])
        self.assertEqual(gz.modern("Tuggarp Vestergård"), "Tuggarp Västergård")

    def test_farm_kinds_differ(self):
        self.assertTrue(gz._distinct_words("Ödeshögs Riddaregård", "Ödeshögs Skattegård"))
        self.assertFalse(gz._distinct_words("Uppgrenna Länsmansgård", "Uppgrenna Lönsmansg"))

    def test_clear_variants(self):
        same = [("Algudstorp", "Algutstorp"), ("Mjerhult", "Mjärhult"), ("Kjellerö", "Källerö"),
                ("Storegården", "Storgården"), ("Staflösa Mellang", "Staflösa Mellangård"),
                ("Valdshult", "Valshult"), ("Bränninge Östergård", "Bränninge Östergården")]
        different = [("Tuggarp Vestergård", "Tuggarp Östergård"), ("Lilla Bexhult", "Stora Bexhult"),
                     ("Storgården", "Sörgården"), ("Berga", "Borga"), ("Stenshult", "Svenshult")]
        for a, b in same:
            self.assertTrue(gz.clear_variant(a, b), (a, b))
        for a, b in different:
            self.assertFalse(gz.clear_variant(a, b), (a, b))

    def test_map_hit_must_fit_the_name(self):
        from sg.records import geocode
        self.assertTrue(geocode._name_fits("Sturkö", "Sturkoe"))
        self.assertTrue(geocode._name_fits("Gränna", "Granna"))
        self.assertFalse(geocode._name_fits("Deir Jarir", "W. Ryr"))
        self.assertFalse(geocode._name_fits("Aleutians West Census Area", "Mbo"))

    def test_old_maps_follow_the_tora_point(self):
        from types import SimpleNamespace
        from sg.records import geocode
        self.assertEqual(geocode.map_ref("1639", "D10a:5-6", "R0000166_00030"), "1639 D10a:5-6 R0000166_00030")
        self.assertEqual(geocode.map_ref("", "HK J112-3-39", ""), "HK J112-3-39")
        cache = SimpleNamespace(d={"tora-maps:7": ["1639 D10a:5-6 R0000166_00030"], "tora-maps:8": []})
        g = SimpleNamespace(places={
            "A/By": dict(geo_source="tora:7", checked=True),
            "A/Gård": dict(geo_source="tora:8", maps=["stale"]),
            "A/Torp": dict(geo_source="osm:node/1", maps=["stale"])})
        self.assertEqual(geocode.fill_maps(g, cache, network=False), 1)
        self.assertEqual(g.places["A/By"]["maps"], ["1639 D10a:5-6 R0000166_00030"])
        self.assertNotIn("maps", g.places["A/Gård"])
        self.assertNotIn("maps", g.places["A/Torp"])

    def test_jordnatur(self):
        self.assertEqual(gz.jordnatur("Possarp Skatte"), ("Possarp", "skatte"))
        self.assertEqual(gz.jordnatur("Skatte Porssarp"), ("Porssarp", "skatte"))
        self.assertEqual(gz.jordnatur("Mantal Elmtomta Södergård Frälse"), ("Elmtomta Södergård", "frälse"))
        self.assertEqual(gz.jordnatur("Krono-skatte Hult"), ("Hult", "kronoskatte"))
        for n in ("Ödeshögs Skattegård", "Skinstad Frälsegård", "Råcklunda Kronolänsm", "Kronoberg", "Skatte"):
            self.assertEqual(gz.jordnatur(n), (n, ""), n)
        self.assertEqual(gz.parse("Klöfvedahla Skatte"), [("Klövedahla", "")])

    def test_generic_parts(self):
        for n in ("Skatte", "Frälsegården", "Riddaregården", "Prästgård"):
            self.assertTrue(gz.generic(n), n)
        self.assertFalse(gz.generic("Ödeshögs Skattegård"))
        for n in ("Sörgården", "Norrgård", "Torpet", "Mellangården"):
            self.assertTrue(gz.generic(n), n)
        self.assertFalse(gz.generic("Hagelstorp"))


def tiny_gazetteer():
    d = Path(tempfile.mkdtemp())
    (d / "parishes.toml").write_text(
        '["Källeryd"]\narchive = "SE/XXXA/00001"\nlat = 57.3\nlon = 13.7\n'
        '["Adelöv"]\nlat = 58.0\nlon = 14.6\n', encoding="utf-8")
    (d / "places.toml").write_text(
        '["Källeryd/Hagelstorp"]\nname = "Hagelstorp"\nparish = "Källeryd"\nlat = 57.37\nlon = 13.65\n'
        'geo_level = "farm"\n'
        '["Källeryd/Göhestra"]\nname = "Göhestra"\nparish = "Källeryd"\nwithin = "Källeryd/Hagelstorp"\n'
        '["Adelöv/Mjölarp"]\nname = "Mjölarp"\nparish = "Adelöv"\nlat = 58.0\nlon = 14.7\n', encoding="utf-8")
    return gz.Gazetteer(d)


class Resolve(unittest.TestCase):
    def test_whole_strings(self):
        g = tiny_gazetteer()
        self.assertEqual(g.resolve_plac("Sörgården, Göhestra, Hagelstorp, Källeryd, Jönköpings län")[0],
                         "Källeryd/Göhestra")
        self.assertEqual(g.resolve_plac("Mjölarp, Knekttorpet No 19, Adelöv, Sverige")[0], "Adelöv/Mjölarp")
        self.assertEqual(g.resolve_plac("Hagelstorp, Jönköpings län, Sverige"),
                         ("Källeryd/Hagelstorp", "unique village name"))
        self.assertEqual(g.resolve_plac("Okänd, Källeryds församling"), ("parish:Källeryd", "parish"))
        self.assertEqual(g.resolve_plac("West Hartford, Connecticut, USA"), (None, ""))

    def test_build_adds_no_redundant_aliases(self):
        g = tiny_gazetteer()
        rows = [dict(parish="Källeryd", volume="A I/1", ra_archive=a) for a in
                ("Källeryds kyrkoarkiv", "Källa: Källeryds kyrkoarkiv",
                 "In- och utflyttningslängder", "Kjelleryds kyrkoarkiv")]
        gz.build(g, rows)
        self.assertEqual(g.parishes["Källeryd"].get("aliases"), ["Kjelleryd"])
        self.assertEqual(g.parish("Källeryds"), "Källeryd")

    def test_short_regions_and_county_letters(self):
        for written, region in (("Älvsb. l.", "älvsborgs"), ("Ög. l.", "östergötland"), ("Krist.", "kristianstads"),
                                ("Jnkpng", "jönköpings"), ("Swdn", "sweden"), ("Jonk.", "jönköpings"),
                                ("AB-län", "stockholms"), ("Älfsborgs l.", "älvsborgs"), ("Äl.", "älvsborgs")):
            self.assertEqual(gz.region_abbrev(written), region, written)
        for written in ("stad.", "St.", "Sk.", "Up.", "Vi.", "Mbo.", "Lom.", "Vas.", "Malma"):
            self.assertEqual(gz.region_abbrev(written), "", written)
        self.assertEqual(gz.county_code("Gällstad (P)"), "Älvsborgs län")

    def test_street(self):
        for written, street in (("Eriksfältsg 71B", "Eriksfältsgatan 71 B"), ("Ringv. 14 C", "Ringvägen 14 C"),
                                ("Svarvaretorpsv 33", "Svarvaretorpsvägen 33"), ("Parkgatan", "Parkgatan"),
                                ("Sätra gränd 28", "Sätra gränd 28"), ("Gustav Adolfs torg", "Gustav Adolfs torg"),
                                ("Stortorget 3", "Stortorget 3")):
            self.assertEqual(gz.street(written), street, written)
        for written in ("Berg 12", "Ljung 4", "Borg 3 A", "Stortorget", "Solbacken 3", "Mogata", "Kungsväg", "kv. 22 nr. 87", "Hoby 3:31"):
            self.assertEqual(gz.street(written), "", written)

    def test_parts_split(self):
        self.assertEqual(gz.plac_parts("Sjötofta Älvsb. l."), ["Sjötofta", "Älvsb. l."])
        self.assertEqual(gz.plac_parts("Sjötofta Äl."), ["Sjötofta", "Äl."])
        self.assertEqual(gz.plac_parts("Storgatan 7B 123 45 Ystad"), ["Storgatan 7B", "Ystad"])     # postcode dropped
        self.assertEqual(gz.plac_parts("Storgatan 7. 123 45 Ystad, Skåne"), ["Storgatan 7", "Ystad", "Skåne"])
        self.assertEqual(gz.plac_parts("Storgatan 12, 123 45 Ystad"), ["Storgatan 12", "Ystad"])
        self.assertEqual(gz.plac_parts("Storgatan, Ystad, 123 45, Sverige"), ["Storgatan", "Ystad", "Sverige"])
        self.assertEqual(gz.plac_parts("St. Malm"), ["St. Malm"])
        self.assertEqual(gz.plac_parts("Norra Ryr Göteborgs och Bohus län"), ["Norra Ryr", "Göteborgs och Bohus län"])
        self.assertEqual(gz.plac_parts("Dagsberg (E) Tångstad"), ["Tångstad", "Dagsberg (E)"])
        self.assertEqual(gz.plac_parts("Stadsförsamlingen (K), Karlskrona"), ["Karlskrona Stadsförsamlingen"])
        self.assertEqual(gz.plac_parts("Sala stad."), ["Sala stad."])
        self.assertEqual(gz.plac_parts("Halsingborg, Malmohus"), ["Helsingborg", "Malmohus"])
        self.assertEqual(gz.plac_parts("Hälsingborgs Maria"), ["Helsingborgs Maria"])

    def test_written_short_or_old(self):
        g = tiny_gazetteer()
        g.parishes["Valdshult"] = {}
        g._index()
        self.assertEqual(g.parish("Källeryd sn"), "Källeryd")
        self.assertEqual(g.parish("Källeryd Stadsf."), "Källeryd")
        self.assertEqual(g.parish("Valdshult (Waldshult)"), "Valdshult")
        self.assertEqual(g.parish_rule("Valdshult (Waldshult)", strict=True), (None, ""))
        self.assertEqual(g.loose_parish("Adelöf"), ("Adelöv", "parish, old spelling"))
        self.assertEqual(g.loose_parish("Kalleryd"), ("Källeryd", "parish, letters lost"))
        self.assertEqual(g.explain_plac("Mjölarp, Adelöf (F)")[0], "Adelöv/Mjölarp")
        self.assertEqual(gz.old_spelling("Jerfsö"), gz.old_spelling("Järvsö"))
        self.assertNotEqual(gz.old_spelling("Hagstad"), gz.old_spelling("Hogstad"))

    def test_namesake_in_another_county(self):
        g = tiny_gazetteer()
        g.parishes["Haga"] = {"wikidata": "Q10515877"}        # Haga in Uppland
        g._index()
        self.assertEqual(g.parish("Haga (Stockholms län)"), "Haga")
        self.assertIsNone(g.parish("Haga (Västra Götalands län)"))
        for plac in ("Göteborgs Haga, Göteborg och Bohus län", "Haga, Göteborg"):
            self.assertEqual(g.explain_plac(plac)[0], "parish:Haga (Västra Götalands län)")
        self.assertEqual(g.explain_plac("Haga, Stockholms län")[0], "parish:Haga")

    def test_degenitive(self):
        self.assertEqual(gz.degenitive("Källeryds"), "Källeryd")
        for own in ("Linköpings S:t Lars", "S:t Hans", "Degerfors", "Fors", "Foss", "Linderås", "Gränna"):
            self.assertEqual(gz.degenitive(own), own)
        self.assertEqual(gz.archive_alias("Fors kyrkoarkiv"), "Fors")

    def test_written_parish(self):
        g = tiny_gazetteer()
        w = g.written_parish
        self.assertEqual(w("ibm", "Källeryd"), ("Källeryd", "home parish (word for it)"))
        self.assertEqual(w("Adelöf v.", "Källeryd")[0], "Adelöv")             # stray letter dropped
        self.assertEqual(w("Källers", "Källeryd"), ("Källeryd", "home parish misread"))
        self.assertEqual(w("Kälteryd", "Adelöv"), ("Källeryd", "gazetteer parish misread"))
        self.assertEqual(w("Jönköping", "Källeryd"), ("Jönköping", "town"))
        self.assertEqual(w("Hagelstorp", "Källeryd")[0], "Källeryd")         # a farm of home
        self.assertEqual(w("Hagelstorp", "Adelöv")[0], "")                   # a farm elsewhere: no birthplace
        self.assertEqual(w("Tuna", "Bergshammar")[0], "Tuna (Södermanlands län)")   # the namesake in home's county
        self.assertEqual(w("förs.", "Källeryd")[0], "")

    def test_namesake_in_another_parish(self):
        g = tiny_gazetteer()
        # an unknown name after the farm may be its parish: no guess elsewhere
        self.assertEqual(g.resolve_plac("Hagelstorp, Okändby, Älvsborgs, Västergötland, Sweden"),
                         (None, ""))
        # a county letter, a misspelt parish, a kommun or another place of the
        # same parish may follow it
        self.assertEqual(g.resolve_plac("Hagelstorp, Källeryd (F)")[0], "Källeryd/Hagelstorp")
        self.assertEqual(g.resolve_plac("Hagelstorp, Källaryd, Jönköpings län")[0],
                         "Källeryd/Hagelstorp")
        self.assertEqual(g.resolve_plac("Göhestra, Gislaveds kommun")[0], "Källeryd/Göhestra")
        self.assertEqual(g.explain_plac("Göhestra, Källeryd (F)")[1:3], ("place name", "parish name"))

    def test_moves_and_regions(self):
        self.assertEqual(gz.plac_parts("fr. Aronsdal, Byn t. Gården, Socknen"), ["Gården", "Socknen"])
        self.assertEqual(gz.plac_parts("fr. Byn t. Socknen"), ["Socknen"])
        # MyHeritage's bracket style, no commas
        self.assertEqual(gz.plac_parts("Byn (Gatan 1) (Orts Kommun) (Skåne Län) Skåne Sverige"
                                       " (Kyrkobokförd Socknen)"),
                         ["Gatan 1", "Byn", "Socknen", "Orts Kommun", "Skåne Län", "Skåne", "Sverige"])
        self.assertEqual(gz.plac_parts("Socknen (Orts Kommun) (Skåne Län) Skåne Sverige")[0], "Socknen")
        self.assertEqual(gz.plac_parts("Källeryd (F)"), ["Källeryd (F)"])   # a county letter stays

    def test_parish_in_another_county(self):
        """A gazetteer parish whose county (by the parish list) is not the
        one written after it is no match: the village of that name is."""
        from sg.records import parish_names
        from tests.test_parish_names import names
        saved, parish_names._DEFAULT = parish_names._DEFAULT, names()
        try:
            d = Path(tempfile.mkdtemp())
            (d / "parishes.toml").write_text('["Haurida"]\nlat = 57.9\nlon = 14.5\n'
                                             '["Adelöv"]\nlat = 58.0\nlon = 14.6\n', encoding="utf-8")
            (d / "places.toml").write_text('["Adelöv/Haurida"]\nname = "Haurida"\nparish = "Adelöv"\n'
                                           'lat = 58.1\nlon = 14.6\n', encoding="utf-8")
            g = gz.Gazetteer(d)
            self.assertEqual(g.explain_plac("Haurida, Östergötlands län")[0], "Adelöv/Haurida")
            self.assertEqual(g.explain_plac("Haurida, Adelöv, Östergötlands län")[0], "Adelöv/Haurida")
            self.assertEqual(g.explain_plac("Haurida, Jönköpings län")[0], "parish:Haurida")
            self.assertEqual(g.explain_plac("Haurida")[0], "parish:Haurida")
        finally:
            parish_names._DEFAULT = saved

    def test_parish_list_fallback(self):
        """No gazetteer parish in the string: the full parish list names one
        (parish_names), with the same reading as volumes.normalise."""
        from sg.records import parish_names
        from tests.test_parish_names import names
        saved, parish_names._DEFAULT = parish_names._DEFAULT, names()
        try:
            g = gz.Gazetteer(root=self.tmp) if hasattr(self, "tmp") else gz.Gazetteer.__new__(gz.Gazetteer)
            g.parishes, g.places, g.plac_map = {}, {}, {}
            g._index()
            self.assertEqual(g.explain_plac("Byn (Gatan 1) (Burlöv Kommun) (Skåne Län) Skåne Sverige"
                                            " (Kyrkobokförd Burlöv)")[:2], ("parish:Burlöv", "parish list"))
            self.assertEqual(g.explain_plac("Haurida, Aneby, Jönköpings län")[0], "parish:Haurida")
            # a lone name, when no farm of the gazetteer takes it
            self.assertEqual(g.explain_plac("Högalid")[:2], ("parish:Högalid", "parish list, lone name"))
            self.assertEqual(g.explain_plac("Ystad, Skåne")[:2], (None, "town (geocoded in the store)"))
            self.assertEqual(g.resolve_plac("Ystad, Skåne"), (None, ""))
            # an institution in a town is the town
            self.assertEqual(g.explain_plac("Ystads Lasarett"), (None, "town (geocoded in the store)", "", "Ystad"))
            self.assertEqual(g.explain_plac("Ystad BB")[3], "Ystad")
        finally:
            parish_names._DEFAULT = saved
        for x in ("Jönköpings län", "Älvsborgs", "Västergötland", "Sweden", "Göteborgs och Bohus"):
            self.assertTrue(gz.region(x), x)
        self.assertFalse(gz.region("Källeryd"))
        self.assertEqual(gz.drop_county_code("Lane-Ryr (O)"), "Lane-Ryr")

    def test_known_prefix(self):
        g = tiny_gazetteer()
        g.add_place("Källeryd", "Skogs rote", kind="rote")
        g.add_place("Källeryd", "Hjulshult")
        g.add_place("Källeryd", "Göhestra Västergård")
        self.assertEqual(g.place("Källeryd", "Skogs Hjulshult"), "Källeryd/Hjulshult")
        self.assertEqual(g.place("Källeryd", "Eller Skog Hjulshult"), "Källeryd/Hjulshult")
        self.assertIsNone(g.split_known("Källeryd", "Göhestra Västergård"))   # a part, not a farm
        self.assertIsNone(g.split_known("Källeryd", "Göhestra Hagelstorp"))   # Göhestra lies in it
        g.add_place("Källeryd", "Näs"); g.add_place("Källeryd", "Näs Hagelstorp", checked=True)
        self.assertEqual(g.add_written("Källeryd", "Näs Hagelstorp"), "Källeryd/Näs Hagelstorp")
        pid = g.add_written("Källeryd", "Skogs Hjulshult")
        self.assertEqual((pid, g.places[pid]["within"]), ("Källeryd/Hjulshult", "Källeryd/Skogs rote"))

    def test_coords_fall_back(self):
        g = tiny_gazetteer()
        self.assertEqual(g.coords("Källeryd/Hagelstorp")[2], "farm")
        self.assertEqual(g.coords("Källeryd/Göhestra")[:3], (57.37, 13.65, "village"))   # the village it lies in
        del g.places["Källeryd/Hagelstorp"]["lat"]
        self.assertEqual(g.coords("Källeryd/Göhestra")[2], "parish")     # no point anywhere: the parish's


class Abroad(unittest.TestCase):
    """Place strings outside Sweden: read by country, never by the Swedish
    parish rules (public place names only)."""

    def test_country(self):
        cases = {"Moss, Østfold, Norge": "no", "Omaha,Douglas,NE": "us", "Albany, NY": "us",
                 "USA": "us", "Nordamerika": "us", "Chicago? Nord Amerika": "us",
                 "Manchester, Ct": "us", "Belgien": "be", "Salhus, Hordaland": "no",
                 "Føns Sogn, Odense Amt": "dk,no", "Tjølling": "dk,no",
                 "Halmstad, Hallands län, Sverige": "se",
                 "Lunda, Södermanland, Schweiz": "se",      # a Swedish province wins
                 "Finland, Uusikylä, Inkeri": "ru",         # a historical region wins
                 "Dädesjö, Uppvidinge": "", "Gården, Ore": "", "Ny": "", "Torpet, Amerika, Källeryd": ""}
        for plac, code in cases.items():
            self.assertEqual(gz.country(gz.plac_parts(plac)), code, plac)

    def test_no_swedish_parish_abroad(self):
        g = tiny_gazetteer()
        self.assertEqual(g.explain_plac("Hagelstorp, Jönköpings län")[0], "Källeryd/Hagelstorp")
        for plac in ("Hagelstorp, Iowa, USA", "Källeryd, NE", "Källeryd, Norge"):
            pid, rule, *_ = g.explain_plac(plac)
            self.assertIsNone(pid, plac)
            self.assertTrue(rule.startswith("abroad"), plac)

    def test_geocode_search_names(self):
        from sg.records import geocode
        names = lambda **p: geocode._names(dict(parish="X", **p))
        self.assertEqual(names(name="St. Bergby"),
                         [("St. Bergby", True), ("Stora Bergby", True), ("Bergby", False)])
        self.assertIn(("Prästgården", True), names(name="Prestgården"))
        self.assertIn(("Sävsjömåla", True), names(name="Säfsjömåla"))
        self.assertEqual(names(name="Lilla Ek"), [("Lilla Ek", True), ("Ek", False)])   # not "Lilla"
        # a variant naming the prefixless farm keeps it whole
        self.assertIn(("Bergby", True), names(name="St. Bergby", variants=["Bergby"]))
        self.assertIn(("Uppby", False), names(name="Uppby Nygård"))

    def test_geocode_answers_are_saved_along_the_way(self):
        from sg.records import geocode
        path = Path(tempfile.mkdtemp()) / "geocode.json"
        cache = geocode.Cache(path)
        with mock.patch.object(geocode, "_get", lambda *a, **k: "[]"), \
                mock.patch.object(geocode, "OFFLINE", [False]):
            for i in range(cache.KEEP + 1):
                self.assertEqual(path.exists(), i >= cache.KEEP)
                geocode.nominatim(cache, f"Exempelby {i}")
        self.assertEqual(len(geocode.Cache(path).d), cache.KEEP)        # the last one waits for its turn

    def test_geocode_offline(self):
        from sg.records import geocode
        cache = geocode.Cache(Path(tempfile.mkdtemp()) / "geocode.json")
        cache.d = {
            "osm:Omaha, Douglas, Nebraska|us|None": [dict(name="Omaha", type="city", lat=41.26, lon=-95.94,
                                                          osm="relation/1")],
            "osm:West Hartford, Connecticut|us|None": [dict(name="West Hartford", type="town", lat=41.76,
                                                            lon=-72.74, osm="relation/2")],
            "osm:Nord|us|None": [dict(name="Nord", type="town", lat=40.0, lon=-80.0, osm="node/5")],
            "osm:USA|us|None": [dict(name="United States", type="country", lat=39.8, lon=-98.6,
                                     osm="relation/6")],
            "osm:Norway|no|None": [dict(name="Norge", type="country", lat=64.5, lon=11.5, osm="relation/3")],
            "osm:Føns, Odense|dk,no|None": [dict(name="Føns", type="village", lat=55.43, lon=9.88,
                                                 osm="node/4")],
            "osm:Kuusamo|fi|None": [dict(name="Kuusamo", type="town", lat=65.96, lon=29.19, osm="relation/7")],
            "osm:Pohja|fi|None": [dict(name="Raasepori", type="town", lat=60.0, lon=23.5, osm="relation/8",
                                       names=["Raasepori", "Raseborg", "Pohja"])],
            "osm:Alakylä, Kuusamo|fi|None": [],
            "osm:Alakylä|fi|(65.96, 29.19)": [dict(name="Alakylä", type="peak", lat=65.9, lon=29.1, osm="node/9")],
            "osm:Ylävaara|fi|(65.96, 29.19)": [dict(name="Ylävaara", type="peak", lat=66.0, lon=29.3,
                                                     osm="node/10")],
            "osm:Ylävaara|fi|(60.0, 23.5)": []}
        from sg.records import geonames
        from sg.records import parish_names as pn
        old, old_fi, old_gn = geocode.OFFLINE[0], pn._FI, dict(geonames._DUMPS)
        geo = lambda gid, name, code, lat, lon, alt="": "\t".join(
            [gid, name, name, alt, str(lat), str(lon), "P", code] + [""] * 11)
        geonames._DUMPS["fi"] = geonames.Dump("fi", lines=[
            geo("1", "Kotikylä", "PPL", 66.2, 28.2), geo("2", "Kotikylä", "HLL", 66.01, 28.01),
            geo("3", "Kotikylä", "PPL", 61.0, 23.0), geo("4", "Rantala", "HSE", 66.05, 28.1, "Rantalan talo")])
        geocode.OFFLINE[0] = True
        row = lambda q, kind, label, aliases="", lat="", lon="", succ="": dict(
            qid=q, kind=kind, label=label, label_sv="", aliases=aliases, lat=lat, lon=lon, succ=succ)
        pn._FI = pn.FinnishParishes(rows=[row("Q1", "kunta", "Uusikunta", "Vanhakylä|Uudenkunnan kunta", "66.0", "28.0"),
                                          row("Q2", "entinen kunta", "Ennen", succ="Q1")])
        cache.d["osm:Ylävaara|fi|(66.0, 28.0)"] = [dict(name="Ylävaara", type="hill", lat=66.1, lon=28.1,
                                                         osm="node/11")]
        try:
            self.assertEqual(geocode.locality(cache, "Omaha,Douglas,NE")[4], "Omaha")
            self.assertEqual(geocode.locality(cache, "Fairview Cemetary, West Hartford, Conneticut, U.S.A.")[4],
                             "West Hartford")                # misspelt state
            self.assertEqual(geocode.locality(cache, "Norge")[2], "country")
            self.assertEqual(geocode.locality(cache, "Føns Sogn, Odense Amt")[4], "Føns")
            self.assertEqual(geocode.locality(cache, "Nord Amerika")[2], "country")   # not a town "Nord"
            self.assertIsNone(geocode.locality(cache, "Danmark"))   # not in the cache: nothing, offline
            self.assertEqual(geocode.locality(cache, "Finland, Kuusamo, Alakylä")[:3], (65.9, 29.1, "village"))
            # the hill a village is named after, near the municipality found or the tree's towns
            self.assertEqual(geocode.near_anchor(cache, "Finland, Ylävaara", [(60.0, 23.5), (65.96, 29.19)])[2],
                             "village")
            self.assertIsNone(geocode.near_anchor(cache, "Finland, Ylävaara", [(60.0, 23.5)]))
            self.assertEqual(geocode.locality(cache, "Finland, Pohja")[4], "Raasepori")   # by its old name
            # a Finnish parish by an old name or a kind word; a former one at its successor's point
            self.assertEqual(geocode.locality(cache, "Finland, Vanhakylä")[2:],
                             ("parish", "wikidata:Q1", "Uusikunta", "Uusikunta"))
            self.assertEqual(geocode.locality(cache, "Uudenkunnan kunta, Finland")[3], "wikidata:Q1")
            self.assertEqual(geocode.locality(cache, "Finland, Ennen")[:2], (66.0, 28.0))
            self.assertEqual(geocode.locality(cache, "Finland, Uusikunta, Ylävaara")[2:],
                             ("village", "osm:node/11", "Ylävaara", "Uusikunta"))
            # the broadest parish named: a house may share another parish's name
            self.assertEqual(geocode.locality(cache, "Ennen, Uusikunta, Finland")[3], "wikidata:Q1")
            self.assertEqual(geocode.locality(cache, "Uusikunta, Ennen, Finland")[3], "wikidata:Q2")
            # the GeoNames dump: a village before a hill of its name, within the box; a house
            self.assertEqual(geocode.locality(cache, "Finland, Uusikunta, Kotikylä")[2:],
                             ("village", "geonames:1", "Kotikylä", "Uusikunta"))
            self.assertEqual(geocode.locality(cache, "Rantala, Vanhakylä, Finland")[2:4], ("farm", "geonames:4"))
            # near the tree's towns only when they agree on one place
            two = [(66.0, 28.0), (61.0, 23.0)]
            self.assertIsNone(geocode.near_anchor(cache, "Finland, Lappland, Kotikylä", two, dump_only=True))
            self.assertEqual(geocode.near_anchor(cache, "Finland, Lappland, Rantala", two, dump_only=True)[3],
                             "geonames:4")
            # a misspelt parish: one letter dropped or two swapped, not one for another, nor a village's name
            self.assertEqual(geocode.locality(cache, "Finland, Uusikutna")[3], "wikidata:Q1")
            self.assertEqual(pn.finnish().find("Uusiknta", loose=True)["qid"], "Q1")
            self.assertIsNone(pn.finnish().find("Uusikanta", loose=True))
            pn._FI.index[pn._FI.key("Kotikyä")] = ["Q1"]          # a village is never a misspelt parish
            self.assertIsNone(geocode.locality(cache, "Finland, Kotikylä"))     # left for near_anchor
            # a county alone is not a town: not searched (Uppsala, a kommun too, would be)
            cache.d["osm:Älvsborg|se|None"] = [dict(name="Älvsborg", type="village", lat=65.0, lon=21.0,
                                                    osm="node/12")]
            self.assertIsNone(geocode.locality(cache, "Byn, Älvsborg, Sverige"))
            near_hill = [(65.8, 27.8), (66.4, 28.4)]     # the hill near one, the village near the other
            self.assertEqual(geocode.near_anchor(cache, "Finland, Kotikylä", near_hill, dump_only=True)[3],
                             "geonames:1")
        finally:
            geocode.OFFLINE[0], pn._FI = old, old_fi
            geonames._DUMPS.clear()
            geonames._DUMPS.update(old_gn)


class PlacesRules(unittest.TestCase):
    """places_rules.py: the per-string trace must agree with resolve_plac."""

    def test_trace_agrees(self):
        from sg.views import places_rules
        g = tiny_gazetteer()
        g.add_place("Källeryd", "Hjulshult", variants=["Hjulsholt Skatte"])
        cases = {"Sörgården, Göhestra, Hagelstorp, Källeryd, Jönköpings län": "place name",
                 "Hjulsholt, Källeryd": "variant without jordnatur",
                 "Hjulsholt Skatte, Källeryd": "place variant",
                 "Hagelstorp, Jönköpings län, Sverige": "unique village name",
                 "Okänd, Källeryds församling": "parish only (farm part unknown)",
                 "West Hartford, Connecticut, USA": "abroad (us, geocoded in the store)",
                 "Okänd, Ingenstans": "unresolved"}
        for plac, rule in cases.items():
            pid, how, *_ = places_rules.explain_plac(g, plac)
            self.assertEqual(pid, g.resolve_plac(plac)[0], plac)
            self.assertEqual(how, rule, plac)
        self.assertEqual(places_rules.parish_how(g, "Källeryds församling"),
                         ("Källeryd", "parish, genitive s dropped"))

    def test_page(self):
        from sg.views import places_rules
        page = places_rules.generic_html()
        self.assertNotIn("error:", page)
        d = Path(tempfile.mkdtemp())
        data = places_rules.data_html(tiny_gazetteer(), dict(
            plac_map=d / "none.toml", errata=d / "none.toml", volume_refs=d / "none.csv",
            store=d / "none.sqlite"))
        self.assertIn("No tree store yet", data)


class Stays(unittest.TestCase):
    def items(self):
        e = lambda place, date, y0, y1: dict(place=place, date=date, y0=y0, y1=y1)
        return [e("Groröd", "BET 1854 AND 1860", 1854, 1860)] + \
            [e("Groröd", "BET 1861 AND 1867", 1861, 1867)] * 3 + \
            [e("Röd", "BET 1861 AND 1867", 1861, 1867),
             e("Kuröd", "BET 1861 AND 1867", 1861, 1867),
             e("Munkebo rote", "BET 1870 AND 1882", 1870, 1882),
             e("Möjered", "BET 1870 AND 1882", 1870, 1882),
             e("Mjölarp", "BET 9 NOV 1901 AND 1907", 1901, 1907),
             e("Mjölarp", "BET 1901 AND 1909", 1901, 1909)]

    def test_aggregate(self):
        st = {s["key"]: s for s in stays.aggregate(self.items(), key=lambda i: i["place"])}
        self.assertEqual((st["Groröd"]["y0"], st["Groröd"]["y1"], st["Groröd"]["n"]), (1854, 1867, 4))
        self.assertEqual(st["Röd"]["group"], "1861–1867")
        self.assertIsNone(st["Groröd"]["group"])
        self.assertTrue(st["Mjölarp"]["dated"])
        self.assertEqual(st["Mjölarp"]["label"], "BET 9 NOV 1901 AND 1907")

    def test_farm_before_district(self):
        agg = stays.aggregate(self.items(), key=lambda i: i["place"])
        out = stays.drop_general(agg, lambda k: "P", lambda k: k.endswith(" rote"))
        keys = [s["key"] for s in out]
        self.assertNotIn("Munkebo rote", keys)
        self.assertEqual([a["key"] for a in next(s for s in out if s["key"] == "Möjered")["also"]],
                         ["Munkebo rote"])

    def test_touching_is_not_overlap(self):
        e = lambda place, y0, y1: dict(place=place, date=f"BET {y0} AND {y1}", y0=y0, y1=y1)
        agg = stays.aggregate([e("Kallebäcken", 1901, 1907), e("(parish)", 1907, 1935)],
                              key=lambda i: i["place"], gap=0)
        out = stays.drop_general(agg, lambda k: "P", lambda k: k == "(parish)")
        self.assertEqual(len(out), 2)


class FarInParish(unittest.TestCase):
    def test_village_far_in_a_large_parish(self):
        """A village 90 km from its parish's point is taken when it is the only
        village of the name within PARISH_KM; with two, the parish stays."""
        from sg.records import geocode, geonames
        from sg.records import parish_names as pn
        row = lambda gid, name, lat, lon: "\t".join([gid, name, name, "", str(lat), str(lon), "P", "PPL"] + [""] * 11)
        saved_d, saved_fi = dict(geonames._DUMPS), pn._FI
        self.addCleanup(lambda: (geonames._DUMPS.clear(), geonames._DUMPS.update(saved_d),
                                 setattr(pn, "_FI", saved_fi)))
        pn._FI = pn.FinnishParishes(rows=[dict(qid="Q1", kind="kunta", label="Isokunta", label_sv="", aliases="",
                                               lat="67.4", lon="26.6", succ="")])
        geonames._DUMPS["fi"] = geonames.Dump("fi", lines=[row("1", "Kaukokylä", 67.16, 28.63),
                                                           row("2", "Kaksi", 67.0, 28.0), row("3", "Kaksi", 67.9, 25.0)])
        cache = geocode.Cache(Path(tempfile.mkdtemp()) / "c.json")
        old, geocode.OFFLINE[0] = geocode.OFFLINE[0], True
        self.addCleanup(lambda: geocode.OFFLINE.__setitem__(0, old))
        hit = geocode._finnish_parish(cache, ["Kaukokylä", "Isokunta"])
        self.assertEqual(hit[3:], ("geonames:1", "Kaukokylä", "Isokunta"))
        self.assertEqual(geocode._finnish_parish(cache, ["Kaksi", "Isokunta"])[3], "wikidata:Q1")
        hit = geocode._finnish_parish(cache, ["Isokunta", "Lapinkylä", "Kaukokylä"])     # parish written first
        self.assertEqual(hit[3], "geonames:1")


class MapNames(unittest.TestCase):
    def test_latin_name(self):
        """A map hit is shown in Latin letters: its own name, else one of its
        other names that fits what was written, else as written."""
        from sg.records import geocode
        self.assertEqual(geocode._latin_name({"name": "Sturkö"}, "Sturkoe"), "Sturkö")
        self.assertEqual(geocode._latin_name({"name": "Лемболово", "names": ["Lempaala", "Лемболово"]},
                                             "Lempaala"), "Lempaala")
        self.assertEqual(geocode._latin_name({"name": "Москва"}, "Moskva"), "Moskva")

    def test_russian_name_in_cyrillic(self):
        """A transliterated Russian name is searched in Cyrillic, and the hit
        fits only when one of its names is that spelling."""
        from sg.records import geocode
        for latin, cyr in (("Kuoloyarvi", "Куолоярви"), ("Zelenoborsky", "Зеленоборский"),
                           ("Nikolay", "Николай"), ("Vyborg", "Выборг")):
            self.assertEqual(geocode._cyrillic(latin), cyr)
        cache = geocode.Cache(Path(tempfile.mkdtemp()) / "c.json")
        cache.d["osm:Куолоярви|ru|None"] = [
            dict(name="Куолоярви", names=["Vanha Salla"], type="hamlet", lat=66.97, lon=29.25, osm="node/1"),
            dict(name="Куолаярви", type="lake", lat=66.94, lon=29.6, osm="way/2")]
        old, geocode.OFFLINE[0] = geocode.OFFLINE[0], True
        self.addCleanup(lambda: geocode.OFFLINE.__setitem__(0, old))
        hits = geocode._in_cyrillic(cache, "Kuoloyarvi")
        self.assertEqual([h["osm"] for h in hits], ["node/1"])
        self.assertTrue(geocode._hit_fits(hits[0], "Kuoloyarvi"))

    def test_finnish_name_across_the_border(self):
        """A Finnish village of a ceded parish is found in Cyrillic near the
        people's places, the one of exactly that name."""
        from sg.records import geocode
        for fi, cy in (("Sotkajärvi", "Соткаярви"), ("Kylä", "Кюля"), ("Äkäslompolo", "Экясломполо")):
            self.assertEqual(geocode._finnish_cyrillic(fi), cy)
        cache = geocode.Cache(Path(tempfile.mkdtemp()) / "c.json")
        cache.d["osm:Соткаярви|ru|(66.83, 28.67)"] = [
            dict(name="Соткаярви", type="water", lat=67.15, lon=29.54, osm="way/1"),
            dict(name="Соткаярвинен", type="water", lat=67.0, lon=29.0, osm="way/2")]
        old, geocode.OFFLINE[0] = geocode.OFFLINE[0], True
        self.addCleanup(lambda: geocode.OFFLINE.__setitem__(0, old))
        self.assertEqual(geocode.near_ceded(cache, "Sotkajärvi", [(66.83, 28.67)], 50),
                         (67.15, 29.54, "village", "osm:way/1", "Sotkajärvi", ""))


class Municipality(unittest.TestCase):
    def test_village_takes_its_municipality(self):
        """A village from the dump names the kunta it lies in, one from the map
        the kunta of the nearest dump place; Sweden and a parish found keep theirs."""
        from sg.records import geocode, geonames
        row = lambda gid, name, code, lat, lon, adm: "\t".join(
            [gid, name, name, "", str(lat), str(lon), "P", code, "FI", "", "19", "194", adm] + [""] * 6)
        d = geonames.Dump("fi", lines=[row("9", "Uusikunta", "ADM3", 66.0, 28.0, "732"),
                                       row("1", "Kotikylä", "PPL", 66.2, 28.2, "732")])
        saved = dict(geonames._DUMPS)
        self.addCleanup(lambda: (geonames._DUMPS.clear(), geonames._DUMPS.update(saved)))
        geonames._DUMPS["fi"] = d
        self.assertEqual(d.municipality("geonames:1", (0, 0)), "Uusikunta")
        self.assertEqual(d.municipality("osm:node/5", (66.21, 28.21)), "Uusikunta")
        self.assertEqual(d.municipality("osm:node/5", (61.0, 23.0)), "")          # nothing near
        hit = (66.21, 28.21, "village", "osm:node/5", "Mäki", "")
        self.assertEqual(geocode.in_municipality(hit, "fi")[5], "Uusikunta")
        self.assertEqual(geocode.in_municipality(hit, "se")[5], "")
        self.assertEqual(geocode.in_municipality((*hit[:5], "Ennen"), "fi")[5], "Ennen")


class PlaceStore(unittest.TestCase):
    def test_import_links_events(self):
        from sg.store import place_store
        from sg.store import tree_store
        d = Path(tempfile.mkdtemp())
        # A throwaway family.toml, so the test needs no private files.
        (d / "family.toml").write_text(f'data_dir = "{d}"\n', encoding="utf-8")
        old = os.environ.get("FAMILY_CONFIG")
        os.environ["FAMILY_CONFIG"] = str(d / "family.toml")
        self.addCleanup(lambda: os.environ.__setitem__("FAMILY_CONFIG", old) if old is not None
                        else os.environ.pop("FAMILY_CONFIG", None))
        s = tree_store.Store(d / "tree.sqlite")
        self.addCleanup(s.db.close)
        s.db.execute("insert into event (owner, tag, date, place, extra, origin) values "
                     "('I1','BIRT','1 JAN 1900','Göhestra, Hagelstorp, Källeryd','[]','import:t')")
        s.db.execute("insert into event (owner, tag, date, place, extra, origin) values "
                     "('I1','RESI','BET 1901 AND 1909','', ?, 'import:t')",
                     ('[{"tag":"ADDR","value":"","sub":[{"tag":"ADR1","value":"Mjölarp","sub":[]},'
                      '{"tag":"CITY","value":"Adelöv","sub":[]}]}]',))
        # a parish the gazetteer lacks, read from the full parish list
        s.db.execute("insert into event (owner, tag, date, place, extra, origin) values "
                     "('I1','DEAT','1 JAN 1960','Byn (Gatan 1) (Burlöv Kommun) (Skåne Län) Skåne "
                     "Sverige (Kyrkobokförd Burlöv)','[]','import:t')")
        # a name written with its parish and bare: the bare one goes with it, unless
        # it names another county
        for tag, plac in (("CHR", "Vallby, Adelöv, Jönköpings län"), ("BURI", "Vallby, Jönköpings län, Sverige"),
                          ("EMIG", "Vallby, Kalmar län")):
            s.db.execute("insert into event (owner, tag, date, place, extra, origin) values "
                         "('I1', ?, '1900', ?, '[]', 'import:t')", (tag, plac))
        s.db.commit()
        from sg.records import geocode
        from sg.records import parish_names
        from tests.test_parish_names import names
        saved, parish_names._DEFAULT = parish_names._DEFAULT, names()
        self.addCleanup(lambda: setattr(parish_names, "_DEFAULT", saved))
        geocode.OFFLINE[0] = True
        r = place_store.import_places(s, "test", gaz=tiny_gazetteer(), offline=True)
        links = dict(s.db.execute("select tag, place_id from event").fetchall())
        self.assertEqual(links, {"BIRT": "Källeryd/Göhestra", "RESI": "Adelöv/Mjölarp",
                                 "DEAT": "parish:Burlöv", "CHR": "parish:Adelöv", "BURI": "parish:Adelöv",
                                 "EMIG": None})
        self.assertEqual(r["places"], 3)
        mapped = {row[2]: row[8:10] for row in place_store.events_with_coords(s)}
        self.assertEqual(mapped["DEAT"], (55.6, 13.1))     # the list's point, via its own place row

    def test_the_clock_keeps_the_phases_worth_reading(self):
        from sg.store import place_store
        c = place_store.Clock()
        c.phases = {"link events": 1844.0, "municipalities": 0.4}
        self.assertEqual(c.said(), {"seconds, link events": 1844.0})

    def test_the_clock_says_how_far_it_has_come(self):
        """Only while a phase runs long, and with what is left."""
        import io
        import time as t
        from contextlib import redirect_stdout
        from sg.store import place_store
        c = place_store.Clock()
        said = io.StringIO()
        with redirect_stdout(said):
            c.tick(10, 100, "places looked up")          # too soon to say anything
            c.last = t.monotonic() - 60
            c.t = t.monotonic() - 100                    # 100 s for 10 of 100
            c.tick(10, 100, "places looked up")
        self.assertEqual(said.getvalue().strip(), "places looked up: 10 of 100, about 15 min left")

    def test_a_parish_the_gazetteer_holds_without_a_point(self):
        """A town's congregation is in parishes.toml for its archive code,
        with no coordinates: the list's point fills it, so its events are
        not all "not on the map"."""
        from sg.store import place_store, tree_store
        d = Path(tempfile.mkdtemp())
        (d / "family.toml").write_text(f'data_dir = "{d}"\n', encoding="utf-8")
        old = os.environ.get("FAMILY_CONFIG")
        os.environ["FAMILY_CONFIG"] = str(d / "family.toml")
        self.addCleanup(lambda: os.environ.__setitem__("FAMILY_CONFIG", old) if old is not None
                        else os.environ.pop("FAMILY_CONFIG", None))
        g = Path(tempfile.mkdtemp())
        (g / "parishes.toml").write_text('["Burlöv"]\narchive = "SE/XXXA/00002"\n', encoding="utf-8")
        (g / "places.toml").write_text("", encoding="utf-8")
        s = tree_store.Store(d / "tree.sqlite")
        self.addCleanup(s.db.close)
        s.db.execute("insert into event (owner, tag, date, place, extra, origin) values "
                     "('I1','BIRT','1900','Burlövs församling, Skåne län','[]','import:t')")
        s.db.commit()
        from sg.records import geocode, parish_names
        from tests.test_parish_names import names
        saved, parish_names._DEFAULT = parish_names._DEFAULT, names()
        self.addCleanup(lambda: setattr(parish_names, "_DEFAULT", saved))
        geocode.OFFLINE[0] = True
        r = place_store.import_places(s, "test", gaz=gz.Gazetteer(g), offline=True)
        self.assertEqual(r["parish point from the list"], 1)
        mapped = {row[2]: row[8:10] for row in place_store.events_with_coords(s)}
        self.assertEqual(mapped["BIRT"], (55.6, 13.1))

    def test_near_the_peoples_own_places(self):
        """A village name left at a region is looked up near the other places of
        the people who wrote it: the same name, two families, two villages."""
        from sg.records import geocode, geonames
        from sg.store import place_store, tree_store
        d = Path(tempfile.mkdtemp())
        s = tree_store.Store(d / "tree.sqlite")
        self.addCleanup(s.db.close)
        saved = dict(geonames._DUMPS)
        self.addCleanup(lambda: (geonames._DUMPS.clear(), geonames._DUMPS.update(saved)))
        geo = lambda gid, lat, lon: "\t".join([gid, "Kotikylä", "Kotikylä", "", str(lat), str(lon), "P", "PPL"]
                                               + [""] * 11)
        geonames._DUMPS["fi"] = geonames.Dump("fi", lines=[geo("1", 66.2, 28.2), geo("3", 61.0, 23.0)])
        for pid, kind, lat, lon in (("r", "region", 67.7, 26.7), ("near", "town", 66.0, 28.0),
                                    ("far", "town", 61.2, 23.1), ("off", "village", 63.1, 21.6)):
            s.db.execute("insert into place values (?,?,?,null,null,null,null,null,null,?,?,?,'t','[]','{}','t')",
                         (pid, pid, kind, lat, lon, kind))
        s.db.execute("insert into family (id, husb, wife, origin) values ('F1', 'I1', 'I2', 't')")
        for owner, plac, pid in (("I1", "Uusikunta, Finland", "near"), ("F1", "Finland, Lappi, Kotikylä", "r"),
                                 ("I2", "Finland, Lappi, Kotikylä", "r"), ("I9", "Kaukana, Finland", "far"),
                                 ("I9", "Finland, Kotikylä", "r"),
                                 # far from all their places, and one letter off: the village by them
                                 ("I2", "Finland, Kotinkylä", "off")):
            s.db.execute("insert into event (owner, tag, date, place, extra, origin, place_id) "
                         "values (?, 'RESI', '', ?, '[]', 'import:t', ?)", (owner, plac, pid))
        stats = {}
        place_store._near_own(s.db, geocode.Cache(d / "c.json"), "t", stats)
        links = dict(s.db.execute("select place, place_id from event where place like '%kylä'").fetchall())
        self.assertEqual(links, {"Finland, Lappi, Kotikylä": "geonames:1", "Finland, Kotikylä": "geonames:3",
                                 "Finland, Kotinkylä": "geonames:1"})
        self.assertEqual(stats, {"near the people's own places": 4})
        self.assertIsNone(geonames._DUMPS["fi"].near("Kotinkylä", (66.2, 28.2), 5))   # no slip unasked
        pair = geonames.Dump("fi", lines=[geo("5", 66.2, 28.2).replace("Kotikylä", "Kalkiainen")])
        self.assertIsNone(pair.near("Kalliainen", (66.2, 28.2), 5, slip=True))     # one letter for another

    def test_plac_map_to_a_finnish_kunta(self):
        """A string plac_map.toml sends to a Finnish kunta gets the kunta's point."""
        from sg.records import parish_names as pn
        from sg.store import place_store
        saved = pn._FI
        self.addCleanup(lambda: setattr(pn, "_FI", saved))
        pn._FI = pn.FinnishParishes(rows=[dict(qid="Q1", kind="kunta", label="Uusikunta", label_sv="", aliases="",
                                               lat="63.6", lon="27.0", succ="")])
        self.assertEqual(place_store._listed_finnish("wikidata:Q1"),
                         (63.6, 27.0, "parish", "wikidata:Q1", "Uusikunta", "Uusikunta"))
        self.assertIsNone(place_store._listed_finnish("wikidata:Q9"))

    def test_bare_name_lent_by_a_parish_string_abroad(self):
        """Abroad, a string placed at its parish lends each part it names to the
        same name written bare; a Swedish string lends only its finest part."""
        from sg.records import parish_names
        from sg.records import parish_names as pn
        from sg.store import place_store, tree_store
        from tests.test_parish_names import names
        saved, parish_names._DEFAULT = parish_names._DEFAULT, names()
        self.addCleanup(lambda: setattr(parish_names, "_DEFAULT", saved))
        s = tree_store.Store(Path(tempfile.mkdtemp()) / "tree.sqlite")
        self.addCleanup(s.db.close)
        saved_fi = pn._FI
        self.addCleanup(lambda: setattr(pn, "_FI", saved_fi))
        pn._FI = pn.FinnishParishes(rows=[dict(qid="Q2", kind="kunta", label="Isokunta", label_sv="", aliases="",
                                               lat="67.4", lon="26.6", succ="")])
        towns = {"wikidata:Q1": ("Uusikunta", (66.0, 28.0, "parish", "wikidata:Q1", "Uusikunta", "Uusikunta")),
                 "osm:fi": ("Suomi", (64.0, 26.0, "country", "osm:fi", "Suomi", "")),
                 "geonames:7": ("Mäki", (67.1, 28.6, "village", "geonames:7", "Mäki", "Isokunta"))}
        cache = {"Finland, Kylä, Lapinkylä, Uusikunta": ("wikidata:Q1", "town"),
                 "Finland, Lapinkylä": ("osm:fi", "town"),
                 # found at a village in its parish: the other parts go to the parish
                 "Finland, Mäki, Vanhakylä, Isokunta": ("geonames:7", "town"),
                 "Finland, Vanhakylä": ("osm:fi", "town"),
                 "Gården, Byn, Källeryd": ("parish:Källeryd", "parish"), "Byn": (None, "")}
        for plac, (pid, _) in cache.items():
            s.db.execute("insert into event (owner, tag, date, place, extra, origin, place_id) "
                         "values ('I1', 'RESI', '', ?, '[]', 'import:t', ?)", (plac, pid))
        stats = {}
        place_store._same_name(s.db, tiny_gazetteer(), cache, towns, stats)
        links = dict(s.db.execute("select place, place_id from event").fetchall())
        self.assertEqual(links["Finland, Lapinkylä"], "wikidata:Q1")
        self.assertEqual(links["Finland, Vanhakylä"], "wikidata:Q2")
        self.assertIsNone(links["Byn"])


if __name__ == "__main__":
    unittest.main()
