"""The report (report(1)): what went wrong, fingerprinted, without anything
of the family's in it."""
import json
import tempfile
import unittest
from pathlib import Path

from sg import report

UNKNOWN = ("Name;Chr;Start position;End position;Length (cM);SNP count\n"
           "Erik Example;1;1000000;9000000;12,5;2100\n"
           "Åsa Example;X;2000000;9900000;8,5;900\n")
CODE = {"label": "abc1234", "pinned": True}


def family(folder, files, steps=None):
    (folder / "input").mkdir(parents=True)
    for name, text in files.items():
        (folder / "input" / name).write_text(text, encoding="utf-8")
    if steps is not None:
        (folder / "output").mkdir()
        (folder / "output" / "BUILD.json").write_text(json.dumps(
            {"status": "failed", "code": CODE, "system": {"os": "Example OS"}, "steps": steps}))
    return folder


class TestReport(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = Path(tmp.name)

    def test_nothing_of_the_family_is_in_it(self):
        steps = [{"name": "tree", "status": "failed",
                  "error": "FileNotFoundError: [Errno 2] No such file or directory: "
                           "'/Users/anna/Example family/X12345.ged'"},
                 {"name": "icw", "status": "warned",
                  "warnings": ["Anna Example has no kit X12345 in anna-example.csv"]}]
        text = report.write(family(self.dir / "Example", {
            "Anna Example.csv": UNKNOWN, "to Erik.txt": "Dear Erik Example,\nthank you\n",
            "Anna.Example": "Anna Example\n",
            "matrix.csv": "Match,cM,Zeb Example,X12345\nErik Example,40,1,2\n"}, steps))
        for word in ("Anna", "anna", "Erik", "Example\n", "Example ", "Zeb", "12345", "Dear", "/Users"):
            self.assertNotIn(word, text.replace("Example OS", ""))
        self.assertIn("tree failed: FileNotFoundError", text)
        self.assertIn("such file or directory", text)
        self.assertIn("Start aaaaaaaa: 9", text)

    def test_what_a_kind_takes_where_it_is_not_wired(self):
        """"3 received, not wired yet" reads as a fault in the setup; what
        the kind takes says it is not one. A wired kind needs no advice."""
        from sg import check
        lines = {ln.split(":")[0]: ln for ln in report._wired(self.dir)}
        for key, kind in check.KINDS.items():
            line = lines[kind.what]
            self.assertEqual(kind.get in line, "wired" not in line.split(":")[1], line)

    def test_a_long_line_is_wrapped_under_itself(self):
        said = report._section("Steps", ["a " * 60])
        self.assertTrue(all(len(ln) <= report.WIDTH for ln in said))
        self.assertTrue(said[2].startswith("  a"), said[2])
        self.assertTrue(said[3].startswith("      a"), said[3])

    def test_ordinary_words_and_counts_are_read(self):
        """The reader must be able to read the message; what says who
        someone is, or when, is still masked (a name capitalised as a code
        word is the known exception, "Example" here)."""
        said = ("12 places have no point on the map; Anna Lindgren born 1890 "
                "has no kit X12345 in /Users/anna/f, 80.5 cM")
        self.assertEqual(report.plain(said),
                         "12 places have no point on the map; a a a 9 "
                         "has no kit a9 in <path> 9.9 cM")

    def test_what_the_family_has_of_each_kind(self):
        text = report.write(family(self.dir / "f", {"tree.ged": "0 HEAD\n1 CHAR UTF-8\n0 TRLR\n"}))
        self.assertIn("a family tree: 1 received, not wired yet", text)
        self.assertIn("a segment list: none", text)
        self.assertIn("raw DNA kits: none", text)

    def test_when_the_build_ran_and_whether_it_finished(self):
        steps = [{"name": "tree", "status": "ok"}]
        here = family(self.dir / "f", {}, steps)
        build = here / "output" / "BUILD.json"
        build.write_text(json.dumps({"status": "running", "started": "2026-12-25T18:00:00", "seconds": 61,
                                     "code": CODE, "system": {}, "steps": steps}))
        text = report.write(here)
        self.assertIn("built: 2026-12-25T18:00:00 in 61 s", text)
        self.assertIn("did not finish", text)

    def test_why_a_step_was_skipped(self):
        steps = [{"name": "relatives", "status": "skipped",
                  "reason": "no confirmed relatives to check ([[identity]] in family.toml)"},
                 {"name": "prospects", "status": "skipped",
                  "reason": "no match of 60 cM or more outside the tree"},
                 {"name": "icw", "status": "skipped",
                  "reason": "no [icw] in family.toml or notes/accessions.toml"},
                 {"name": "home", "status": "skipped", "reason": "inputs unchanged"}]
        text = report.write(family(self.dir / "f", {}, steps))
        self.assertIn("skipped: relatives, prospects, icw, home", text)
        self.assertIn("  relatives: no confirmed relatives to check ([[identity]] in family.toml)", text)
        self.assertIn("  prospects: no match of 60 cM or more outside the tree", text)
        self.assertIn("  icw: no [icw] in family.toml or notes/accessions.toml", text)   # our own files stay
        self.assertNotIn("unchanged", text)                 # it says nothing about the family's files

    def test_a_skipped_steps_reason_keeps_nothing_of_the_family(self):
        steps = [{"name": "placement", "status": "skipped",
                  "reason": "no kit X12345 for Anna Lindgren in /Users/anna/my family"}]
        text = report.write(family(self.dir / "g", {}, steps))
        for word in ("Anna", "Lindgren", "12345", "/Users"):
            self.assertNotIn(word, text)
        self.assertIn("placement: no kit", text)

    def test_the_address_and_its_plus(self):
        text = report.write(family(self.dir / "f", {}))
        self.assertIn(f"To: {report.ADDRESS}", text)
        self.assertIn("the plus and what follows it are part of the address", text)
        self.assertIn("after 90 days at most", text)
        self.assertIn("the pipeline has not been run here", text)

    def test_one_problem_one_fingerprint(self):
        def prints(folder, name, who, kit):
            out = family(self.dir / folder, {name: UNKNOWN.replace("Erik", who)},
                         [{"name": "tree", "status": "failed", "error": f"KeyError: '{kit}'"}])
            return [ln.split("]")[0] for ln in report.write(out).splitlines() if ln.startswith("  [")]
        first = prints("a", "a.csv", "Bo", "X12345")
        self.assertEqual(len(first), 2)
        self.assertEqual(first, prints("b", "other.csv", "Cia Maria", "Y7"))

    def test_a_path_is_the_same_problem_anywhere(self):
        said = {report.plain(f"FileNotFoundError: no such file: '{p}'") for p in
                ("/Users/anna/x.ged", "/home/bo/family/data/x.ged", "C:\\Users\\Bo Ek\\x.ged")}
        self.assertEqual(said, {"FileNotFoundError: no such file: <path>"})

    def test_the_subject_names_the_first_problem(self):
        text = report.write(family(self.dir / "f", {"a.csv": UNKNOWN}, []))
        mark = next(ln for ln in text.splitlines() if ln.startswith("  [")).strip()[1:9]
        self.assertIn(f"Subject: sg report abc1234 failed {mark}\n", text)

    def test_headers_in_full_only_when_asked(self):
        folder = family(self.dir / "f", {"a.csv": UNKNOWN})
        self.assertNotIn("Start position", report.write(folder))
        self.assertIn("Start position", report.write(folder, headers=True))

    def test_first_names_in_the_code_are_not_its_words(self):
        self.assertEqual(report.plain("no kit for anna"), "no kit for a")


if __name__ == "__main__":
    unittest.main()
