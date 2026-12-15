"""Place strings completed with their whole hierarchy from the tree's
other strings (a small hand-made parish list; public place names, no
people; farms are made up)."""
import unittest

from sg.records import gazetteer
from sg.records import parish_names as P
from sg.records import place_hierarchy as H


def item(qid, label, county):
    return dict(qid=qid, kind="församling", label=label, aliases="", archive="", county=county,
                lat="", lon="", succ="", pred="")


ROWS = [item("Q1", "Dädesjö församling", "Kronobergs län"),
        item("Q2", "Källeryds församling", "Jönköpings län"),
        item("Q3", "Ödeshögs församling", "Östergötlands län"),
        item("Q4", "Skogs församling", "Gävleborgs län"),
        item("Q5", "Skogs församling", "Västernorrlands län")]
KOMMUNER = ["Uppvidinge kommun", "Växjö kommun", "Gnosjö kommun", "Jönköpings kommun",
            "Ödeshögs kommun", "Bengtsfors kommun"]


def hier(places):
    return H.Hierarchy(places, names=P.Names(rows=ROWS, kommuner=KOMMUNER))


class Complete(unittest.TestCase):
    TREE = ["Dädesjö, Uppvidinge, Kronobergs län", "Uppvidinge, Kronobergs län, Småland",
            "Dädesjö, Uppvidinge", "Dädesjö, Växjö, Kronobergs län, Sverige"]

    def test_levels_from_other_strings(self):
        h = hier(self.TREE)
        self.assertEqual(h.label("Dädesjö, Uppvidinge"), "Dädesjö, Uppvidinge, Kronobergs län, Småland")
        # two of three strings that give Dädesjö a town say Uppvidinge
        self.assertEqual(h.label("Gården, Dädesjö"), "Gården, Dädesjö, Uppvidinge, Kronobergs län, Småland")
        # what is written is kept
        self.assertEqual(h.label("Dädesjö, Växjö"), "Dädesjö, Växjö, Kronobergs län, Småland")

    def test_split_votes_fill_nothing(self):
        h = hier(self.TREE + ["Gården, Dädesjö, Växjö"])
        self.assertEqual(h.label("Gården, Dädesjö"), "Gården, Dädesjö, Kronobergs län, Småland")

    def test_known_parish(self):
        h = hier([])
        self.assertEqual(h.label("Dädesjö prästgård, Uppvidinge", parish="Dädesjö"),
                         "Dädesjö prästgård, Dädesjö, Uppvidinge, Kronobergs län, Småland")
        self.assertEqual(h.label("Gården", parish="Skog (Gävleborgs län)"), "Gården, Skog")

    def test_written_forms(self):
        h = hier([])
        for written, shown in {
            "Gården, Källeryd (F), Sverige": "Gården, Källeryd, Jönköpings län, Småland",
            "Gården, Källeryd, Jönköping, Sverige": "Gården, Källeryd, Jönköpings län, Småland",
            "Gården, Källeryds socken, Gnosjö kommun": "Gården, Källeryd, Gnosjö, Jönköpings län, Småland",
            "Gården, Ödeshög, Östergötlands län": "Gården, Ödeshög, Östergötlands län, Östergötland",
            "Dädesjö Kronobergs Len": "Dädesjö, Kronobergs län, Småland",
            "Gården, Bengtsfors kommun, Sweden": "Gården, Bengtsfors",
            "Gården, Skog": "Gården, Skog",                       # two parishes named Skog
            "Gården, Skog, Hälsingland": "Gården, Skog, Gävleborgs län, Hälsingland",
            "Chicago, Cook, Illinois, USA": "Chicago, Cook, Illinois, USA",
        }.items():
            self.assertEqual(h.label(written), shown, written)



class Abroad(unittest.TestCase):
    def test_as_written_with_country(self):
        h = hier(["Lund, Moss, Østfold, Norge", "Ryd, Minnesota, USA"])
        self.assertEqual(h.label("Lund, Moss, Østfold, Norge"), "Lund, Moss, Østfold, Norge")
        self.assertEqual(h.label("Omaha,Douglas,NE"), "Omaha, Douglas, NE, USA")
        self.assertEqual(h.label("Chicago? Nord Amerika"), "Chicago? Nord Amerika")
        self.assertEqual(h.label("Tjølling"), "Tjølling")
        self.assertFalse(h.votes)                # strings abroad vote for nothing
        # a country written first goes last; the parish found for it is added
        self.assertEqual(h.label("Finland, Kuusamo, Alakylä", "Kuusamo"), "Alakylä, Kuusamo, Finland")
        self.assertEqual(h.label("Finland, Vanhakylä", "Uusikunta"), "Vanhakylä, Uusikunta, Finland")
        # a region written after its parish stays after it
        self.assertEqual(h.label("Finland, Uusikylä, Inkeri"), "Uusikylä, Inkeri, Finland")


class HomeCountry(unittest.TestCase):
    def test_views_leave_sweden_out(self):
        f = gazetteer.without_home_country
        self.assertEqual(f("Dädesjö, Kronobergs län, Sverige"), "Dädesjö, Kronobergs län")
        self.assertEqual(f("from Ryd, Dädesjö, Sweden to North America"), "from Ryd, Dädesjö to North America")
        self.assertEqual(f("Malmö (Skåne, Sverige)"), "Malmö (Skåne)")
        for title in ("Sverige, Dop, 1611-1920", "1900 Sweden Census", "Sverige", "Lund, Norge",
                      "Åbo, Sverige-Finland"):
            self.assertEqual(f(title), title)
        h = hier(["Dädesjö, Kronobergs län, Sverige"])
        self.assertEqual(h.label("Dädesjö, Sweden"), "Dädesjö, Kronobergs län, Småland")
        self.assertEqual(h.label("from Ryd, Dädesjö, Sweden to North America"),
                         "from Ryd, Dädesjö to North America")   # abroad: kept as written
        self.assertEqual(hier([]).label("Malmö (Malmöhus län, Skåne, Sverige)"), "Malmö, Malmöhus län, Skåne")


if __name__ == "__main__":
    unittest.main()
