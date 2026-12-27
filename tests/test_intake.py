"""Intake on a folder of mixed synthetic downloads (intake(1)): each file
sniffed and identified, versions sorted out, and the drafts read back by
the readers they wire up."""
import datetime
import gzip
import io
import os
import tempfile
import tomllib
import unittest
import zipfile
from pathlib import Path

from sg.readers import ftdna_io, intake
from sg.readers import myheritage_io as mh

TODAY = datetime.date(2026, 12, 16)
ANNA = "D-00000000-0000-0000-0000-00000000000A"
MATCH = ["D-00000000-0000-0000-0000-0000000000B1", "D-00000000-0000-0000-0000-0000000000B2"]

FTDNA_SEGMENTS = (
    "Match Name,Chromosome,Start Location,End Location,Centimorgans,Matching SNPs\n"
    "Erik Example,1,1000000,9000000,12.5,2100\n"
    "Åsa Example,7,20000000,31000000,15.25,3000\n")
# the FTDNA match list, opened and saved again by Excel in a Swedish locale:
# cp1252, semicolons, CRLF and decimal commas
FTDNA_MATCHES_EXCEL = (
    "Full Name;First Name;Middle Name;Last Name;Match Date;Relationship Range;Shared DNA;Longest Block\r\n"
    "Erik Example;Erik;;Example;1/8/2026;3rd Cousin - 5th Cousin;45,3;12,5\r\n"
    "Åsa Example;Åsa;;Example;12/2/2025;2nd Cousin - 4th Cousin;80;15,25\r\n").encode("cp1252")
SV_HEADERS = ["DNA-matchnings-ID", "Namn", "Namn på matchning", "Kromosom", "Startplats",
              "Avsluta plats", "Börja RSID", "Avsluta RSID", "Centimorgan", "SNPs"]
EN_HEADERS = ["DNA Match ID", "Name", "Match name", "Chromosome", "Start Location",
              "End Location", "Start RSID", "End RSID", "Centimorgans", "SNPs"]


def _mh_rows(headers, cm_sep="."):
    rows = [headers]
    for i, (m, who) in enumerate(zip(MATCH, ["Bo Example", "Cia Example"])):
        rows.append([f"{ANNA}-{m}", "Anna Example", who, str(i + 2), "1000000", "8000000",
                     "rs1", "rs2", f"9{cm_sep}5", "1800"])
    return rows


def _text(rows, delimiter):
    return "".join(delimiter.join(r) + "\r\n" for r in rows)


def _xlsx(rows):
    """A minimal workbook, one sheet of inline strings."""
    def col(i):
        return chr(ord("A") + i)
    sheet = "".join(
        f'<row r="{r + 1}">' + "".join(
            f'<c r="{col(i)}{r + 1}" t="inlineStr"><is><t>{v}</t></is></c>' for i, v in enumerate(row))
        + "</row>" for r, row in enumerate(rows))
    ns = "http://schemas.openxmlformats.org/spreadsheetml/2006/main"
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr("xl/workbook.xml", f'<workbook xmlns="{ns}"/>')
        z.writestr("xl/worksheets/sheet1.xml",
                   f'<worksheet xmlns="{ns}"><sheetData>{sheet}</sheetData></worksheet>')
    return buf.getvalue()


def _zip(members):
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        for name, data in members.items():
            z.writestr(zipfile.ZipInfo(name, (2026, 1, 31, 12, 0, 0)), data)
    return buf.getvalue()


TREE = ("0 HEAD\n1 SOUR MYHERITAGE\n1 DATE 20 JAN 2026\n1 CHAR UTF-8\n1 GEDC\n2 VERS 5.5.1\n"
        "0 @I1@ INDI\n1 NAME Anna /Example/\n0 TRLR\n")


def downloads(folder: Path) -> None:
    """A data folder whose input/ holds what a newcomer might bring:
    renamed, re-saved by Excel, UTF-16, zipped (twice), Swedish headers,
    a duplicate and two files no format reads."""
    inp = folder / "input"
    inp.mkdir(parents=True)
    utf16 = _text(_mh_rows(SV_HEADERS, cm_sep=","), "\t")
    one_to_many = _text([r[1:] for r in _mh_rows(EN_HEADERS)], ",")
    files = {
        # FTDNA as exported, and its match list re-saved by Excel
        "B000001_Chromosome_Browser_Results_20260108.csv": FTDNA_SEGMENTS.encode(),
        "B000001_Family_Finder_Matches_2026-01-08.csv": FTDNA_MATCHES_EXCEL,
        # MyHeritage segments, Swedish, saved by Excel as "Unicode text"
        "segments.txt": utf16.encode("utf-16"),
        "copy of segments.txt": utf16.encode("utf-16"),
        # an older English export, zipped
        "mh_2021.zip": _zip({"Anna_shared_segments_2021-01-31.csv":
                             _text(_mh_rows(EN_HEADERS), ",").encode()}),
        # the tree and a one-to-many download, in a zip in a zip
        "export.zip": _zip({"tree/family.ged": TREE.encode(),
                            "inner.zip": _zip({"one_to_many.csv": one_to_many.encode()}),
                            "__MACOSX/._family.ged": b"\x00\x05"}),
        # the match list, Swedish headers, as an xlsx
        "DNA Matches anna.xlsx": _xlsx([
            ["DNA-matchnings-ID", "Full Name", "Match Date", "Shared cM", "Longest Block"],
            [f"{ANNA}-{MATCH[0]}", "Bo Example", "2026-01-10", "40", "9.5"],
            [f"{ANNA}-{MATCH[1]}", "Cia Example", "2026-01-09", "35", "9.5"]]),
        "notes.txt": b"Things to ask aunt Example about.\n",
        "scan.pdf": b"%PDF-1.4\n%\xe2\xe3\xcf\xd3\n",
    }
    for name, data in files.items():
        (inp / name).write_bytes(data)
        stamp = datetime.datetime(2026, 2, 1, 12).timestamp()
        os.utime(inp / name, (stamp, stamp))


class TestIntake(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.data = Path(self._tmp.name) / "family"
        downloads(self.data)
        self.draft = intake.run(self.data, TODAY)
        self.by = {it.found.origin: it for it in self.draft.items}

    def tearDown(self):
        self._tmp.cleanup()

    def item(self, origin):
        return self.by["input/" + origin]

    def test_unpacks_nested_zips_and_keeps_origin(self):
        self.assertIn("input/export.zip / inner.zip / one_to_many.csv", self.by)
        self.assertIn("input/export.zip / tree/family.ged", self.by)
        self.assertFalse(any("__MACOSX" in o for o in self.by))

    def test_sniffs_encoding_and_delimiter(self):
        excel = self.item("B000001_Family_Finder_Matches_2026-01-08.csv").shape
        self.assertEqual((excel.encoding, excel.delimiter), ("cp1252", ";"))
        utf16 = self.item("segments.txt").shape
        self.assertEqual((utf16.encoding, utf16.delimiter), ("utf-16", "\t"))
        self.assertEqual(self.item("DNA Matches anna.xlsx").shape.sort, "xlsx")
        self.assertEqual(self.item("scan.pdf").shape.sort, "pdf")

    def test_identifies_each_format(self):
        rule = {o: it.rule.id if it.rule else None for o, it in self.by.items()}
        self.assertEqual(rule, {
            "input/B000001_Chromosome_Browser_Results_20260108.csv": "ftdna-segments",
            "input/B000001_Family_Finder_Matches_2026-01-08.csv": "ftdna-matches",
            "input/DNA Matches anna.xlsx": "myheritage-match-list",
            "input/copy of segments.txt": "myheritage-segments",
            "input/export.zip / inner.zip / one_to_many.csv": "myheritage-segments",
            "input/export.zip / tree/family.ged": "gedcom",
            "input/mh_2021.zip / Anna_shared_segments_2021-01-31.csv": "myheritage-segments",
            "input/notes.txt": None,
            "input/scan.pdf": None,
            "input/segments.txt": "myheritage-segments",
        })

    def test_utf16_without_bom_but_not_an_image(self):
        self.assertEqual(intake.sniff("Chr\tStart\n1\t2\n".encode("utf-16-le")).encoding, "utf-16-le")
        png = b"\x89PNG\r\n\x1a\n" + bytes([0, 0, 0, 13, 0x49, 0, 0x48, 0, 0x44, 0, 0x52, 0]) * 50
        self.assertEqual(intake.sniff(png).sort, "binary")

    def test_a_row_wider_than_the_header(self):
        it = intake.Item(intake.Found("input/x.txt", "x.txt", b"", None, True),
                         intake.sniff(b"a\tb\n1\t2\n3\t4\t5\n"), "0")
        self.assertEqual(intake.readable_copy(it), b"a,b,\n1,2\n3,4,5\n")

    def test_a_title_line_above_the_header(self):
        shape = intake.sniff(b"Chromosome browser, exported\n" + FTDNA_SEGMENTS.encode())
        it = intake.Item(intake.Found("input/x.csv", "x.csv", b"", None, True), shape, "0")
        intake.identify(it, intake.rules.load([("shipped", intake.rules.SHIPPED)]))
        self.assertEqual((it.rule.id, shape.header_row), ("ftdna-segments", 1))

    def test_versions(self):
        role = {o: it.role for o, it in self.by.items()}
        self.assertEqual(role["input/copy of segments.txt"], "duplicate")
        self.assertEqual(role["input/segments.txt"], "newest")
        self.assertEqual(role["input/mh_2021.zip / Anna_shared_segments_2021-01-31.csv"], "earlier")
        self.assertEqual(role["input/export.zip / inner.zip / one_to_many.csv"], "partial")
        self.assertEqual(role["input/notes.txt"], "unread")

    def test_dates_from_content_name_and_file_time(self):
        def when(o):
            it = self.item(o)
            return str(it.date), it.date_from
        self.assertEqual(when("B000001_Family_Finder_Matches_2026-01-08.csv"), ("2026-01-08", "content"))
        self.assertEqual(when("B000001_Chromosome_Browser_Results_20260108.csv"), ("2026-01-08", "file name"))
        self.assertEqual(when("export.zip / tree/family.ged"), ("2026-01-20", "content"))
        self.assertEqual(when("segments.txt"), ("2026-02-01", "file time"))
        self.assertEqual(when("export.zip / inner.zip / one_to_many.csv"), ("2026-01-31", "file time"))

    def test_register_draft(self):
        reg = tomllib.loads(self.draft.register)["segment_exports"]
        self.assertEqual(reg, [
            {"platform": "FTDNA", "subject": "kit-b000001",
             "file": "B000001_Chromosome_Browser_Results_20260108.csv", "date": "2026-01-08",
             "match_list": "intake/B000001_Family_Finder_Matches_2026-01-08.csv"},
            {"platform": "MyHeritage", "subject": "anna-example",
             "file": "intake/segments.csv", "date": "2026-02-01",
             "match_list": "DNA Matches anna.xlsx", "match_list_date": "2026-01-10",
             "earlier": {"file": "intake/Anna_shared_segments_2021-01-31.csv", "date": "2021-01-31"}},
            {"platform": "MyHeritage", "subject": "anna-example",
             "file": "intake/one_to_many.csv", "date": "2026-01-31", "partial": True,
             "group": "MyHeritage (one_to_many)"},
        ])

    def test_family_draft(self):
        fam = tomllib.loads(self.draft.family)
        self.assertEqual(fam["data_dir"], ".")
        self.assertEqual(set(fam["people"]), {"kit-b000001", "anna-example"})
        self.assertEqual(fam["people"]["anna-example"]["name"], "Anna Example")
        self.assertEqual(fam["gedcom"], {"file": "intake/family.ged", "proband": "@I1@"})

    def test_dry_run_writes_nothing(self):
        before = sorted(p for p in self.data.rglob("*"))
        text = intake.report(self.data, self.draft, write=False)
        self.assertEqual(sorted(p for p in self.data.rglob("*")), before)
        self.assertIn("Written by --write:", text)
        self.assertIn("cache/intake/segments.csv", text)
        self.assertIn("notes/accessions.toml", text)

    def test_never_writes_over_a_file(self):
        (self.data / "family.toml").write_text('data_dir = "."\nowner = "A. Researcher"\n')
        paths = [p.relative_to(self.data).as_posix() for p, _ in intake.writes(self.data, self.draft)]
        self.assertNotIn("family.toml", paths)
        self.assertIn("notes/accessions.toml", paths)
        self.assertIn("family.toml (yours, left as it is)", intake.report(self.data, self.draft, False))

    def test_the_readers_read_what_the_drafts_name(self):
        intake.write_out(self.data, self.draft)
        D = self.data / "cache"             # where the data folder finds intake/...
        reg = tomllib.loads((self.data / "notes" / "accessions.toml").read_text())["segment_exports"]
        ftdna, mh_bulk, mh_partial = reg

        def at(name):
            return D / name if name.startswith("intake/") else self.data / "input" / name
        s = ftdna_io.read_segments(at(ftdna["file"]), "kit-b000001")
        self.assertEqual(list(s.cM), [12.5, 15.25])
        m = ftdna_io.read_matches(at(ftdna["match_list"]), "kit-b000001")
        self.assertEqual(list(m.shared_cM), [45.3, 80.0])
        s = mh.read_segments(at(mh_bulk["file"]), "anna-example")
        self.assertEqual((len(s), list(s.cM)), (2, [9.5, 9.5]))
        self.assertEqual(len(mh.read_segments(at(mh_bulk["earlier"]["file"]), "anna-example")), 2)
        self.assertEqual(len(mh.read_match_list(at(mh_bulk["match_list"]), "anna-example")), 2)
        self.assertEqual(set(mh.read_segments(at(mh_partial["file"]), "anna-example").match_key),
                         {"name:bo example", "name:cia example"})
        self.assertTrue((D / "intake" / "family.ged").read_text().startswith("0 HEAD"))
        # the second run finds both drafts there and leaves them
        again = [p.name for p, _ in intake.writes(self.data, intake.run(self.data, TODAY))]
        self.assertNotIn("accessions.toml", again)
        self.assertNotIn("family.toml", again)

    def test_the_kits_load_from_the_drafts(self):
        from sg.common import config, kits
        intake.write_out(self.data, self.draft)
        cfg = config.load(self.data / "family.toml")
        got = {g: [(k["subject"], len(k["segs"]), str(k["date"].date())) for k in v["children"]]
               for g, v in kits.load(cfg).items()}
        self.assertEqual(got, {"FTDNA": [("kit-b000001", 2, "2026-01-08")],
                               "MyHeritage": [("anna-example", 2, "2026-02-01")],
                               "MyHeritage (one_to_many)": [("anna-example", 2, "2026-01-31")]})
        self.assertEqual(len(kits.match_entries(cfg)), 4)

    def test_unsafe_zip_member_refused(self):
        bad = Path(self._tmp.name) / "bad"
        (bad / "input").mkdir(parents=True)
        (bad / "input" / "x.zip").write_bytes(_zip({"../escape.csv": b"a,b\n"}))
        with self.assertRaises(SystemExit):
            intake.run(bad, TODAY)


if __name__ == "__main__":
    unittest.main()


FTDNA_MATCHES = ("Full Name,Match Date,Relationship Range,Shared DNA,Longest Block,Matching Bucket\n"
                 "Erik Example,1/8/2026,3rd Cousin - 5th Cousin,45.3,12.5,Paternal\n"
                 "Åsa Example,12/2/2025,2nd Cousin - 4th Cousin,80,15.25,Maternal\n"
                 "Bo Example,11/2/2025,4th Cousin - Remote Cousin,20,8,\n")


def runs(folder: Path, identifier: str = MATCH[0][2:]) -> None:
    """A MyHeritage segment list and its donor's two AutoCluster runs: one
    in the zip it came in, one unpacked and saved again by Excel."""
    inp = folder / "input"
    (inp / "unpacked").mkdir(parents=True)
    (inp / "segments.csv").write_text(
        _text(_mh_rows(EN_HEADERS), ",").replace("Anna Example", "Anna* Example"), encoding="utf-8")
    table = ("Identifier,Name,total shared cM,Tree,Tree Person Count,Notes,Cluster,1_Bo Example,2_Cia Example\n"
             f"{identifier},Bo Example,50.5,,,,1,1,2\n"
             f"{MATCH[1][2:]},Cia Example,45,,12,,1,2,1\n"
             "\n# The following matches have been left out:\n"
             + ", ".join(f"Dag Example {i}" for i in range(20)) + "\n")
    page = b"<html>globalInfo = {min_cm: 35, max_cm: 400}</html>"
    name = "Anna Example AutoClusters - MH-AB1234 - "
    (inp / "run.zip").write_bytes(_zip({name + "March 05 2026.csv": table.encode("utf-8-sig"),
                                        name + "March 05 2026.html": page, "ReadMe.pdf": b"%PDF-1.4\n"}))
    old = table.replace(",", ";").replace("50.5", "50,5").replace("\n\n", "\n;;;;;;;;\n")
    (inp / "unpacked" / (name + "July 23 2023.csv")).write_text(old, encoding="utf-8")
    (inp / "unpacked" / (name + "July 23 2023.html")).write_bytes(page + b" ")


class TestGzip(unittest.TestCase):
    def test_a_gz_is_read_and_a_damaged_one_left(self):
        raw = b"# a comment, with a comma\nrsid\tchromosome\tposition\tgenotype\nrs1\t1\t1000\tAG\n"
        with tempfile.TemporaryDirectory() as tmp:
            inp = Path(tmp) / "input"
            inp.mkdir()
            for name, data in {"raw.txt.gz": gzip.compress(raw), "segments.csv.gz": gzip.compress(FTDNA_SEGMENTS.encode()),
                               "broken.gz": gzip.compress(raw)[:20], "zipped.zip": _zip({"r.txt": raw + b"rs2\t1\t2000\tAA\n"})}.items():
                (inp / name).write_bytes(data)
            got = {it.found.name: (it.kind, it.target) for it in intake.run(Path(tmp), TODAY).items}
        self.assertEqual(got, {"raw.txt.gz": ("raw kit", "raw.txt.gz"), "broken.gz": (None, ""),
                               "r.txt": ("raw kit", "intake/zipped r.csv"),
                               "segments.csv.gz": ("segment list", "intake/segments.csv")})


class TestAutoClusters(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.data = Path(tmp.name) / "family"

    def test_each_run_is_wired_to_its_donor_and_read(self):
        from sg.common import config, kits
        from sg.readers import icw_io
        runs(self.data)
        draft = intake.run(self.data, TODAY)
        intake.write_out(self.data, draft)
        cfg = config.load(self.data / "family.toml")
        self.assertEqual(list(cfg["people"]), ["anna-example"])
        self.assertEqual([(x["kind"], x["platform"], x["subject"], x["file"]) for x in cfg["icw"]],
                         [("autocluster", "MyHeritage", "anna-example",
                           f"intake/Anna Example AutoClusters - MH-AB1234 - {day}.csv")
                          for day in ("July 23 2023", "March 05 2026")])
        nodes, edges = icw_io.load(cfg)
        self.assertEqual((len(nodes), len(edges)), (4, 2))
        self.assertEqual(set(nodes.match_key), set(MATCH))
        self.assertEqual(set(nodes.cM), {50.5, 45.0})
        for x in cfg["icw"]:
            _, names, low, high = icw_io.autocluster_window(cfg["data_dir"] / x["file"])
            self.assertEqual((len(names), low, high), (22, 35.0, 400.0))
        self.assertEqual(str(kits.match_entries(cfg).list_date.max().date()), "2026-03-05")

    def test_what_came_with_it_is_no_stranger(self):
        runs(self.data)
        by = {Path(it.found.origin).suffix: it for it in intake.run(self.data, TODAY).items if "run.zip" in it.found.origin}
        self.assertEqual((by[".html"].role, by[".html"].copy_of), ("beside", by[".csv"].found.origin))
        self.assertEqual((by[".pdf"].role, by[".pdf"].copy), ("beside", None))
        self.assertEqual(str(by[".csv"].date), "2026-03-05")

    def test_another_companys_run_is_not_taken_for_myheritages(self):
        runs(self.data, identifier="B000002")
        draft = intake.run(self.data, TODAY)
        self.assertNotIn("icw", tomllib.loads(draft.register))
        self.assertEqual({it.nearest for it in draft.items if "AutoClusters" in it.found.name
                          and it.shape.rows}, {"autocluster"})


def panels(folder: Path) -> None:
    """A batch in a subfolder of input/: an FTDNA kit's full match list, a
    filtered copy of it (the paternal side) and a panel over two
    chromosome-browser pages, beside an older full export at the top."""
    batch = folder / "input" / "batch 2026-01-08"
    batch.mkdir(parents=True)
    head = "Match Name,Chromosome,Start Location,End Location,Centimorgans,Matching SNPs\n"
    files = {
        batch / "B000001_Family_Finder_Matches_2026-01-08_all.csv": FTDNA_MATCHES,
        batch / "B000001_Family_Finder_Matches_2026-01-08_paternal.csv":
            "".join(FTDNA_MATCHES.splitlines(keepends=True)[:2]).replace("12.5", "12.6"),   # edited since
        batch / "B000001_Chromosome_Browser_Results_20260108 - Anna - paternal - 10.csv":
            head + "Bo Example,3,1000000,9000000,8,1500\n",
        batch / "B000001_Chromosome_Browser_Results_20260108 - Anna - paternal - 2.csv":
            head + "Erik Example,1,1000000,9000000,12.5,2100\nBo Example,3,1000000,9000000,8,1500\n",
        folder / "input" / "B000001_Chromosome_Browser_Results_20251101_all.csv": FTDNA_SEGMENTS,
    }
    for path, text in files.items():
        path.write_text(text, encoding="utf-8")


class TestPanels(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.data = Path(self._tmp.name) / "family"
        panels(self.data)
        self.draft = intake.run(self.data, TODAY)
        self.by = {it.found.name: it for it in self.draft.items}

    def tearDown(self):
        self._tmp.cleanup()

    def test_roles(self):
        role = {n: it.role for n, it in self.by.items()}
        self.assertEqual(role, {
            "B000001_Family_Finder_Matches_2026-01-08_all.csv": "newest",
            "B000001_Family_Finder_Matches_2026-01-08_paternal.csv": "subset",
            "B000001_Chromosome_Browser_Results_20260108 - Anna - paternal - 10.csv": "partial",
            "B000001_Chromosome_Browser_Results_20260108 - Anna - paternal - 2.csv": "partial",
            "B000001_Chromosome_Browser_Results_20251101_all.csv": "newest",
        })
        self.assertEqual(self.by["B000001_Chromosome_Browser_Results_20260108 - Anna - paternal - 2.csv"]
                         .panel, "Anna - paternal")

    def test_a_subfolder_file_is_read_where_it_is(self):
        self.assertEqual(intake.writes(self.data, self.draft)[:-2], [])    # no readable copies
        reg = tomllib.loads(self.draft.register)["segment_exports"]
        self.assertEqual(reg[0]["match_list"], "batch 2026-01-08/B000001_Family_Finder_Matches_2026-01-08_all.csv")

    def test_one_entry_per_panel_pages_in_order(self):
        reg = tomllib.loads(self.draft.register)["segment_exports"]
        self.assertEqual(reg[1], {
            "platform": "FTDNA", "subject": "kit-b000001", "date": "2026-01-08", "partial": True,
            "group": "FTDNA (Anna - paternal)",
            "file": ["batch 2026-01-08/B000001_Chromosome_Browser_Results_20260108 - Anna - paternal - 2.csv",
                     "batch 2026-01-08/B000001_Chromosome_Browser_Results_20260108 - Anna - paternal - 10.csv"]})
        self.assertIn("# not used: input/batch 2026-01-08/B000001_Family_Finder_Matches_2026-01-08_paternal.csv",
                      self.draft.register)

    def test_the_kits_load_a_panel_over_pages(self):
        from sg.common import config, kits
        intake.write_out(self.data, self.draft)
        cfg = config.load(self.data / "family.toml")
        got = {g: [(k["subject"], len(k["segs"]), k["partial"]) for k in v["children"]]
               for g, v in kits.load(cfg).items()}
        # Bo's segment stands on both pages and is kept once
        self.assertEqual(got, {"FTDNA": [("kit-b000001", 2, False)],
                               "FTDNA (Anna - paternal)": [("kit-b000001", 2, True)]})


def filtered(folder: Path) -> None:
    """A kit's chromosome-browser panels, each filtered in the browser to
    the matches one person shares with, as a user labels them: one in
    English, one in Swedish."""
    batch = folder / "input"
    batch.mkdir(parents=True)
    head = "Match Name,Chromosome,Start Location,End Location,Centimorgans,Matching SNPs\n"
    rows = {"B000001_Chromosome_Browser_Results_20260108 - in common with Bo Example - 1.csv":
            "Erik Example,1,1000000,9000000,12.5,2100\nCarin Example,2,2000000,8000000,21,3000\n",
            "B000001_Chromosome_Browser_Results_20260108 - in common with Bo Example - 2.csv":
            "Dag Example,4,1000000,9000000,9,1500\n",
            "B000001_Chromosome_Browser_Results_20260108 - gem med Carin Example - 1.csv":
            "Bo Example,3,1000000,9000000,8,1500\nErik Example,5,3000000,9000000,14,2400\n",
            "B000001_Chromosome_Browser_Results_20260108 - Anna - paternal - 1.csv":
            "Bo Example,3,1000000,9000000,8,1500\n"}
    for name, body in rows.items():
        (batch / name).write_text(head + body, encoding="utf-8")


class TestFilteredPanels(unittest.TestCase):
    """A panel whose label says whom it was filtered on is shared-match
    evidence too: everyone in it shares DNA with that match."""

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.data = Path(self._tmp.name) / "family"
        filtered(self.data)
        self.draft = intake.run(self.data, TODAY)
        self.on = {it.panel: it.filtered_on for it in self.draft.items if it.partial}

    def tearDown(self):
        self._tmp.cleanup()

    def test_the_label_says_whom_it_was_filtered_on(self):
        self.assertEqual(self.on, {"in common with Bo Example": "Bo Example",
                                   "gem med Carin Example": "Carin Example",
                                   "Anna - paternal": None})

    def test_an_entry_per_filter_its_pages_in_order(self):
        icw = tomllib.loads(self.draft.register)["icw"]
        self.assertEqual(sorted((x["kind"], x["focal"], len(x["file"]) if isinstance(x["file"], list) else 1)
                                for x in icw),
                         [("segments", "Bo Example", 2), ("segments", "Carin Example", 1)])
        pages = next(x["file"] for x in icw if x["focal"] == "Bo Example")
        self.assertEqual([f.rsplit(" - ", 1)[1] for f in pages], ["1.csv", "2.csv"])

    def test_the_user_can_say_it_is_not_one_or_spell_the_name(self):
        answers = intake.Answers(filters={"in common with Bo Example": None,
                                          "gem med Carin Example": "Carin Example-Smith"})
        reg = tomllib.loads(intake.draft_register(self.draft.items, TODAY, answers))
        self.assertEqual([x["focal"] for x in reg["icw"]], ["Carin Example-Smith"])

    def test_the_file_becomes_shared_matches_the_folder_holds(self):
        from sg import check
        self.assertEqual(check.look(self.data).holdings["icw"].state, "received")

    def test_read_as_shared_matches_around_the_one_filtered_on(self):
        from sg.readers import icw_io
        files = sorted((self.data / "input").glob("*in common with Bo Example*.csv"))
        nodes, edges = icw_io.segments_icw(files, "kit-b000001", "FTDNA", "Bo Example")
        self.assertEqual(sorted(nodes.match), ["Carin Example", "Dag Example", "Erik Example"])
        self.assertEqual(set(edges.a), {"Bo Example"})
        self.assertIsNone(icw_io.saturation(nodes, edges))      # a star says nothing about density
