"""The public rule on a made-up family: open people, placeholders, dates."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sg import public  # noqa: E402

LAST = 1916


def person(pid, name, sex, b=None, d=None, codes=(), br="", dr=""):
    return [pid, name, sex, b, d, list(codes), 3, 2, 5, 1, br, dr, 1 if d else 0, "", len(name.split()[0])]


def tree():
    # gp (1880) x gm (undated, married 1905) -> father (1940), aunt (1912), uncle (1914)
    # father x mother (1945) -> root (1970), brother (1972)
    # great (1850) -> gp; a late spouse of the aunt (1920) with a child (1950)
    people = [
        person("I1", "Root Example", "M", 1970, codes=[""], br="1970"),
        person("I2", "Bo Example", "M", 1940, codes=["F"], br="1940"),
        person("I3", "Cia Sample", "F", 1945, codes=["M"]),
        person("I4", "Erik Example", "M", 1880, 1950, codes=["FF"], br="1880", dr="3 MAR 1950"),
        person("I5", "Gun Sample", "F", None, None, codes=["FM"]),
        person("I6", "Aina Example", "F", 1912, 1990, br="1912"),
        person("I7", "Olle Example", "M", 1914),
        person("I8", "Per Example", "M", 1850, 1910, codes=["FFF"]),
        person("I9", "Late Spouse", "M", 1920),
        person("I10", "Late Child", "F", 1950),
        person("I11", "Brother Example", "M", 1972),
    ]
    fams = [["F1", "I4", "I5", ["I6", "I7", "I2"], 1905, "1905", None],
            ["F2", "I2", "I3", ["I1", "I11"], 1968, "1968", None],
            ["F3", "I8", None, ["I4"], None, "", None],
            ["F4", "I9", "I6", ["I10"], 1948, "1948", None]]
    life = {"I4": [["BIRT", "1880", "Gnosjö", "", None, ""], ["RESI", "1930", "Värnamo", "", None, ""],
                   ["OCCU", "", "", "farmer", None, ""]],
            "I1": [["BIRT", "1970", "x", "", None, ""]]}
    return dict(root="I1", people=people, fams=fams, life=life, refs={"I4": [["v", "1890-1900"], ["w", "1921-1930"]]},
                trees={"I4": ["t"]}, ot={"k": ["x"]}, wt={"I4": "w"}, col={"F": ["#1", "#2"], "FF": ["#3", "#4"]},
                added={"I4": [["note"]]}, moves={}, remarks={}, steps={}, house={},
                rel={"I4": {"I8": ["machine", "read 1890"]}})


class Public(unittest.TestCase):
    def setUp(self):
        self.d = tree()
        self.f = public.family(self.d, LAST)
        self.by = {r.id: r for r in self.f["people"]}
        self.names = {r.name for r in self.f["people"]}

    def test_open_and_estimated(self):
        open_, _ = public.plan(self.d, LAST)
        # gm undated: married 1905 and children born 1912-1940 bound her birth
        self.assertEqual(open_, {"I4", "I5", "I6", "I7", "I8"})

    def test_placeholders(self):
        self.assertEqual(self.f["root"], "x0")
        self.assertEqual(self.by["x0"][1], "Proband")
        labels = sorted(r[1] for r in self.f["people"] if r[0].startswith("x"))
        self.assertEqual(labels, ["Father", "Mother", "Proband"])
        self.assertNotIn("Late Spouse", self.names)
        self.assertNotIn("Brother Example", self.names)   # the proband's sibling is no one's open sibling

    def test_sibling_placeholder(self):
        d = tree()
        d["people"][5][3] = 1925          # the aunt born late: a placeholder sister of open Olle
        f = public.family(d, LAST)
        self.assertIn("A sister", [r[1] for r in f["people"]])
        self.assertNotIn("Aina Example", [r[1] for r in f["people"]])

    def test_dates_and_fields(self):
        erik = self.by["I4"]
        self.assertIsNone(erik.death)
        self.assertEqual(erik.death_date, "AFT 1916")
        self.assertEqual((erik.matches, erik.kits), (0, 0))
        self.assertEqual([e[0] for e in self.f["life"]["I4"]], ["BIRT"])
        self.assertEqual(self.f["refs"]["I4"], [["v", "1890-1900"]])
        self.assertEqual((self.f["trees"], self.f["ot"], self.f["wt"], self.f["added"]), ({}, {}, {}, {}))
        self.assertEqual(public.verify(self.f, LAST), [])

    def test_families(self):
        fams = {f[0]: f for f in self.f["fams"]}
        self.assertEqual(fams["F2"][1:4], ("x1", "x2", ["x0"]))
        self.assertNotIn("F4", fams)
        self.assertIsNone(fams["F2"][4])

    def test_verify_catches(self):
        self.assertTrue(public.verify({"x": ["born 1931"]}, LAST))
        self.assertTrue(public.verify({"x": ["d. 1.3.1950"]}, LAST))
        self.assertEqual(public.verify({"x": ["MH:I1950", 5.7]}, LAST), [])


class Views(unittest.TestCase):
    def test_geography(self):
        tabs = {"t": ["BIRT", "RESI"], "l": ["tree"], "d": [""], "lv": [""], "name": ["Gyllenfors", "Secret Farm"],
                "parish": ["Anderstorp"], "place": ["Gyllenfors", "Secret Farm"]}
        people = [["I4", "Erik Example", "Example", "", "", "FF", 1880, 1950, [1], ""],
                  ["I9", "Late Spouse", "Spouse", "", "", "", 1920, None, [0], ""]]
        row = lambda p, t, y, n: [p, t, 0, y, y, 0, 57.0, 14.0, 0, n, 0, n, str(y), "", "", 2, 1]
        rows = [row(0, 0, 1880, 0), row(0, 1, 1930, 1), row(1, 0, 1920, 1), row(0, 1, 1900, 0)]
        g = public.geography(dict(tabs=tabs, people=people, rows=rows, steps=[[0, 3, 5.0, 0], [0, 1, 2.0, 0]],
                                  ends=[[1, 1930]], col={"FF": ["#1", "#2"]}), {"I4"}, LAST)
        self.assertEqual([p.id for p in g["people"]], ["I4"])
        self.assertEqual((g["people"][0].died, g["people"][0].spouses), (None, []))
        self.assertEqual(len(g["rows"]), 2)
        self.assertEqual(g["tabs"]["name"], ["Gyllenfors"])          # the dropped rows' strings are gone
        self.assertEqual(g["steps"], [(0, 1, 5.0, 0)])
        self.assertEqual(g["ends"], [])
        self.assertEqual(public.verify(g, LAST), [])

    def test_archives(self):
        rows = [{"mh_id": "I4", "event_date": "1890", "years": "1885-1895", "shelf_image": 281, "notes": "n"},
                {"mh_id": "I4", "event_date": "1921", "years": "1920-1925"},
                {"mh_id": "I9", "event_date": "1900"}]
        a = public.archives(dict(rows=rows, parishes=[["Före 1943", {}]], proband="Root"), {"I4"}, LAST)
        self.assertEqual(len(a["rows"]), 1)
        # the shelf image is an image number at Riksarkivet: it stays; notes are free text
        self.assertEqual((a["rows"][0]["shelf_image"], a["rows"][0]["notes"], a["proband"]), (281, "", "Proband"))

    def test_archives_unknown_field(self):
        """A field the archives view has not given a public kind stops the build."""
        with self.assertRaises(SystemExit):
            public.archives(dict(rows=[{"mh_id": "I4", "new_column": "x"}]), {"I4"}, LAST)

    def test_archives_source_span(self):
        """An archive's span in the source's name blanks the name, not the citation."""
        rows = [{"mh_id": "I4", "event_date": "1890", "source_title": "Exempel kyrkoarkiv (1643-1999)",
                 "url": "https://example.org/records-1860-1947"}]
        a = public.archives(dict(rows=rows), {"I4"}, LAST)
        self.assertEqual([(r["event_date"], r["source_title"], r["url"]) for r in a["rows"]], [("1890", "", "")])
        self.assertEqual(public.verify(a, LAST), [])

    def test_archives_late_death(self):
        """An open person who died after the cutoff keeps the earlier citations."""
        rows = [{"mh_id": "I4", "event_date": "1890", "years": "1885-1895", "label": "Anna Example (✻ 1870 † 1930)"},
                {"mh_id": "I4", "event_date": "", "years": "1910-1925", "label": "Anna Example (✻ 1870 † 1930)"}]
        a = public.archives(dict(rows=rows), {"I4"}, LAST)
        self.assertEqual([r["label"] for r in a["rows"]], [f"Anna Example (✻ 1870 † after {LAST})"])
        self.assertEqual(public.verify(a, LAST), [])

    def test_old_maps(self):
        layers = [{"img": "a.jpg", "year": 1688}, {"img": "b.jpg", "year": 1960}]
        by_place = {"P": [{"year": 1640, "image": "R1_00001", "full": "x/y.jpg"}, {"year": 1951}], "Q": [{"year": 1980}]}
        keep, places = public.old_maps(layers, by_place, LAST, "https://viewer/")
        self.assertEqual([m["img"] for m in keep], ["a.jpg"])
        self.assertEqual(places, {"P": [{"year": 1640, "image": "R1_00001", "url": "https://viewer/R1_00001"}]})


if __name__ == "__main__":
    unittest.main()
