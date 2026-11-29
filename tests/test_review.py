"""review.py: queues in output/review/, judgements appended to notes/reviews.tsv."""
import json
import tempfile
import unittest
from pathlib import Path

from sg.views import review

QUEUE = ("key\tgroup\tscore\ttitle\tdetail\tclaim\timage\tbox\tlink\n"
         "P1 V1 12\trow found\t1.2\tAnna Svensdotter (✻ 1840)\tborn 3 maj 1840\tthis line is hers: “Anna Svensd.”\t"
         "archive/x/Bild 0012.jpg\t0.1 0.3 0.2 0.02\t\n"
         "P2 V1 12\tunsure\t0.7\tPer Persson\t\tthis line is his: “Pehr”\t\t\t\n")


class TestReview(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.out, self.notes = Path(self.tmp.name) / "output", Path(self.tmp.name) / "notes"
        (self.out / "review").mkdir(parents=True)
        self.notes.mkdir()
        (self.out / "review" / "citations.tsv").write_text(QUEUE, encoding="utf-8")

    def tearDown(self):
        self.tmp.cleanup()

    def page(self):
        return json.loads(review.data(self.out, self.notes, ""))

    def test_queue_read_unreviewed(self):
        d = self.page()
        self.assertEqual(d["queue"], "citations")
        self.assertEqual([i["key"] for i in d["items"]], ["P1 V1 12", "P2 V1 12"])
        self.assertEqual(d["items"][0]["judged"], "")

    def test_save_newest_counts(self):
        post = lambda v, note="": review.save_post(self.out, self.notes, json.dumps(
            dict(queue="citations", key="P1 V1 12", judged=v, note=note)))
        post("wrong")
        post("right", "the birth\tagrees")
        item = self.page()["items"][0]
        self.assertEqual((item["judged"], item["note"], item["changed"]), ("right", "the birth agrees", False))
        kept = (self.notes / "reviews.tsv").read_text(encoding="utf-8").splitlines()
        self.assertEqual(len(kept), 3)                       # header and two judgements, appended
        self.assertIn("this line is hers", kept[2])          # the claim as judged

    def test_changed_claim(self):
        review.save_post(self.out, self.notes, json.dumps(dict(queue="citations", key="P2 V1 12", judged="wrong")))
        (self.out / "review" / "citations.tsv").write_text(QUEUE.replace("“Pehr”", "“Per Persson”"), encoding="utf-8")
        self.assertTrue(self.page()["items"][1]["changed"])

    def test_refused(self):
        for q in (dict(queue="citations", key="P9", judged="right"),
                  dict(queue="citations", key="P1 V1 12", judged="maybe"),
                  dict(queue="nothing", key="P1 V1 12", judged="right")):
            with self.assertRaises(ValueError):
                review.save_post(self.out, self.notes, json.dumps(q))
        self.assertFalse((self.notes / "reviews.tsv").exists())


if __name__ == "__main__":
    unittest.main()
