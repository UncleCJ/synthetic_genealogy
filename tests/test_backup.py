import tempfile
import unittest
from pathlib import Path

from sg import site


class ShelfParts(unittest.TestCase):
    def test_cited_open_volumes_only(self):
        with tempfile.TemporaryDirectory() as d:
            D = Path(d)
            (D / "output").mkdir()
            (D / "output" / "volume_refs.csv").write_text("person,ra_images\n@I1@,C001\n@I2@,C002\n", encoding="utf-8")
            shelf = D / "archive" / "Socken kyrkoarkiv"
            for name in ("A I 1 Husförhörslängder (1850-1855) C001",     # cited, open
                         "A II a 2 Församlingsböcker (1924-1943) C002",   # cited, within 110 years
                         "A I 2 Husförhörslängder (1856-1860) C003"):     # another family's
                (shelf / name / "ocr").mkdir(parents=True)
                (shelf / name / "Bild 0001.jpg").write_bytes(b"x")
                (shelf / name / "ocr" / "Bild 0001.vision.tsv").write_text("", encoding="utf-8")
                (shelf / name / "volume.md").write_text("", encoding="utf-8")
            (D / "archive" / "cookie.txt").write_text("secret", encoding="utf-8")
            (D / "archive" / "structure.tsv").write_text("", encoding="utf-8")
            files, held_back = site.shelf_parts(D)
            names = [n for _, n in files]
            self.assertEqual(len(held_back), 1)
            self.assertIn("Socken kyrkoarkiv/A I 1 Husförhörslängder (1850-1855) C001/Bild 0001.jpg", names)
            self.assertIn("structure.tsv", names)
            self.assertIn("Socken kyrkoarkiv/A II a 2 Församlingsböcker (1924-1943) C002/volume.md", names)
            self.assertFalse([n for n in names if n.endswith((".jpg", ".tsv")) and "C002" in n])
            self.assertFalse([n for n in names if "C003" in n or "cookie" in n])


    def test_cited_images_only(self):
        with tempfile.TemporaryDirectory() as d:
            D = Path(d)
            (D / "output").mkdir()
            (D / "output" / "volume_refs.csv").write_text(
                "person,ra_images,image_id,image_no,shelf_image\n@I1@,C001,,,2\n", encoding="utf-8")
            vol = D / "archive" / "Socken kyrkoarkiv" / "A I 1 Husförhörslängder (1850-1855) C001"
            (vol / "ocr").mkdir(parents=True)
            for n in (2, 3):
                (vol / f"Bild 000{n}.jpg").write_bytes(b"x")
                (vol / "ocr" / f"Bild 000{n}.vision.tsv").write_text("", encoding="utf-8")
            (vol / "volume.md").write_text("", encoding="utf-8")
            names = {n.rsplit("/", 1)[-1] for _, n in site.shelf_parts(D, cited_only=True)[0]}
            self.assertEqual(names, {"Bild 0002.jpg", "Bild 0002.vision.tsv", "volume.md"})



class ReadText(unittest.TestCase):
    def test_recent_volumes_text_left_out(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "citations_read.tsv"
            p.write_text("mh_id\tvolume\tverdict\tname_read\tfarm_read\n"
                         "@I1@\tByn A I/1\trow found\tAnna Ek\tGården\n"
                         "@I2@\tByn A II a/9\trow found\tBo Ek\tTorpet\n", encoding="utf-8")
            out = site.without_private(p, "citations_read.tsv", {"Byn A II a/9"}).decode()
            self.assertIn("Anna Ek", out)
            self.assertNotIn("Bo Ek", out)
            self.assertIn("@I2@\tByn A II a/9\trow found\t\t", out)
            h = Path(d) / "households_read.tsv"
            h.write_text("mh_id\tvolume\tname_read\n@I2@\tByn A II a/9\tBo Ek\n", encoding="utf-8")
            self.assertNotIn("Bo Ek", site.without_private(h, "households_read.tsv", {"Byn A II a/9"}).decode())
            self.assertIsNone(site.without_private(h, "other.tsv", {"Byn A II a/9"}))


class SiteBuild(unittest.TestCase):
    def _cfg(self, d):
        D = Path(d) / "data"
        (D / "output").mkdir(parents=True)
        (D / "notes").mkdir()
        (D / "output" / "index.html").write_text("<p>views</p>", encoding="utf-8")
        (D / "notes" / "errata.toml").write_text("", encoding="utf-8")
        return {"data_dir": D}

    def test_folder_build(self):
        with tempfile.TemporaryDirectory() as d:
            cfg = self._cfg(d)
            n = site.write(cfg, Path(d) / "build")
            names = sorted(p.relative_to(Path(d) / "build").as_posix()
                           for p in (Path(d) / "build").rglob("*") if p.is_file())
            self.assertEqual(n, len(names))
            self.assertIn("index.html", names)
            self.assertIn("notes/errata.toml", names)
            self.assertIn("serve.py", names)
            site.write(cfg, Path(d) / "build")            # an earlier build is replaced
            with self.assertRaises(SystemExit):
                site.write(cfg, cfg["data_dir"] / "output")  # never into the data folder

    def test_public_and_undeclared_read_text_stop(self):
        with tempfile.TemporaryDirectory() as d:
            cfg = self._cfg(d)
            with self.assertRaises(SystemExit):
                list(site.entries(cfg, "public"))
            (cfg["data_dir"] / "output" / "baptisms_read.tsv").write_text("volume\tname_read\n", encoding="utf-8")
            with self.assertRaises(SystemExit):
                list(site.entries(cfg, "contributor"))
            self.assertTrue(list(site.entries(cfg, "me")))


if __name__ == "__main__":
    unittest.main()
