"""
Record creators of a parish (gazetteer.fill_creators, riksarkivet's caption
search), on synthetic data with no network:

    python3 -m unittest tests.test_creators -v
"""
import sys
import tempfile
import unittest
from datetime import date, timedelta
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from sg.common import web  # noqa: E402
from sg.records import gazetteer as gz  # noqa: E402
from sg.records import riksarkivet as ra  # noqa: E402

# Search text -> facet captions, and caption -> one item's reference code.
FACETS = {
    "Ekby häradsrätt": ["Ekby häradsrätts arkiv", "Ekby och Ås häradsrätts arkiv",
                        "Lunds häradsrätts arkiv", "Ekby kyrkoarkiv"],
    "Ekby fögderi": ["Häradsskrivarens i Ekby fögderi arkiv", "Länsstyrelsen. Ekby"],
    "Mark häradsrätt": ["Marks häradsrätts arkiv", "Markaryds häradsrätts arkiv"],
    "Mark fögderi": [],
}
CODES = {"Ekby häradsrätts arkiv": "SE/XLA/00001/A I/1",
         "Ekby och Ås häradsrätts arkiv": "SE/XLA/00002/B/3",
         "Häradsskrivarens i Ekby fögderi arkiv": "SE/XLA/00003/G 1/1",
         "Marks häradsrätts arkiv": "SE/XLA/00004/A/1"}


class FakeRA(ra.Riksarkivet):
    def __init__(self):
        super().__init__()
        self.calls = 0

    def _api(self, text, max, facet=None):
        self.calls += 1
        if facet is None:
            return {"facets": [{"name": "PartOfArchive",
                                "values": [{"value": v} for v in FACETS.get(text, [])]}]}
        cap = facet.split(":", 1)[1]
        return {"items": [{"metadata": {"referenceCode": CODES[cap]}}]} if cap in CODES else {}


def sparql(query):
    rows = {"Q1": "Ekby härad", "Q2": "Ekby härad|Ås härad", "Q4": "Mark härad"}
    return [dict(p=f"http://www.wikidata.org/entity/{q}", harad=h)
            for q, h in rows.items() if f"wd:{q}" in query]


EAD = """<ead xmlns="urn:isbn:1-931666-22-9" xmlns:xlink="http://www.w3.org/1999/xlink"><archdesc>
<c level="series"><did><unitid>SE/XLA/00001/F II</unitid><unittitle>Bouppteckningar
 och arvskiften</unittitle></did>
 <c level="otherlevel" otherlevel="volym"><did><unitid>SE/XLA/00001/F II/1</unitid>
  <unitdate>1690--1720</unitdate><dao xlink:href="https://sok.riksarkivet.se/bildvisning/X0000001"/></did></c>
 <c level="otherlevel" otherlevel="volym"><did><unitid>SE/XLA/00001/F II/2</unitid>
  <unitdate>1721--1750</unitdate><dao xlink:href="https://sok.riksarkivet.se/bildvisning/X0000002"/></did></c>
 <c level="otherlevel" otherlevel="volym"><did><unitid>SE/XLA/00001/F II/3</unitid>
  <unitdate>1751</unitdate></did></c></c>
<c level="series"><did><unitid>SE/XLA/00001/A I a</unitid><unittitle>Domböcker</unittitle></did>
 <c level="otherlevel" otherlevel="volym"><did><unitid>SE/XLA/00001/A I a/1</unitid>
  <unitdate>1700</unitdate></did></c></c>
</archdesc></ead>"""


class ImagedSeries(unittest.TestCase):
    def test_series_with_images(self):
        fake = FakeRA()
        fake._get = lambda code: EAD
        got = fake.imaged_series("SE/XLA/00001")
        self.assertEqual(got, [dict(series="F II", title="Bouppteckningar och arvskiften",
                                    volumes=3, imaged=2, years="1690–1750")])
        self.assertEqual(fake.series_titles("SE/XLA/00001", offline=True)["A I a"], "Domböcker")


class CacheOrder(unittest.TestCase):
    def test_saved_sorted(self):
        import json
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "riksarkivet.json"
            r = ra.Riksarkivet(path)
            r.cache.update({"codes:B": [], "SE/XLA/00002": None, "archive:A": []})
            r.save()
            self.assertEqual(list(json.loads(path.read_text(encoding="utf-8"))),
                             ["SE/XLA/00002", "archive:A", "codes:B"])


class Refusals(unittest.TestCase):
    """A refused code is cached with its date and asked again when that is old."""
    VOLUME, ARCHIVE = "SE/XLA/00009/C/1", "SE/XLA/00009"

    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.dir.cleanup)
        self.path = Path(self.dir.name) / "riksarkivet.json"
        self.asked = []

    def run_once(self, answer=None):
        """One process: load the cache, look up the volume, save."""
        r = ra.Riksarkivet(self.path)

        def get(code):
            self.asked.append(code)
            if isinstance(answer, Exception):
                raise answer
            return answer
        r._get = get
        v = r.volume(self.VOLUME)
        r.save()
        return r, v

    def age(self, days):
        r = ra.Riksarkivet(self.path)
        for c in (self.VOLUME, self.ARCHIVE):
            r.cache[f"refused:{c}"] = (date.today() - timedelta(days=days)).isoformat()
        r.save()

    def test_second_run_asks_nothing(self):
        r, v = self.run_once()
        self.assertIsNone(v)
        self.assertEqual(self.asked, [self.ARCHIVE, self.VOLUME])
        self.assertEqual(r.cache[f"refused:{self.VOLUME}"], date.today().isoformat())
        self.age(ra.REASK_DAYS - 1)
        self.assertIsNone(self.run_once()[1])
        self.assertEqual(len(self.asked), 2)

    def test_asked_again_when_old(self):
        self.run_once()
        self.age(ra.REASK_DAYS)
        r, _ = self.run_once()
        self.assertEqual(len(self.asked), 4)
        self.assertEqual(r.cache[f"refused:{self.VOLUME}"], date.today().isoformat())
        self.age(ra.REASK_DAYS)
        found = EAD.replace("00001/F II/1<", "00009/C/1<")
        r, v = self.run_once(found)
        self.assertEqual(v["images"], "X0000001")
        self.assertNotIn(f"refused:{self.ARCHIVE}", r.cache)

    def test_unreachable_keeps_the_refusal(self):
        self.run_once()
        self.age(ra.REASK_DAYS)
        self.assertIsNone(self.run_once(web.Unreachable("down"))[1])

    def test_undated_counts_from_a_fixed_day(self):
        r = ra.Riksarkivet()
        with mock.patch.object(ra, "date", wraps=date) as today:
            for now, due in ((date(2026, 12, 23), False), (date(2027, 12, 23), True)):
                today.today.return_value = now
                self.assertEqual(r._ask_again(self.VOLUME), due)


class Creators(unittest.TestCase):
    def test_stem(self):
        self.assertEqual(ra.harad_stem("Västbo härad"), "Västbo")
        self.assertEqual(ra.harad_stem("Frösåkers skeppslag"), "Frösåkers")

    def test_creator_archives_by_name(self):
        found = FakeRA().creator_archives("Ekby härad")
        self.assertEqual(sorted(found["court"]), ["Ekby häradsrätts arkiv",
                                                  "Ekby och Ås häradsrätts arkiv"])
        self.assertEqual(found["court"]["Ekby häradsrätts arkiv"], ["SE/XLA/00001"])
        self.assertEqual(list(found["tax"]), ["Häradsskrivarens i Ekby fögderi arkiv"])

    def test_names_harad(self):
        yes = ["Västra häradsrätts arkiv", "Kronofogdens i Tveta, Vista och Mo häraders fögderi arkiv"]
        no = ["Västra Hisings häradsrätts arkiv", "Södra Möre häradsrätts arkiv"]
        self.assertTrue(all(ra.names_harad(c, ra.harad_stem(h)) for c, h in
                            zip(yes, ["Västra härad", "Mo härad"])))
        self.assertFalse(ra.names_harad(no[0], "Västra"))
        self.assertFalse(ra.names_harad(no[1], "Möre"))
        self.assertTrue(ra.SIDE_BODY.match("Ägodelningsrättens vid Ekby häradsrätt arkiv"))
        self.assertFalse(ra.SIDE_BODY.match("Ekby häradsrätts arkiv"))

    def test_genitive_s_but_not_a_longer_name(self):
        found = FakeRA().creator_archives("Mark härad")
        self.assertEqual(list(found["court"]), ["Marks häradsrätts arkiv"])
        self.assertNotIn("tax", found)

    def test_fill_creators(self):
        with tempfile.TemporaryDirectory() as d:
            g = gz.Gazetteer(Path(d))
            g.add_parish("Ekby", wikidata="Q1")
            g.add_parish("Gränsby", wikidata="Q2")             # two härader: left
            g.add_parish("Utan", wikidata="Q3")                # none on Wikidata
            g.add_parish("Hand", harad="Mark härad", court=["SE/XLA/09999"])  # hand edit kept
            fake = FakeRA()
            missing = gz.fill_creators(g, fake, sparql)
            p = g.parishes["Ekby"]
            self.assertEqual(p["harad"], "Ekby härad")
            self.assertEqual(p["court"], ["SE/XLA/00001", "SE/XLA/00002"])
            self.assertEqual(p["tax"], ["SE/XLA/00003"])
            self.assertEqual(g.parishes["Hand"]["court"], ["SE/XLA/09999"])
            self.assertEqual(missing, ["Gränsby", "Utan"])
            calls = fake.calls
            gz.fill_creators(g, fake, sparql, offline=True)     # from the cache
            self.assertEqual(fake.calls, calls)


if __name__ == "__main__":
    unittest.main()
