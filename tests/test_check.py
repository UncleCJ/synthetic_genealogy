"""The unlock map (check(1)) for an empty, a partial and a full synthetic
family, for files received but not wired, and after a build."""
import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path

from sg import check, pipeline
from sg.common import version
from sg.views import homeview, viewkit
from tests.test_intake import downloads

FAMILY = 'data_dir = "."\n[people.anna]\nname = "Anna Example"\nrole = "child"\n'
TREE = '[gedcom]\nfile = "family_tree.ged"\n'
RAW = ('[raw_kits]\nmother = "dagmar_raw.csv.gz"\n[raw_kits.children]\nanna = "anna_raw.csv.gz"\n'
       'bertil = "bertil_raw.csv.gz"\ncecilia = "cecilia_raw.csv.gz"\n')
REGISTER = ('[[segment_exports]]\nplatform = "FTDNA"\nsubject = "anna"\nkit = "B000001"\n'
            '[[icw]]\nkind = "ga_nodes_edges"\nsubject = "anna"\nplatform = "FTDNA"\n'
            'nodes = "autocluster/nodes.csv"\nedges = "autocluster/edges.csv"\n')
FILES = ["family_tree.ged", "dagmar_raw.csv.gz", "anna_raw.csv.gz", "bertil_raw.csv.gz", "cecilia_raw.csv.gz",
         "B000001_Chromosome_Browser_Results_20260108.csv", "autocluster/nodes.csv", "autocluster/edges.csv"]


def family(folder: Path, toml: str, register: str = "", files=()) -> Path:
    """A data folder: family.toml, the accession register and empty files."""
    for name, text in (("family.toml", toml), ("notes/accessions.toml", register),
                       *((f"input/{f}", "") for f in files)):
        if text or name.startswith("input/"):
            (folder / name).parent.mkdir(parents=True, exist_ok=True)
            (folder / name).write_text(text, encoding="utf-8")
    return folder


class TestCheck(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.dir = Path(self._tmp.name)

    def printed(self) -> str:
        """What `sg check DATA_DIR` prints; it must leave the folder as it was."""
        before = sorted(self.dir.rglob("*"))
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            check.main([str(self.dir)])
        self.assertEqual(before, sorted(self.dir.rglob("*")))
        return out.getvalue()

    def test_empty(self):
        text = self.printed()
        self.assertIn("you can't see anything yet", text)
        self.assertIn("The next file worth getting: a family tree.", text)
        self.assertIn("It adds Family, Geography, Archives, Work list", text)

    def test_partial(self):
        family(self.dir, FAMILY + TREE, files=["family_tree.ged"])
        f = check.look(self.dir)
        self.assertEqual(f.having("wired"), {"gedcom"})
        self.assertEqual(list(check.views(check.steps({"gedcom"}))), ["Family", "Geography", "Archives", "Work list"])
        text = self.printed()
        self.assertIn("The next file worth getting: a segment list.\n  It adds Genome (", text)
        self.assertIn("docs/myheritage-download.md", text)
        self.assertIn("with a segment list and shared matches: step icw", text)

    def test_full(self):
        family(self.dir, FAMILY + TREE + RAW, REGISTER, FILES)
        self.assertEqual(check.look(self.dir).having("wired"), set(check.KINDS))
        text = self.printed()
        self.assertIn("Genome       not built yet", text)
        self.assertNotIn("Not yet:", text)
        self.assertIn("Nothing more to get", text)

    def test_received_but_not_wired(self):
        downloads(self.dir)
        f = check.look(self.dir)
        self.assertEqual(f.having("received"), {"gedcom", "segment_exports"})
        self.assertEqual(f.unknown, 2)
        text = self.printed()
        self.assertIn("Genome       once wired", text)
        self.assertIn("--write saves the draft", text)
        family(self.dir, FAMILY)            # a family.toml intake will not write over
        self.assertIn("to merge by hand", self.printed())

    def test_named_but_not_there(self):
        family(self.dir, FAMILY + TREE + RAW, REGISTER, [f for f in FILES if "bertil" not in f and "edges" not in f])
        f = check.look(self.dir)
        self.assertEqual(f.holdings["raw_kits"].files, ["bertil_raw.csv.gz"])
        self.assertEqual(f.having("lost"), {"raw_kits", "icw"})
        text = self.printed()
        self.assertIn("put back bertil_raw.csv.gz, or correct family.toml", text)
        self.assertIn("with raw DNA kits: steps phasing", text)
        self.assertNotIn("next file worth getting", text)

    def test_an_export_in_several_files(self):
        family(self.dir, FAMILY, '[[segment_exports]]\nplatform = "FTDNA"\nsubject = "anna"\n'
               'file = ["page1.csv", "page2.csv"]\ndate = "2026-01-08"\n', ["page1.csv"])
        self.assertEqual(check.look(self.dir).holdings["segment_exports"], check.Holding("lost", ["page2.csv"]))

    def test_the_last_build(self):
        """Steps stand as BUILD.json's statuses say; a step skipped for lack
        of a file that has come since is not built yet."""
        family(self.dir, FAMILY + TREE, REGISTER, FILES)
        built = [pipeline.StepResult("tree", "ok"),
                 pipeline.StepResult("family", "skipped", reason=pipeline.UNCHANGED + "; last run warned: x"),
                 pipeline.StepResult("volumes", "warned", warnings=["3 places without coordinates"]),
                 pipeline.StepResult("geography", "failed", error="KeyError: 'x'", exit=1),
                 pipeline.StepResult("genome", "skipped", reason=pipeline._missing("genome", {"gedcom": {}}) or "")]
        (self.dir / "output").mkdir()
        (self.dir / "output" / "BUILD.json").write_text(json.dumps({"steps": [s.record() for s in built]}))
        text = self.printed()
        for line in ("Family       built ", "Archives     warned ", "Geography    failed ", "Genome       not built yet",
                     "residences   not in last build", "geography    failed: KeyError: 'x'",
                     "volumes      warned: 3 places without coordinates"):
            self.assertIn(line, text)

    def test_the_words_cover_the_requirements(self):
        """Every part of family.toml in NEEDS has its words, every view a
        step that writes it, every guide its doc."""
        self.assertEqual({k for need in pipeline.NEEDS.values() for k in need}, set(check.KINDS))
        self.assertEqual(list(check.views([n for n, *_ in pipeline.STEPS])), [t for _, t in viewkit.VIEWS])
        self.assertEqual(set(homeview.ABOUT), {p for p, _ in viewkit.VIEWS})
        for kind in check.KINDS.values():
            if kind.guide:
                self.assertTrue(version.source_url(kind.guide))


if __name__ == "__main__":
    unittest.main()
