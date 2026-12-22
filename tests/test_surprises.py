"""Files no format identifies: described with values masked, and a guess
at the format they resemble that the drafts never use (intake(1))."""
import datetime
import tempfile
import unittest
from pathlib import Path

from sg.common import rules
from sg.readers import intake, surprises

KNOWN = rules.load([("shipped", rules.SHIPPED)]).rules
# a segment list from a platform no pack knows
UNKNOWN = ("Name;Chr;Start position;End position;Length (cM);SNP count\n"
           "Erik Example;1;1000000;9000000;12,5;2100\n"
           "Åsa Example;X;2000000;9900000;8,5;900\n")


def table(text):
    return surprises.table(intake.sniff(text.encode()).rows, KNOWN)


class TestDescription(unittest.TestCase):
    def test_mask(self):
        self.assertEqual(surprises.mask("Åsa Example, 12 s. B7"), "aaa aaaaaaa, 99 a. a9")
        self.assertEqual(len(surprises.mask("x" * 100)), surprises.MAX_MASK + 1)

    def test_headers_shown_values_masked(self):
        t = table(UNKNOWN)
        self.assertEqual([c.header for c in t.columns],
                         ["Name", "Chr", "Start position", "End position", "Length (cM)", "SNP count"])
        self.assertEqual((t.rows, t.columns[0].masks), (2, ("aaaa aaaaaaa", "aaa aaaaaaa")))

    def test_a_title_above_the_header_is_not_shown(self):
        t = table("Matches of Anna Example\n" + UNKNOWN)
        self.assertEqual(t.columns[0].header, "Name")
        self.assertNotIn("Anna", "\n".join(surprises.table_lines(t)))

    def test_people_are_not_taken_for_headers(self):
        for text in ("Erik Example,Bo Example\nCia Example,Anna Example\n",            # names only
                     "Erik Example,1,1000,2000\nCia Example,2,1000,2000\n",            # no header
                     "Match,Erik Example,Cia Example\nErik Example,,35\nCia Example,35,\n",  # a matrix
                     # numbered people, one of them not among the rows
                     "Match,cM,1_Erik Example,2_Cia Example,3_Bo Example\n"
                     "Erik Example,40,,35,\nCia Example,50,35,,9\n"):
            said = "\n".join(surprises.table_lines(table(text)))
            self.assertNotIn("Erik", said)
            self.assertNotIn("Cia", said)
            self.assertNotIn("Bo ", said)

    def test_kit_numbers_are_not_shown(self):
        t = table("Name,cM,X12345\nErik Example,40,12\n")
        self.assertEqual([c.header for c in t.columns], ["Name", "cM", None])


class TestResemblance(unittest.TestCase):
    def test_columns_almost_known(self):
        r = table(UNKNOWN).resembles
        self.assertEqual((r.rule.id, r.missing), ("ftdna-segments", ()))
        self.assertEqual({g.header: g.field for g in r.guesses}, {
            "Name": "match", "Chr": "chrom", "Start position": "start",
            "End position": "end", "Length (cM)": "cM", "SNP count": "snps"})

    def test_values_that_do_not_fit_are_not_suggested(self):
        r = table(UNKNOWN.replace(";1;", ";77;").replace(";X;", ";78;")).resembles
        self.assertIn("chrom", r.missing)

    def test_another_table_resembles_nothing(self):
        self.assertIsNone(table("Title,Author,Year\nA book,Someone,1999\nOther,Else,2001\n").resembles)


class TestReport(unittest.TestCase):
    def test_described_but_not_drafted(self):
        with tempfile.TemporaryDirectory() as tmp:
            data = Path(tmp)
            (data / "input").mkdir()
            (data / "input" / "other.csv").write_text(UNKNOWN, encoding="utf-8")
            (data / "input" / "scan.pdf").write_bytes(b"%PDF-1.4\n")
            draft = intake.run(data, datetime.date(2026, 12, 22))
            text = intake.report(data, draft, write=False)
        self.assertIn("perhaps a segment list like ftdna-segments (low confidence, not used)", text)
        self.assertNotIn("Erik", text)
        self.assertNotIn("[[segment_exports]]", draft.register)
        self.assertEqual([it.copy for it in draft.items], [None, None])


if __name__ == "__main__":
    unittest.main()
