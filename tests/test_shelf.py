import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).parents[1] / "register_ocr"))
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


if __name__ == "__main__":
    unittest.main()
