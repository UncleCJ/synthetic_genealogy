"""sg taint: private names and kits found in added lines, on synthetic data."""
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sg import taint  # noqa: E402


class Taint(unittest.TestCase):
    def setUp(self):
        self.d = Path(tempfile.mkdtemp())
        (self.d / "notes").mkdir()
        (self.d / "family.toml").write_text(
            '[match_filter]\nfamily_names = ["Anna Example (Test) c/o Bo", "Bo Ex"]\n'
            'family_kits = ["X12345"]\n'
            '[people.anna]\nname = "Anna"\ndisplay = "Anna /Example/"\nftdna = "Y99999"\n')
        (self.d / "notes/taint.txt").write_text("Cecilia Sample  # a cousin\n!Bo Public\nBo Public\n")
        self.words = taint.terms({"data_dir": self.d, "shared_dir": None})

    def test_terms(self):
        self.assertEqual(self.words, {"anna example", "bo ex", "x12345", "y99999", "cecilia sample"})

    def test_hits(self):
        lines = [("a.py", 1, '("Anna /Example/"): the name'),
                 ("a.py", 2, "kit X12345 here"),
                 ("a.py", 3, "Andersson alone, Anna alone, Annaexample"),
                 ("b.md", 4, "CECILIA  SAMPLE wrote")]
        self.assertEqual([(p, n) for p, n, _ in taint.hits(lines, self.words)],
                         [("a.py", 1), ("a.py", 2), ("b.md", 4)])


if __name__ == "__main__":
    unittest.main()
