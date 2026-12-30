"""A newcomer's first run: a made-up family's files through intake and the
whole pipeline (without its tests step), as `sg intake --write`, `sg start`
and `sg pipeline` run them. Nothing may fail, and nothing may ask the network."""
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from sg import pipeline, start
from sg.readers import gedcom_io, intake

STEPS = [name for name, *_ in pipeline.STEPS if name != "tests"]


def _person(n, name, sex, born, *links):
    return (f"0 @I{n}@ INDI\n1 NAME {name}\n1 SEX {sex}\n1 BIRT\n2 DATE {born}\n2 PLAC Vadstena\n"
            + "".join(f"1 {tag} @F{f}@\n" for tag, f in links))


def _couple(n, husband, wife, *children):
    return (f"0 @F{n}@ FAM\n1 HUSB @I{husband}@\n1 WIFE @I{wife}@\n"
            + "".join(f"1 CHIL @I{c}@\n" for c in children))


# Anna's cousin Erik: both descend from Karl and Maria. Anna isn't first in the file.
TREE = ("0 HEAD\n1 SOUR EXAMPLE\n1 CHAR UTF-8\n1 GEDC\n2 VERS 5.5.1\n"
        + _person(3, "Karl /Example/", "M", "1 JAN 1880", ("FAMS", 1))
        + _person(4, "Maria /Testsson/", "F", "2 FEB 1882", ("FAMS", 1))
        + _person(5, "Bo /Example/", "M", "3 MAR 1910", ("FAMC", 1), ("FAMS", 2))
        + _person(6, "Cia /Provdotter/", "F", "4 APR 1912", ("FAMS", 2))
        + _person(7, "Dag /Example/", "M", "5 MAY 1914", ("FAMC", 1), ("FAMS", 3))
        + _person(8, "Eva /Mallgren/", "F", "6 JUN 1915", ("FAMS", 3))
        + _person(1, "Anna /Example/", "F", "7 JUL 1940", ("FAMC", 2))
        + _person(2, "Erik Sixten /Example/", "M", "8 AUG 1942", ("FAMC", 3))
        + _couple(1, 3, 4, 5, 7) + _couple(2, 5, 6, 1) + _couple(3, 7, 8, 2) + "0 TRLR\n")
_KIT = "D-00000000-0000-0000-0000-0000000000"
SEGMENTS = ("DNA Match ID,Name,Match name,Chromosome,Start Location,End Location,Start RSID,"
            "End RSID,Centimorgans,SNPs\n"
            + "".join(f"{_KIT}0A-{_KIT}{kit},Anna Example,{who},{ch},{start},{end},rs1,rs2,{cm},5000\n"
                      for kit, who, ch, start, end, cm in (
                          ("B1", "Erik Sixten Example", 1, 10_000_000, 90_000_000, 80),
                          ("B1", "Erik Sixten Example", 5, 20_000_000, 90_000_000, 65),
                          ("B2", "Someone Unknown", 7, 20_000_000, 40_000_000, 21),
                          ("B3", "Close Unknown", 9, 20_000_000, 95_000_000, 70))))

ENTRY = ('+++\nid = "q-close"\nkind = "question"\ntitle = "Who Close is"\nstatus = "open"\n'
         'created = 2026-01-01\npeople = ["Close Unknown"]\n+++\nClose Unknown shares chromosome 9 with Anna.\n')


def bring(folder, files):
    """A data folder with these files in input/, wired up by intake as drafted."""
    (folder / "input").mkdir(parents=True)
    for name, text in files.items():
        (folder / "input" / name).write_text(text, encoding="utf-8")
    intake.write_out(folder, intake.run(folder))
    return folder


def asked(folder, files):
    """The same through sg start, Enter at every question."""
    (folder / "input").mkdir(parents=True)
    for name, text in files.items():
        (folder / "input" / name).write_text(text, encoding="utf-8")
    start.set_up(start.Silent("sv"), folder)
    return folder


def build(folder):
    return subprocess.Popen([sys.executable, "-m", "sg.pipeline", "--keep-going", "--only", *STEPS],
                            env=dict(os.environ, FAMILY_CONFIG=str(folder / "family.toml")),
                            cwd=pipeline.config.ROOT, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)


@unittest.skipIf(os.environ.get("SG_PIPELINE"), "inside a pipeline run")
class TestFirstRun(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        cls.folders = {
            "tree": bring(Path(tmp.name) / "tree", {"tree.ged": TREE}),
            "both": asked(Path(tmp.name) / "both", {"tree.ged": TREE, "segments.csv": SEGMENTS}),
            "few": bring(Path(tmp.name) / "few", {
                "tree.ged": TREE, "segments.csv": "\n".join(SEGMENTS.splitlines()[::3]) + "\n"})}
        runs = {k: build(f) for k, f in cls.folders.items()}         # side by side
        cls.said = {k: p.communicate()[0] for k, p in runs.items()}
        cls.build = {k: json.loads((f / "output" / "BUILD.json").read_text(encoding="utf-8"))
                     for k, f in cls.folders.items()}

    def test_nothing_fails(self):
        for k, b in self.build.items():
            self.assertEqual({s["name"]: s["error"] for s in b["steps"] if s["status"] == "failed"}, {}, k)
            self.assertEqual(len(b["steps"]), len(STEPS), self.said[k])

    def test_nothing_warns(self):
        for k, b in self.build.items():
            self.assertEqual([w for s in b["steps"] for w in s.get("warnings", [])], [], k)

    def test_every_skipped_step_says_why(self):
        for b in self.build.values():
            for s in b["steps"]:
                if s["status"] == "skipped":
                    self.assertTrue(s["reason"], s["name"])

    def test_the_views_are_there(self):
        for k, pages in {"tree": ["family", "geography", "archives", "worklist", "index"],
                         "both": ["family", "geography", "archives", "worklist", "index", "genome"],
                         "few": ["family", "genome"]}.items():
            for page in pages:
                self.assertTrue((self.folders[k] / "output" / f"{page}.html").exists(), f"{k}: {page}")

    def test_a_close_match_outside_the_tree_is_a_prospect(self):
        found = (self.folders["both"] / "output" / "prospects.md").read_text(encoding="utf-8")
        self.assertIn("| Close Unknown | 70 |", found)          # under the donor anna-example

    def report(self, *args):
        """sg match_view on the family with segments; the Markdown it wrote."""
        p = subprocess.run([sys.executable, "-m", "sg", "match_view", *args, "--md"], capture_output=True, text=True,
                           env=dict(os.environ, FAMILY_CONFIG=str(self.folders["both"] / "family.toml")),
                           cwd=pipeline.config.ROOT)
        self.assertEqual(p.returncode, 0, p.stderr)
        written = next(ln for ln in p.stdout.splitlines() if ln.startswith("-> "))
        md = Path(written.removeprefix("-> "))
        self.last_html = md.with_suffix(".html")
        return md.read_text(encoding="utf-8")

    def test_a_match_report(self):
        self.assertIn("Close Unknown", self.report("--focus", "Close Unknown"))

    def test_a_match_report_says_where_we_share(self):
        """The stretches the donors share with the match, in the report and
        on the page beside it."""
        md = self.report("--focus", "Close Unknown")
        self.assertIn("## Where we share", md)
        page = self.last_html.read_text(encoding="utf-8")
        self.assertIn("<h2>Where we share</h2>", page)
        self.assertNotIn("__SHARE__", page)

    def test_a_match_report_and_the_research_log(self):
        log = self.folders["both"] / "notes" / "research"
        log.mkdir(parents=True, exist_ok=True)
        (log / "q-close.md").write_text(ENTRY, encoding="utf-8")
        self.assertIn("Research entries naming the match: q-close", self.report("--focus", "Close Unknown"))
        self.assertIn("# Who Close is", self.report("--entry", "q-close"))

    def test_no_web_request(self):
        for k, b in self.build.items():
            self.assertEqual(b["web"], {}, k)


class TestProband(unittest.TestCase):
    def draft(self, files):
        with tempfile.TemporaryDirectory() as tmp:
            return (bring(Path(tmp) / "f", files) / "family.toml").read_text(encoding="utf-8")

    def test_a_donor_in_the_tree_else_its_first_person(self):
        self.assertIn('proband = "@I1@"', self.draft({"t.ged": TREE, "s.csv": SEGMENTS}))
        self.assertIn('mh = "@I1@"', self.draft({"t.ged": TREE, "s.csv": SEGMENTS}))
        self.assertIn('proband = "@I3@"', self.draft({"t.ged": TREE}))

    def test_a_missing_one_is_explained(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "t.ged"
            path.write_text(TREE, encoding="utf-8")
            tree = gedcom_io.Tree(path)
        with self.assertRaisesRegex(SystemExit, "whom the tree starts from .*proband"):
            tree.start(None)


if __name__ == "__main__":
    unittest.main()
