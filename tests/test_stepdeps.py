import json
import os
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

from sg.common import stepdeps
from sg.common.config import ROOT

SCRIPT = """
from pathlib import Path
import os
here = Path(__file__).parent
text = (here / "in.txt").read_text()
memo = here / "memo.txt"
memo.write_text(memo.read_text() + "x")      # read and rewritten: an output
os.listdir(here / "shelf")
(here / "out.txt").write_text(text.upper())
"""


class StepDepsTest(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        (self.tmp / "shelf").mkdir()
        (self.tmp / "in.txt").write_text("a")
        (self.tmp / "memo.txt").write_text("")
        (self.tmp / "step.py").write_text(SCRIPT)
        self.cmd = [str(self.tmp / "step.py")]

    def entry(self):
        trace = self.tmp / "trace.json"
        started = time.time_ns()
        subprocess.run([sys.executable, "-m", "sg.common.stepdeps", str(trace), "--", *self.cmd],
                       check=True, cwd=ROOT)
        e = stepdeps.fingerprint(json.loads(trace.read_text()), [self.tmp.resolve(), self.tmp], started)
        return dict(e, cmd=self.cmd)

    def test_reads_writes_and_listings(self):
        e = self.entry()
        self.assertTrue(any(p.endswith("in.txt") for p in e["inputs"]))
        self.assertTrue(any(p.endswith("step.py") for p in e["inputs"]))
        self.assertTrue(any(p.endswith("out.txt") for p in e["outputs"]))
        self.assertTrue(any(p.endswith("shelf") for p in e["dirs"]))
        self.assertTrue(any(p.endswith("memo.txt") for p in e["outputs"]))
        self.assertFalse(any(p.endswith("memo.txt") for p in e["inputs"]))
        self.assertEqual(stepdeps.changed(e, self.cmd), "")

    def test_what_makes_a_step_run(self):
        e = self.entry()
        self.assertEqual(stepdeps.changed(e, self.cmd + ["--x"]), "command changed")
        self.assertEqual(stepdeps.changed(None, self.cmd), "not run before")
        os.utime(self.tmp / "in.txt", ns=(1, 1))             # same bytes, new mtime
        self.assertEqual(stepdeps.changed(e, self.cmd), "")
        (self.tmp / "shelf" / "page.json").write_text("{}")
        self.assertEqual(stepdeps.changed(e, self.cmd), "shelf/ listing changed")
        (self.tmp / "shelf" / "page.json").unlink()
        (self.tmp / "in.txt").write_text("b")
        self.assertEqual(stepdeps.changed(e, self.cmd), "in.txt changed")
        (self.tmp / "in.txt").write_text("a")
        (self.tmp / "out.txt").unlink()
        self.assertEqual(stepdeps.changed(e, self.cmd), "out.txt missing")

    def test_repository_files_relative_to_the_checkout(self):
        """The record is shared by every checkout of the data folder: code
        is kept relative to the repository, so a run from another worktree
        compares this checkout's files, not that worktree's."""
        trace = self.tmp / "trace.json"
        started = time.time_ns()
        subprocess.run([sys.executable, "-m", "sg.common.stepdeps", str(trace), "--", *self.cmd],
                       check=True, cwd=ROOT)
        e = dict(stepdeps.fingerprint(json.loads(trace.read_text()), [ROOT, self.tmp], started),
                 cmd=self.cmd)
        self.assertIn("repo:sg/common/stepdeps.py", e["inputs"])
        self.assertIsNone(stepdeps._ours(":memory:", [ROOT]))
        conf = ROOT / "family.toml"         # inside the repository, kept absolute
        self.assertEqual(stepdeps._ours(conf, [ROOT, self.tmp, conf]), str(conf))
        self.assertTrue(any(p == str(self.tmp / "in.txt") for p in e["inputs"]))
        self.assertEqual(stepdeps.changed(e, self.cmd), "")
        size = e["inputs"]["repo:sg/common/stepdeps.py"][0]
        e["inputs"]["repo:sg/common/stepdeps.py"] = [size, 1, "0" * 64]   # another checkout's copy
        self.assertEqual(stepdeps.changed(e, self.cmd), "stepdeps.py changed")

    def test_a_module_step_records_its_own_source(self):
        """`-m module`: the module's own file is an input (runpy takes it out
        of sys.modules again before the trace is written)."""
        (self.tmp / "stepmod.py").write_text("x = 1\n")
        trace = self.tmp / "trace.json"
        subprocess.run([sys.executable, "-m", "sg.common.stepdeps", str(trace), "--", "-m", "stepmod"],
                       check=True, cwd=ROOT, env={**os.environ, "PYTHONPATH": str(self.tmp)})
        e = stepdeps.fingerprint(json.loads(trace.read_text()), [ROOT, self.tmp], time.time_ns())
        self.assertIn(str(self.tmp / "stepmod.py"), e["inputs"])


if __name__ == "__main__":
    unittest.main()
