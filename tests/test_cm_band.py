"""The band a name join is weighed against (relationship_check.contradicted).
Its two ends are read differently: the ceiling is a percentile, the floor
is the simulated minimum. Synthetic distributions only."""

import sys
import unittest
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sg.genetics import relationship_check as rc  # noqa: E402


def dist(values):
    """A distribution in the shape `distributions()` returns, keyed for a
    path of (2, 2, False) -- second cousins."""
    return {(4, 2, False): (np.array(values, dtype=float), None)}


class Band(unittest.TestCase):
    def setUp(self):
        # a long low tail, as real distant relationships have
        self.d = dist([7, 20, 40] + list(range(60, 560, 5)))
        self.steps = (2, 4, False)          # g=2, r=2 -> key (4, 2, False)

    def test_no_opinion_without_a_path(self):
        self.assertEqual(rc.contradicted(self.d, None, 500), (None, ""))

    def test_no_opinion_when_the_path_is_not_simulated(self):
        self.assertEqual(rc.contradicted(self.d, (9, 9, False), 10), (None, ""))

    def test_a_total_inside_the_band_is_not_contradicted(self):
        self.assertFalse(rc.contradicted(self.d, self.steps, 200)[0])

    def test_far_above_the_ceiling_is_contradicted(self):
        odd, band = rc.contradicted(self.d, self.steps, 5000)
        self.assertTrue(odd)
        self.assertEqual(band.split("–")[0], "7")      # floor is the minimum

    def test_the_long_low_tail_is_not_cut_off_by_a_percentile(self):
        # 20 cM sits below the 1st percentile but above the simulated
        # minimum: ordinary bad luck, not evidence against the join.
        self.assertGreater(np.percentile(self.d[(4, 2, False)][0], 1), 20)
        self.assertFalse(rc.contradicted(self.d, self.steps, 20)[0])

    def test_below_everything_ever_simulated_is_contradicted(self):
        self.assertTrue(rc.contradicted(self.d, self.steps, 6)[0])

    def test_a_tight_distribution_still_rejects_an_undershoot(self):
        tight = dist(list(range(408, 900)))          # first cousins
        self.assertTrue(rc.contradicted(tight, self.steps, 20)[0])
        self.assertFalse(rc.contradicted(tight, self.steps, 500)[0])


if __name__ == "__main__":
    unittest.main()
