"""match_view's small Markdown renderer (kept-report summaries, research entries)."""
import unittest

from sg.views import match_view


class Markdown(unittest.TestCase):
    def test_wrapped_lines_join(self):
        h = match_view.md_to_html("Para one\ncontinues.\n\n- item\n  wraps\n- two\n\n## Head\ntext")
        self.assertIn("<p>Para one continues.</p>", h)
        self.assertIn("<li>item wraps</li>", h)
        self.assertIn("<li>two</li>", h)
        self.assertIn("<h4>Head</h4>", h)
        self.assertIn("<p>text</p>", h)

    def test_table(self):
        h = match_view.md_to_html("| a | b |\n|---|---|\n| 1 | 2 |")
        self.assertIn("<th>a</th>", h)
        self.assertIn("<td>2</td>", h)



class WhereWeShare(unittest.TestCase):
    """The sentence the design is built around: two donors share a stretch
    with one match, a third has only part of it."""

    @staticmethod
    def _segs(rows):
        import pandas as pd
        return pd.DataFrame([dict(subject=t, match=m, chrom="1", start=int(a * 1e6),
                                  end=int(b * 1e6), cM=(b - a), parent="F", grandparent=g,
                                  nk=m.lower())
                             for t, m, a, b, g in rows])

    def _share(self, focus, others=()):
        from sg.common import intervals as iv
        return match_view.where_we_share(self._segs(focus), self._segs(others),
                                         iv.GeneticMap.flat(), lambda s: s)

    def test_a_donor_with_part_of_the_stretch_is_its_own_row(self):
        """Erik and Joachim share 10-60 Mb; Charlotta stops at 40, where
        her own segment ends -- so the share splits in two there."""
        w = self._share([("erik", "X", 10, 60, "FM"), ("joachim", "X", 10, 60, "FM"),
                         ("charlotta", "X", 10, 40, "FM")])
        self.assertEqual(len(w), 2)
        first, second = w.iloc[0], w.iloc[1]
        self.assertIn("charlotta", first.donors)
        self.assertNotIn("charlotta", second.donors)
        self.assertEqual(first["copy"], "FM")

    def test_one_donor_alone_is_one_row_of_the_whole_span(self):
        w = self._share([("erik", "X", 10, 60, "FM")])
        self.assertEqual(len(w), 1)
        self.assertEqual(w.iloc[0].Mb, "10.0–60.0")
        self.assertEqual(w.iloc[0].donors, "erik")

    def test_a_donor_running_past_the_spots_is_marked_through(self):
        """Erik's segment covers both stretches without ending at the spot
        between them: he is there, not broken there."""
        w = self._share([("erik", "X", 10, 60, "FM"), ("joachim", "X", 10, 35, "FM"),
                         ("charlotta", "X", 35, 60, "FM")])
        through = [r for r in w.itertuples() if "erik (through)" in r.donors]
        self.assertEqual(len(through), 2)

    def test_other_matches_on_the_stretch_are_named_and_counted(self):
        w = self._share([("erik", "X", 10, 60, "FM")],
                        [("erik", "Y", 20, 50, "FM"), ("erik", "Z", 90, 99, "FM")])
        self.assertIn("Y", w.iloc[0].others)
        self.assertNotIn("Z", w.iloc[0].others)

    def test_each_match_gets_its_own_rows(self):
        w = self._share([("erik", "X", 10, 60, "FM"), ("erik", "W", 70, 90, "FF")])
        self.assertEqual(sorted(w.match), ["W", "X"])
        self.assertEqual(sorted(w["copy"]), ["FF", "FM"])


class References(unittest.TestCase):
    def test_hide_and_volume_codes(self):
        import tempfile
        from pathlib import Path
        from sg.common import config
        root = Path(tempfile.mkdtemp())
        (root / "output").mkdir()
        (root / "output" / "volume_refs.csv").write_text(
            "person,tier,volume,years,page,archive_code,ra_code,ra_status,source_title,ref_text,"
            "ra_images,ra_pages,ra_image_count\n"
            "@I1@,mh-record,Ryd A I/2,1800-1810,5,SE/XA/001,SE/XA/001/A I/2,found,,,00001,1-101,51\n"
            "@I1@,mh-record,Ryd A I/3,1811-1820,7,SE/XA/001,SE/XA/001/A I/3,no such volume at Riksarkivet,,,,,\n"
            "@I1@,tree,,,,,,,Example Web Site,,,,\n"
            "@I1@,tree,,,,,,,Geni World Family Tree,,,,\n"
            "@I1@,tree,,,,,,,Household records,vol 2,,,\n"
            "@I1@,plac-only,Ryd A I/4,,,,,,,,,,\n", encoding="utf-8")
        cfg = {"data_dir": config.DataDir(root),
               "reports": {"hide_references": ["^Geni\\b", " Web Site$"]}}
        none = ("", "")
        self.assertEqual(match_view.references(cfg, ["@I1@"])["@I1@"], [
            # confirmed: the volume's own code, and the image page 5 is likely on
            ("Ryd A I/2 (1800-1810) p. 5 · SE/XA/001/A I/2",
             ("https://sok.riksarkivet.se/bildvisning/00001_00003", "≈image")),
            ("Ryd A I/3 (1811-1820) p. 7 · SE/XA/001", none),     # not confirmed: the archive's
            ("Household records: vol 2", none)])


class Riksarkivet(unittest.TestCase):
    def test_page_span(self):
        from sg.records import riksarkivet as ra
        self.assertEqual(ra.page_span("I. 1 - 275. Södra delen."), (1, 275, "page"))
        self.assertEqual(ra.page_span("Volym 1. Uppslag 1-350. Höganäs"), (1, 350, "uppslag"))
        self.assertEqual(ra.page_span("I. Fol. 1-200."), (1, 200, "folio"))
        self.assertEqual(ra.page_span("Sid 6351 - 6600. 15:e roten"), (6351, 6600, "page"))
        self.assertEqual(ra.page_span("6351-6600."), (6351, 6600, "page"))
        for note in ("1918-1938", "Rote 14-19.", "B 1 - B 200.", ""):
            self.assertIsNone(ra.page_span(note))

    def test_double_archive_name(self):
        from sg.records import riksarkivet as ra
        self.assertIn("stad domkyrkoförsamlings kyrkoarkiv",
                      ra._either("stad gustavi eller domkyrkoförsamlings kyrkoarkiv"))

    def test_compact_and_link(self):
        from sg.records import riksarkivet as ra
        self.assertEqual(ra.compact("SE/VALA/00100/A ll a/3"), ra.compact("SE/VALA/00100/AIIa/3"))
        self.assertEqual(ra.link({"image_id": "00042", "image_no": "7"}),
                         ("https://sok.riksarkivet.se/bildvisning/00042_00007", "image"))
        self.assertEqual(ra.link({"ra_status": "found", "ra_nad": "https://x/arkiv/abc"}),
                         ("https://x/arkiv/abc", "catalogue"))


if __name__ == "__main__":
    unittest.main()
