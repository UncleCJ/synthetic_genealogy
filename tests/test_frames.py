import unittest

from sg.common import lineage as lin


class Translate(unittest.TestCase):
    def test_up_to_the_mothers_frame(self):
        self.assertEqual(lin.translate("MFF", "M", ""), "FF")
        self.assertEqual(lin.translate("M", "M", ""), "")       # the mother herself
        self.assertIsNone(lin.translate("FMF", "M", ""))        # the father's side: outside her frame

    def test_down_and_back(self):
        for code in ("FF", "MFM", ""):
            self.assertEqual(lin.translate(lin.translate(code, "", "M"), "M", ""), code)

    def test_cousins_meet_at_a_shared_ancestor(self):
        # the shared ancestor is FMF from the proband and MFF from the cousin
        self.assertEqual(lin.translate("MFFM", "MFF", "FMF"), "FMFM")
        self.assertIsNone(lin.translate("MM", "MFF", "FMF"))
        self.assertIsNone(lin.translate(None, "", "M"))

    def test_role_frames(self):
        self.assertEqual(lin.translate("MF", lin.ROLE_FRAME["mother"], ""), "F")
        self.assertEqual(lin.translate("MF", lin.ROLE_FRAME["child"], ""), "MF")


if __name__ == "__main__":
    unittest.main()
