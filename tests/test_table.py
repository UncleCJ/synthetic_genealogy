"""table.py (experiments/register_ocr): printed register pages as tables, on made-up lines."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parents[1] / "experiments/register_ocr"))
import table  # noqa: E402


def L(x, y, t, w=0.12, h=0.02):
    return (x, y, w, h, t, "")


class TestTable(unittest.TestCase):
    def test_piles(self):
        xs = [0.02] * 30 + [0.021] * 10 + [0.23] * 25 + [0.245] * 5 + [0.38] * 20 + [0.6]
        self.assertEqual(table.piles(xs), [0.02, 0.23, 0.38])     # 0.245 merges, 0.6 too rare

    def test_column_of(self):
        starts = [0.02, 0.23, 0.38]
        self.assertEqual([table.column_of(x, starts) for x in (0.01, 0.22, 0.30, 0.9)], [0, 1, 1, 2])

    def test_page_table(self):
        cols = [(0.02, "name"), (0.23, "date"), (0.38, "in")]
        lines = [L(0.3, 0.05, "Födelse"),                          # above the body
                 L(0.02, 0.20, "Per Olof Nilsson"), L(0.23, 0.205, "80 3/6"), L(0.38, 0.20, "Byn 1901"),
                 L(0.02, 0.25, "h. Anna Lisa"), L(0.23, 0.252, "82 1/1"),
                 L(0.02, 0.30, "s. Karl Johan"), L(0.25, 0.30, "05 9/9")]
        t = table.page_table(lines, cols)
        self.assertEqual([r[0] for r in t], ["Per Olof Nilsson", "h. Anna Lisa", "s. Karl Johan"])
        self.assertEqual((t[0][1], t[0][2]), ("80 3/6", "Byn 1901"))
        self.assertEqual(t[2][1], "05 9/9")
        self.assertNotIn(2, t[1])


if __name__ == "__main__":
    unittest.main()
