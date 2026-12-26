"""Step statuses (sg/common/status.py) and the pipeline's BUILD.json record."""
import io
import os
import subprocess
import sys
import tempfile
import time
import unittest
from contextlib import redirect_stderr, redirect_stdout
from datetime import datetime
from pathlib import Path
from unittest import mock

from sg import pipeline
from sg.common import config, status, version
from sg.store import tree_store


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


class TestProgress(unittest.TestCase):
    def test_the_clock_keeps_the_phases_worth_reading(self):
        c = status.Clock()
        c.phases = {"link events": 1844.0, "municipalities": 0.4}
        self.assertEqual(c.said(), {"seconds, link events": 1844.0})

    def test_the_clock_says_how_far_it_has_come(self):
        """Only while a phase runs long, and with what is left."""
        c, said = status.Clock(), io.StringIO()
        with redirect_stderr(said):
            c.tick(10, 100, "places looked up")          # too soon to say anything
            c.last = time.monotonic() - 60
            c.t = time.monotonic() - 100                 # 100 s for 10 of 100
            c.tick(10, 100, "places looked up")
        self.assertEqual(status.read_progress(said.getvalue()), ("places looked up", 10, 100, 15))
        self.assertIsNone(status.read_progress("places looked up: 10 of 100"))

    def test_a_step_is_heard_while_it_runs_and_its_log_is_spared(self):
        said = io.StringIO()
        code = ("import sys; from sg.common import status; print('out'); "
                "status.progress('places', 1, 9, 2); print('err', file=sys.stderr)")
        with tempfile.TemporaryDirectory() as d, redirect_stdout(said):
            script = Path(d) / "step.py"
            script.write_text(code, encoding="utf-8")
            done = pipeline._traced([str(script)], Path(d) / "trace.json", dict(os.environ))
        self.assertEqual(done, (0, "out\n", "err\n"))
        self.assertIn("places: 1 of 9, about 2 min left", said.getvalue())


class TestUnasked(unittest.TestCase):
    """A step that left questions unasked runs again, once it may ask."""

    def step(self, entry, offline):
        ran = mock.Mock(side_effect=KeyboardInterrupt)      # far enough: it was run
        with tempfile.TemporaryDirectory() as d, mock.patch.object(pipeline, "_traced", ran), \
                mock.patch.object(pipeline.stepdeps, "changed", return_value=""), \
                mock.patch.dict(os.environ, {"SG_OFFLINE": "1" if offline else ""}):
            cfg = {"data_dir": config.DataDir(d), "gedcom": {"file": "x.ged"}}
            try:
                return pipeline._step("places", ["-m", "x"], {}, cfg, {"places": entry}, False).reason
            except KeyboardInterrupt:
                return "ran"

    def test_only_with_the_network(self):
        self.assertEqual(self.step({"unasked": 3}, offline=False), "ran")
        self.assertEqual(self.step({"unasked": 3}, offline=True), pipeline.UNCHANGED)
        self.assertEqual(self.step({}, offline=False), pipeline.UNCHANGED)


class TestClean(unittest.TestCase):
    """Only what the steps made goes."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.data = Path(tmp.name).resolve()
        kept = ["input/tree.ged", "notes/research/INDEX.md", "cache/geocode_private.json", "family.toml",
                "output/citations_read.tsv", "output/review/rows.tsv", "output/logs/pipeline_1.md", "store/tree_notes.md"]
        made = ["output/family.html", "output/BUILD.json", "output/report.txt"]
        for name in kept + made:
            (self.data / name).parent.mkdir(parents=True, exist_ok=True)
            (self.data / name).write_text("x", encoding="utf-8")
        self.kept = kept
        self.cfg = {"data_dir": config.DataDir(self.data)}
        self.store = tree_store.Store(self.data / "store" / "tree.sqlite")
        # a step's record names what it wrote elsewhere too: a cache, notes
        wrote = [str(self.data / n) for n in ("output/family.html", "notes/research/INDEX.md",
                                              "cache/geocode_private.json", "store/tree.sqlite")]
        pipeline.stepdeps.save(self.cfg, {"family": {"inputs": {}, "dirs": {}, "outputs": wrote}})

    def files(self):
        return sorted(p.relative_to(self.data).as_posix() for p in self.data.rglob("*") if p.is_file())

    def test_the_rest_stays(self):
        self.store.db.close()
        self.assertEqual(pipeline.clean(self.cfg), 5)       # the three made, the steps' record, the database
        self.assertEqual(self.files(), sorted(self.kept))

    def test_edits_not_saved_stop_it(self):
        self.store.db.execute("insert into source (id, title, origin) values ('s1', 'A book', 'edit:x')")
        self.store.db.commit()
        self.store.db.close()
        before = self.files()
        with self.assertRaises(RuntimeError):
            pipeline.clean(self.cfg)
        self.assertEqual(self.files(), before)

    def test_not_while_a_run_is_going(self):
        self.store.db.close()
        (self.data / "output" / ".pipeline.lock").write_text(f"{os.getpid()} now", encoding="utf-8")
        with self.assertRaises(SystemExit):
            pipeline.clean(self.cfg)
        self.assertTrue((self.data / "output" / "family.html").exists())


if __name__ == "__main__":
    unittest.main()
