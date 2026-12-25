import tempfile
import unittest
from pathlib import Path

from sg.common import atomic


class AtomicWrite(unittest.TestCase):
    def test_replaces_whole_and_leaves_no_temporary(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "cache.json"
            p.write_text("old", encoding="utf-8")
            atomic.write(p, '{"å": 1}')
            self.assertEqual(p.read_bytes(), '{"å": 1}'.encode("utf-8"))
            atomic.write(p, b"\x00\x01")
            self.assertEqual(p.read_bytes(), b"\x00\x01")
            self.assertEqual([q.name for q in Path(d).iterdir()], ["cache.json"])

    def test_makes_the_folder(self):
        with tempfile.TemporaryDirectory() as d:
            atomic.write(Path(d) / "cache" / "a.json", "{}")
            self.assertEqual((Path(d) / "cache" / "a.json").read_text(encoding="utf-8"), "{}")


if __name__ == "__main__":
    unittest.main()
