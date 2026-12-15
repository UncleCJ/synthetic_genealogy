import gzip
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).parents[1] / "register_ocr"))
import provenance  # noqa: E402
import prune  # noqa: E402
import shelf  # noqa: E402


class OnlyVolumes(unittest.TestCase):
    def test_by_id_or_name(self):
        """fetch --only: a volume by its image-series id or the family's name for it."""
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / "output").mkdir()
            (Path(d) / "output/volume_refs.csv").write_text(
                "ra_images,volume\nX0000001,Socken A I/8\nX0000002,Annan A I/1\n,Utan A I/2\n", encoding="utf-8")
            with mock.patch.object(shelf, "DATA", Path(d)):
                vids = ["X0000001", "X0000002", "X0000003"]
                self.assertEqual(shelf.only_volumes(vids, []), vids)
                self.assertEqual(shelf.only_volumes(vids, ["socken a i/8"]), ["X0000001"])
                self.assertEqual(shelf.only_volumes(vids, ["X0000003", "Annan"]), ["X0000002", "X0000003"])
                with self.assertRaises(SystemExit):
                    shelf.only_volumes(vids, ["Nowhere"])


def volume(root, vid, images, unread=()):
    """A shelf volume of 20 images (1-2 unlabelled, then Sida 3-20) holding `images`, read by Vision and TrOCR but for `unread`."""
    d = root / "Exempel kyrkoarkiv" / f"A I 1 Husförhörslängder (1800-1810) {vid}"
    (d / "ocr").mkdir(parents=True)
    items = [{"id": f"x_{i}/canvas", "label": {"sv": [f"Bild {i}" + (f" / Sida {i}" if i > 2 else "")]}} for i in range(1, 21)]
    (d / "manifest.json.gz").write_bytes(gzip.compress(json.dumps({"items": items}).encode()))
    for n in images:
        name = f"Bild {n:04d}" + (f" - Sida {n}" if n > 2 else "")
        (d / f"{name}.jpg").write_bytes(b"jpeg" * n)
        (d / "ocr" / f"{name}.vision.tsv").write_text("box\n", encoding="utf-8")
        if n not in unread:
            (d / "ocr" / f"{name}.trocr.tsv").write_text("box\n", encoding="utf-8")
    return d


class Prune(unittest.TestCase):
    def test_settled_volume_only(self):
        """Images fetched for a cited page the check found go to the trash, noted
        in pruned.tsv, and so do filming cards; fetch then leaves them out. Those
        fetched for an unsure page stay, and so does a page TrOCR has not read."""
        with tempfile.TemporaryDirectory() as t:
            root, fam, trash = Path(t) / "archive", Path(t) / "family", Path(t) / "trash"
            (fam / "output").mkdir(parents=True)
            (fam / "output/volume_refs.csv").write_text(
                "ra_images,image_no,image_id,page,ra_years,shelf_image\n"
                "X0000001,10,X0000001,10,1800-1810,\nX0000002,10,X0000002,10,1800-1810,\n", encoding="utf-8")
            (fam / "output/citations_read.tsv").write_text(
                "mh_id\tvid\tcited\tpage\timage\tverdict\tdirect\n"
                "I1\tX0000001\t10\t10\t10\trow found\trow found\n"
                "I1\tX0000002\t10\t10\t10\tunsure\tunsure\n"
                "I2\tX0000002\t15\t15\t15\trow found\trow found\n", encoding="utf-8")
            done = volume(root, "X0000001", [1, 10, 11, 15, 16, 20], unread=[16])
            open_ = volume(root, "X0000002", [10, 11, 15, 16])
            (done / "scout").mkdir()
            (done / "scout" / "Bild 0001.jpg").write_bytes(b"card")
            (root / "frontmatter.tsv").write_text(
                "volume\treference\timage\twhere\tlines\tkind\ttop text\n"
                "X0000001\tSE/X/1\t1\tfront\t3\ttarget\tBÖRJAN\n", encoding="utf-8")
            with mock.patch.object(shelf, "DATA", fam):
                self.assertEqual(prune.prune(root, [fam])[0], 5)   # dry run: 11, 15, the card twice; 16 in X0000002
                self.assertTrue((done / "Bild 0011 - Sida 11.jpg").exists())
                prune.prune(root, [fam], apply=True, trash=trash)
            self.assertEqual(sorted(p.name[:9] for p in done.glob("Bild *.jpg")),
                             ["Bild 0010", "Bild 0016", "Bild 0020"])
            self.assertEqual(sorted(p.name[:9] for p in open_.glob("Bild *.jpg")), ["Bild 0010", "Bild 0011", "Bild 0015"])
            self.assertFalse((done / "scout" / "Bild 0001.jpg").exists())
            self.assertEqual(shelf.pruned(open_), {16})
            self.assertTrue((trash / done.relative_to(root) / "Bild 0015 - Sida 15.jpg").exists())
            self.assertTrue((done / "ocr" / "Bild 0011 - Sida 11.trocr.tsv").exists())
            self.assertEqual(shelf.pruned(done), {1, 11, 15})
            self.assertIn("filming card", note := (done / "pruned.tsv").read_text(encoding="utf-8"))
            self.assertIn("after image 10", note)
            self.assertIn("p. 10: row found on image 10", note)


class Why(unittest.TestCase):
    def test_noted_and_backfilled(self):
        """An image fetch noted keeps its why; the others get today's
        reading, marked backfilled: a citation's image, the one after, a
        filming card, a sweep match, scouted copies."""
        with tempfile.TemporaryDirectory() as t:
            root, fam = Path(t) / "archive", Path(t) / "family"
            (fam / "output").mkdir(parents=True)
            (fam / "output/volume_refs.csv").write_text(
                "ra_images,image_no,image_id,page,ra_years,shelf_image\nX0000001,10,X0000001,10,1800-1810,\n",
                encoding="utf-8")
            d = volume(root, "X0000001", [1, 10, 11, 15, 17])
            (d / "scout").mkdir()
            (d / "scout" / "Bild 0003.jpg").write_bytes(b"scout")
            (root / "frontmatter.tsv").write_text(
                "volume\treference\timage\twhere\tlines\tkind\ttop text\n"
                "X0000001\tSE/X/1\t1\tfront\t3\ttarget\tBÖRJAN\n", encoding="utf-8")
            (root / "sweep").mkdir()
            (root / "sweep" / "gard.tsv").write_text("X0000001\t15\tBild 0015 - Sida 15\tGård\t1.00\tGård\n",
                                                     encoding="utf-8")
            shelf.note_fetch(d, 17, d / "Bild 0017 - Sida 17.jpg", "rush: a viewer link")
            with mock.patch.object(shelf, "DATA", fam):
                got = {p.relative_to(d).as_posix()[:9 + 6 * (p.parent.name == "scout")]: (why, noted)
                       for _, _, p, why, noted in provenance.reasons(root)}
                provenance.run(root, backfill=True)
            self.assertEqual(got["Bild 0001"], ("filming card", False))
            self.assertEqual(got["Bild 0010"], ("cited image 10", False))
            self.assertEqual(got["Bild 0011"], ("after image 10", False))
            self.assertEqual(got["Bild 0015"], ("sweep gard", False))
            self.assertEqual(got["Bild 0017"], ("rush: a viewer link", True))
            self.assertEqual(got["scout/Bild 0003"], ("scout", False))
            noted = shelf.fetched(d)
            self.assertEqual(noted["Bild 0011 - Sida 11.jpg"], "backfilled: after image 10")
            self.assertEqual(noted["Bild 0017 - Sida 17.jpg"], "rush: a viewer link")
            self.assertEqual(shelf.why_kind("backfilled: guess for p. 763"), "guess for")
            self.assertIn("cited", shelf.why_summary(d, top=9))


if __name__ == "__main__":
    unittest.main()
