"""A named volume's parish -> its parish archive, from a small parish list in
the shape of gazetteer/parish_names.tsv. Parish, town and county names and
archive codes are public (made-up codes here); no people."""
import unittest
from unittest import mock

from sg.records import archive_match as A
from sg.records import parish_names as P
from sg.records import volumes


def item(qid, label, archive="", county="", aliases=""):
    return dict(qid=qid, kind="församling", label=label, aliases=aliases, archive=archive,
                county=county, lat="", lon="", succ="", pred="")


ROWS = [
    item("Q1", "Ekeby församling", "SE/VALA/90001", "Östergötlands län"),
    item("Q2", "Ekeby församling", "SE/LLA/90002", "Skåne län"),
    item("Q3", "Ekeby församling", "SE/ULA/90003", "Uppsala län"),
    item("Q4", "Haurida församling", "SE/VALA/90004", "Jönköpings län"),
    item("Q5", "Halmstads församling", "SE/LLA/90005", "Skåne län"),
    item("Q6", "Halmstads församling", "SE/LLA/90006", ""),
    item("Q7", "Haga församling", "SE/GLA/90007", "Västra Götalands län", aliases="Göteborgs Haga församling"),
    item("Q8", "Haga församling", "SE/SSA/90008", "Stockholms län"),
]
KOMMUNER = ["Halmstads kommun", "Göteborgs kommun"]


def names():
    return P.Names(rows=ROWS, kommuner=KOMMUNER)


class Match(unittest.TestCase):
    def setUp(self):
        self.n = names()
        self.county = A.archive_counties(self.n)

    def choose(self, name, letter="", person=()):
        return A.choose(A.candidates(self.n, name, self.county), letter, person)

    def test_one_parish(self):
        self.assertEqual(self.choose("Haurida"), ("SE/VALA/90004", "parish list"))
        self.assertEqual(self.choose("Göteborgs Haga")[0], "SE/GLA/90007")

    def test_namesakes_by_county_letter_or_the_persons_parishes(self):
        """Ekeby is three parishes: the citation's county letter, else the person's other parishes, tells them apart."""
        self.assertEqual(self.choose("Ekeby", A.county_letter("ArkivDigital: Ekeby (E) AI:5"))[0], "SE/VALA/90001")
        self.assertEqual(self.choose("Ekeby", person=["uppsala"])[0], "SE/ULA/90003")
        archive, how = self.choose("Ekeby")
        self.assertIsNone(archive)
        self.assertIn("no county to tell", how)
        self.assertIsNone(self.choose("Ekeby", person=["uppsala", "skåne"])[0])

    def test_town_and_an_archive_without_county(self):
        """A town's name stands for its congregation; with a county letter no
        candidate's county fits, the one archive without a county is taken."""
        archive, how = self.choose("Halmstad", A.county_letter("Halmstad (N) AIIa:7"))
        self.assertEqual(archive, "SE/LLA/90006")
        self.assertIn("without a county", how)

    def test_years_agree(self):
        self.assertTrue(volumes._years_agree("1891-1897", "1895–1905"))
        self.assertFalse(volumes._years_agree("1915-1923", "1901–1913"))
        self.assertTrue(volumes._years_agree("", "1901–1913"))


class FakeRA:
    """Riksarkivet as attach_volumes asks it: no archive by name; one volume per code."""
    cache = {}

    def __init__(self, volumes):
        self.volumes = volumes

    def archive_codes(self, name, offline=False):
        return []

    def volume(self, code, offline=False):
        return self.volumes.get(code)

    def resolve(self, code, offline=False):
        return None

    def image_count(self, v):
        return 10


class Attach(unittest.TestCase):
    def test_parish_list_volume_and_years(self):
        """A named volume the tree leaves without an archive gets the parish
        list's, when Riksarkivet has the volume and its years agree with the
        citation's; otherwise it says why, for the resolution report."""
        def row(person, parish, vol, years, ref=""):
            return dict(person=person, parish=parish, series="A I", vol=vol, years=years, ref_text=ref)
        rows = [row("p1", "Haurida", "5", "1840-1845"), row("p2", "Haurida", "6", "1900-1905"),
                row("p3", "Ekeby", "2", "")]
        ra = FakeRA({"SE/VALA/90004/A I/5": dict(years="1840–1845", note="", viewer="", images="X0000005"),
                     "SE/VALA/90004/A I/6": dict(years="1846–1850", note="", viewer="", images="X0000006")})
        with mock.patch.object(P, "load", names):
            volumes.attach_volumes(ra, rows, {})
        self.assertEqual((rows[0]["ra_code"], rows[0]["code_from"], rows[0]["ra_images"]),
                         ("SE/VALA/90004/A I/5", "parish list", "X0000005"))
        self.assertEqual(rows[1]["ra_code"], "")
        self.assertIn("years differ", rows[1]["ra_status"])
        self.assertIn("no county to tell", rows[2]["ra_status"])


    def test_by_hand_in_the_gazetteer(self):
        """A parish decided by hand in gazetteer/parishes.toml wins over the parish list."""
        class Gaz:
            parishes = {"Ekeby": {"archive": "SE/ULA/90003", "archive_from": "by hand: the Uppland one"}}

            def parish(self, name):
                return name if name in self.parishes else None
        rows = [dict(person="p1", parish="Ekeby", series="A I", vol="2", years="", ref_text="")]
        ra = FakeRA({"SE/ULA/90003/A I/2": dict(years="1800–1810", note="", viewer="", images="X0000002")})
        with mock.patch.object(P, "load", names):
            volumes.attach_volumes(ra, rows, {}, Gaz())
        self.assertEqual((rows[0]["ra_code"], rows[0]["code_from"]),
                         ("SE/ULA/90003/A I/2", "gazetteer, by hand: the Uppland one"))


if __name__ == "__main__":
    unittest.main()
