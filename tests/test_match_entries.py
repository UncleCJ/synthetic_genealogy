"""Match-list entries: the MyHeritage list reader (a generated xlsx) and
the FTDNA mapping onto the same fields (kits.ENTRY)."""
import tempfile
import unittest
import zipfile
from pathlib import Path

import pandas as pd

from sg.readers import ftdna_io
from sg.common import kits
from sg.common import rules
from sg.readers import myheritage_io as mh

DONOR = "D-" + "A" * 8 + "-" + "B" * 4 + "-" + "C" * 4 + "-" + "D" * 4 + "-" + "E" * 12
MATCH = "D-" + "1" * 8 + "-" + "2" * 4 + "-" + "3" * 4 + "-" + "4" * 4 + "-" + "5" * 12


def xlsx(path, rows):
    """A minimal xlsx: strings shared, numbers as values."""
    ss, sheet = [], []
    for i, row in enumerate(rows, 1):
        cells = []
        for j, v in enumerate(row):
            ref = chr(65 + j) + str(i)
            if isinstance(v, str):
                ss.append(v)
                cells.append(f'<c r="{ref}" t="s"><v>{len(ss) - 1}</v></c>')
            else:
                cells.append(f'<c r="{ref}"><v>{v}</v></c>')
        sheet.append(f'<row r="{i}">{"".join(cells)}</row>')
    ns = 'xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"'
    with zipfile.ZipFile(path, "w") as z:
        z.writestr("xl/sharedStrings.xml", f'<sst {ns}>' + "".join(f"<si><t>{s}</t></si>" for s in ss) + "</sst>")
        z.writestr("xl/worksheets/sheet1.xml", f'<worksheet {ns}><sheetData>{"".join(sheet)}</sheetData></worksheet>')


class MatchEntries(unittest.TestCase):
    def test_myheritage_list(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "list.xlsx"
            xlsx(p, [["Kit", "DNA-matchnings-ID", "Full Name", "Ålder", "Shared cM", "Andel gemensamt DNA",
                      "Antal gemensamma segment", "Har släktträd", "Antal individer i trädet", "Visa släktträd", "Status"],
                     ["Donor", f"{DONOR}-{MATCH}", "Anna Ek", "60-årsåldern", "1 031,5", "1,4", 12.0, "Ja", 65.0,
                      "https://example.org/tree", ""],
                     ["Donor", "", "No Id", "", "1", "", "", "", "", "", ""]])
            e = mh.read_match_list(p, "a")
        self.assertEqual(len(e), 1)                       # no pair ID: dropped
        r = e.iloc[0]
        self.assertEqual(r.match_key, MATCH)
        self.assertEqual((r.match, r.age, r.shared_cM, r.shared_pct, r.n_segments), ("Anna Ek", "60-årsåldern", 1031.5, 1.4, 12))
        self.assertTrue(r.has_tree)
        self.assertEqual((r.tree_size, r.tree_url, r.source), (65, "https://example.org/tree", "list.xlsx"))

    def test_myheritage_cards(self):
        """Cards saved from the browser: snake_case headers, cells as shown."""
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "myheritage_dna_matches_2026-01-02.csv"
            p.write_text("\ufeffpage,match_id,name,age,location,managed_by,relationship_type,relationship,"
                         "shared_percent,shared_cm,shared_segments,largest_segment,notes\r\n"
                         f"1,dnamatch-{DONOR}-{MATCH},Anna Example,60-årsåldern,Sverige,,Uppskattat släktskap,"
                         "Tremänning,\"0,9%\",\"1 060,8 cM\",4,\"25,1 cM\",Visas i ett släktträd\r\n",
                         encoding="utf-8")
            best = rules.best_of(rules.identify(headers=p.read_text(encoding="utf-8-sig").splitlines()[0].split(",")))
            self.assertEqual(best and best.id, "myheritage-match-list")
            r = mh.read_match_list(p, "a").iloc[0]
        self.assertEqual((r.match_key, r.match, r.country, r.relationship_range), (MATCH, "Anna Example", "Sverige", "Tremänning"))
        self.assertEqual((r.shared_pct, r.shared_cM, r.n_segments, r.longest_cM), (0.9, 1060.8, 4, 25.1))

    def test_myheritage_card_numbers(self):
        """Card cells from the Swedish and the English site."""
        cells = pd.Series(["0,9%", "1 060,8 cM", "25,1 cM", "0.9%", "1,060.8 cM", "3,400 cM", "28.0"])
        self.assertEqual(list(mh._num(cells)), [0.9, 1060.8, 25.1, 0.9, 1060.8, 3400.0, 28.0])

    def test_a_quote_inside_a_field(self):
        """MyHeritage writes it as \\", also before a comma."""
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "list.csv"
            p.write_text("DNA-matchnings-ID,Namn,Alla fäderneärvda efternamn,Anteckningar\n"
                         f'{DONOR}-{MATCH},"Anna \\"Ann\\" Example","exempel,\\"prov\\",test",\n', encoding="utf-8")
            r = mh.read_match_list(p, "a").iloc[0]
        self.assertEqual((r.match, r.ancestral_surnames), ('Anna "Ann" Example', 'exempel,"prov",test'))

    def test_not_a_match_list(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "x.xlsx"
            xlsx(p, [["Name", "cM"], ["Anna", 1.0]])
            with self.assertRaises(ValueError):
                mh.read_match_list(p, "a")

    def test_ftdna_entries(self):
        m = pd.DataFrame(dict(subject=["a"], match_key=["anna ek"], **{"Full Name": ["Anna Ek"]},
                              match_date=[pd.Timestamp("2024-01-01")], shared_cM=[30.0], longest_cM=[12.0],
                              x_cM=[None], source=["f.csv"], Email=["a@example.org"],
                              **{"Matching Bucket": ["Paternal"], "Ancestral Surnames": ["Ek"]}))
        e = ftdna_io.entries(m)
        self.assertEqual(e.iloc[0].match, "Anna Ek")
        self.assertEqual((e.iloc[0].email, e.iloc[0].bucket, e.iloc[0].ancestral_surnames), ("a@example.org", "Paternal", "Ek"))
        fields = {f for f, *_ in kits.ENTRY}
        self.assertTrue(set(e.columns) - {"subject", "match_key", "match", "source"} <= fields)

    def test_entry_fields_cover_the_readers(self):
        fields = {f for f, *_ in kits.ENTRY}
        mh_list = rules.load([("shipped", rules.SHIPPED)]).rule("myheritage-match-list")
        self.assertEqual(set(mh_list.fields) - fields, {"pair_id", "match"})
        self.assertEqual(set(ftdna_io.ENTRY_COLS.values()) - fields, {"match"})
        # entries() renames the match list's fields, as the pack names them
        ftdna = rules.load([("shipped", rules.SHIPPED)]).rule("ftdna-matches")
        self.assertLessEqual(set(ftdna_io.ENTRY_COLS), set(ftdna.fields))


if __name__ == "__main__":
    unittest.main()
