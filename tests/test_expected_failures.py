"""What each step does when something it can do without is missing: the
failure it expects is handled, any other is seen."""
import sqlite3
import tempfile
import unittest
from pathlib import Path

import networkx as nx
import pandas as pd

from sg.common import web
from sg.genetics import match_graph
from sg.readers import gedcom_io
from sg.records import volumes
from sg.records.places import Wikidata
from sg.views import familyview, match_view
from sg.vphase import intervals


class Answers(Wikidata):
    """A Wikidata client that is given its answer, or the error to raise."""
    def __init__(self, answer):
        super().__init__()
        self.answer = answer

    def api(self, **params):
        if isinstance(self.answer, Exception):
            raise self.answer
        return self.answer


class ExpectedFailures(unittest.TestCase):
    def status(self, answer):
        rows = [dict(parish="Byn", archive_code="SE/X/1")]
        return volumes.resolve_parishes(Answers(answer), rows)["Byn"]["status"]

    def test_wikidata_without_an_answer_is_noted_per_parish(self):
        self.assertEqual(self.status(web.Unreachable("down")), "error: Unreachable")
        self.assertEqual(self.status(web.Refused(403, "https://example.org")), "error: Refused")
        self.assertEqual(self.status({"error": {"code": "maxlag"}}), "error: KeyError")

    def test_a_fault_of_ours_is_not_taken_for_the_network(self):
        with self.assertRaises(AttributeError):
            self.status(AttributeError("a typo"))

    def test_donors_are_named_without_a_tree(self):
        people = {"a": dict(name="Anna Example", role="child")}
        with tempfile.TemporaryDirectory() as d:
            for gedcom in ({}, dict(file="missing.ged", proband="@I1@")):
                named = match_view._named(dict(people=people, gedcom=gedcom, data_dir=Path(d)))
                self.assertEqual(named["a"]["rel"], "")

    def test_no_tree_names_no_one_deeper(self):
        self.assertEqual(gedcom_io.deep_codes(None, None, pd.DataFrame()), {})

    def test_a_store_without_edits_shows_the_fixes_only(self):
        fix = dict(key="person:P1", field="birth", now="1900", source="book")
        self.assertEqual([r[0] for r in familyview.added(sqlite3.connect(":memory:"), fixes=[fix])["P1"]], ["fix"])

    def test_a_match_graph_without_placed_matches_has_a_summary(self):
        self.assertEqual(match_graph.summary(nx.Graph())["assortativity by grandparent"], 0)

    def test_an_empty_map_file_is_left_to_the_line_reader(self):
        with tempfile.TemporaryDirectory() as d:
            f = Path(d) / "chr1.txt"
            f.write_text("", encoding="utf-8")
            self.assertIsNone(intervals._read_map_tab4(f))


if __name__ == "__main__":
    unittest.main()
