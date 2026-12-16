"""Step statuses (sg/common/status.py) and the pipeline's BUILD.json record."""
import subprocess
import sys
import unittest
from datetime import datetime

from sg import pipeline
from sg.common import status, version


class Statuses(unittest.TestCase):
    def test_ok_warned_skipped_failed(self):
        self.assertEqual(status.read(0, "progress\n"), ("ok", "", []))
        v, said, w = status.read(0, "warning: a (do b)\nwarning: c\n")
        self.assertEqual((v, said, w), ("warned", "a (do b) (and 1 more)", ["a (do b)", "c"]))
        self.assertEqual(status.read(status.SKIPPED, "skipped: no tree\n")[:2], ("skipped", "no tree"))
        self.assertEqual(status.read(1, "Traceback\n  ...\nValueError: bad\n")[:2],
                         ("failed", "ValueError: bad"))
        self.assertEqual(status.read(2, "")[:2], ("failed", "exit status 2"))

    def test_a_step_says_its_status(self):
        """skip() exits with SKIPPED and its reason; fail() says what to do."""
        code = ("from sg.common import status; status.warn('w', 'do x'); "
                "status.skip('nothing to read') if sys.argv[1] == 's' else status.fail('m', 'do y')")
        for arg, want in (("s", ("skipped", "nothing to read")), ("f", ("failed", "error: m (do y)"))):
            p = subprocess.run([sys.executable, "-c", "import sys; " + code, arg],
                               capture_output=True, text=True)
            self.assertEqual(status.read(p.returncode, p.stderr)[:2], want)
            self.assertIn("w (do x)", status.read(p.returncode, p.stderr)[2])


class Pipeline(unittest.TestCase):
    def test_needs(self):
        cfg = {"gedcom": {"file": "x.ged"}}
        self.assertIsNone(pipeline._missing("tree", cfg))
        self.assertIsNone(pipeline._missing("home", {}))
        self.assertEqual(pipeline._missing("genome", cfg),
                         "no [segment_exports] in family.toml or notes/accessions.toml")
        self.assertEqual(pipeline._missing("phasing", cfg), "no [raw_kits] in family.toml")
        self.assertEqual(pipeline._missing("icw", {"segment_exports": [{}]}),
                         "no [icw] in family.toml or notes/accessions.toml")

    def test_build_record(self):
        stages = [pipeline.StepResult("a", "ok", 1.24, "asked"),
                  pipeline.StepResult("b", "warned", 2, "asked", warnings=["w"]),
                  pipeline.StepResult("c", "failed", 0, "asked", error="KeyError: 'x'", exit=1, lines=["..."])]
        rec = pipeline.build_record(datetime(2026, 1, 1), stages, pipeline._state(stages, True), "look at b")
        self.assertEqual(rec["status"], "failed")
        self.assertEqual(rec["counts"], {"ok": 1, "warned": 1, "failed": 1})
        self.assertEqual(rec["steps"][0], {"name": "a", "status": "ok", "seconds": 1.2, "reason": "asked"})
        self.assertEqual(rec["steps"][2]["error"], "KeyError: 'x'")
        self.assertNotIn("lines", rec["steps"][2])
        self.assertEqual(set(rec["code"]), {"commit", "branch", "tag", "dirty", "pushed", "label", "pinned", "ref"})
        self.assertLessEqual({"formats-ftdna", "formats-myheritage", "formats-gedcom"},
                             {p["id"] for p in rec["rules"]["packs"]})
        self.assertEqual(pipeline._state(stages[:2], True), "warned")
        stages[0].web = {"h": {"requests": 3, "retried": 0, "refused": 0, "failed": 0,
                               "bytes": 9, "seconds": 1.0, "waited": 2.0}}
        rec = pipeline.build_record(datetime(2026, 1, 1), stages, "failed")
        self.assertEqual(rec["steps"][0]["web"]["h"]["requests"], 3)
        self.assertEqual(rec["web"]["h"]["waited"], 2.0)
        self.assertNotIn("web", rec["steps"][1])
        self.assertIn("[web: 3 requests, 2 s waiting]", stages[0].summary("x"))
        self.assertEqual(pipeline._state(stages, False), "running")


class Versions(unittest.TestCase):
    def test_pinned_when_pushed(self):
        sha = "0123456789abcdef0123456789abcdef01234567"
        v = version.Version(sha, "main", None, False, True)
        self.assertEqual((v.pinned, v.ref, v.label), (True, sha, "0123456"))
        self.assertEqual(version.Version(sha, "x", "week/2026-W51", True, True).ref, sha)   # dirty: a label only
        self.assertEqual(version.Version(sha, "x", "week/2026-W51", True, True).label, "week/2026-W51+dirty")
        self.assertEqual(version.Version(sha, "x", None, False, False).ref, "main")
        self.assertEqual(version.Version(None, None, None, False, False).label, "unknown")

    def test_this_checkout(self):
        v = version.current()
        self.assertTrue(v.commit is None or len(v.commit) == 40)


if __name__ == "__main__":
    unittest.main()
