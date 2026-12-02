"""Tests of the three-sibling phasing, on synthetic families only."""
import ast
import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np
import pandas as pd

from .. import anchors, check, cli, dnapainter, gedcom, model, place, readers, synth

PACKAGE = Path(__file__).parent.parent
ONE_CHROM = (("1", 100e6),)


class PhasingTest(unittest.TestCase):
    def test_decoded_pairs_match_the_truth(self):
        """Three siblings and their mother on one simulated chromosome: the
        decoded sibling-pair states (FIR/HIR/NIR) match the truth."""
        fam = synth.family(seed=1, chroms=ONE_CHROM, spacing=25_000)
        with tempfile.TemporaryDirectory() as d:
            f = synth.write(fam, d)
            res = model.run({s: f[s] for s in fam["sibs"]}, parent=f["mum"])["1"]
        c, sibs = fam["chroms"]["1"], fam["sibs"]
        at = np.searchsorted(c["pos"], res["pos"])
        S = np.array([model.STATES[s] for s in res["path"]])
        cA = np.stack([np.zeros(len(S), int), S[:, 0], S[:, 1]], 1)
        cB = np.stack([np.zeros(len(S), int), S[:, 2], S[:, 3]], 1)
        ok = []
        for i, j in ((0, 1), (0, 2), (1, 2)):
            tr = sum((c["copies"][(sibs[i], p)][at] == c["copies"][(sibs[j], p)][at]).astype(int)
                     for p in "FM")
            ok.append(((cA[:, i] == cA[:, j]).astype(int) + (cB[:, i] == cB[:, j])) == tr)
        self.assertGreater(np.mean(ok), 0.95)

    def test_anchors_from_relatives(self):
        """relatives.csv + segments.csv -> claims: the mother's segments judge
        her side's relatives, siblings judge each other otherwise, and a
        lineage naming no grandparent is skipped."""
        segs = pd.DataFrame([("mum", "r", 1, 10e6, 40e6, 30), ("a", "r", 1, 12e6, 38e6, 25),
                             ("c", "r", 1, 50e6, 60e6, 12), ("a", "p", 2, 1e6, 20e6, 25),
                             ("a", "x", 3, 1e6, 20e6, 25)],
                            columns=["subject", "match", "chrom", "start", "end", "cM"])
        rel = pd.DataFrame(dict(match=["r", "p", "x"], lineage=["MF", "FF", "M"]))
        got = anchors.from_relatives(segs, rel, ["a", "b", "c"], parent="mum")
        self.assertEqual(set(zip(got.subject, got.match, got.lineage, got.rule)),
                         {("a", "r", "MF", "child shares it"), ("b", "r", "MM", "child lacks it"),
                          ("c", "r", "MM", "child lacks it"), ("a", "p", "FF", "child shares it")})
        self.assertTrue(got.assertion_id.str.startswith("relative:").all())
        self.assertEqual(set(got.weight), {anchors.WEIGHT})


class CheckTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.fam = synth.family(seed=2, spacing=200_000)       # whole genome, sparse: quick
        cls.tmp = tempfile.TemporaryDirectory()
        cls.f = synth.write(cls.fam, cls.tmp.name)

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_a_true_family_passes(self):
        sibs = {s: self.f[s] for s in self.fam["sibs"]}
        problems, notes = check.check(sibs, self.f["mum"], min_shared=1000)
        self.assertEqual(problems, [])
        self.assertEqual(sum("full siblings" in n for n in notes), 3)

    def test_wrong_files_are_caught(self):
        a, b = self.fam["sibs"][:2]
        dup, _ = check.check({a: self.f[a], b: self.f[b], "copy": self.f[a]}, min_shared=1000)
        self.assertTrue(any("identical twins" in p for p in dup))
        mum, _ = check.check({a: self.f[a], b: self.f[b], "mum": self.f["mum"]}, min_shared=1000)
        self.assertTrue(any("parent and child, not full siblings" in p for p in mum))


class CliTest(unittest.TestCase):
    def test_run_names_the_grandparents(self):
        """`run` on a synthetic family with relatives: outputs written, and
        the named grandparents mostly the true ones (one chromosome, so the
        relationship check is skipped with --force)."""
        fam = synth.family(seed=3, chroms=ONE_CHROM, spacing=25_000)
        with tempfile.TemporaryDirectory() as d:
            f = synth.write(fam, Path(d) / "family")
            out = Path(d) / "out"
            hapmap = Path(d) / "genetic_map_GRCh37_chr1.txt"       # HapMap II layout, 1 cM per Mb
            hapmap.write_text("Chromosome\tPosition(bp)\tRate(cM/Mb)\tMap(cM)\n"
                              + "".join(f"chr1\t{bp}\t1.0\t{bp / 1e6}\n" for bp in range(0, 101_000_000, 1_000_000)))
            cli.main(["run", *[str(f[s]) for s in fam["sibs"]], "--mother", str(f["mum"]), "--map", str(hapmap),
                      "--names", ",".join(fam["sibs"]), "--segments", str(f["segments"]),
                      "--relatives", str(f["relatives"]), "--out", str(out), "--force", "--holdout"])
            self.assertTrue((out / "painting.png").exists())
            self.assertGreater(cli.agreement(out, synth.truth(fam)), 0.9)
            page = (out / "report.html").read_text()
            self.assertIn("<svg", page)
            self.assertNotIn("http", page.split("<body>")[1])          # no network requests
            placed = pd.read_csv(out / "placed_segments.csv", dtype={"chrom": str})
            self.assertGreater(place.accuracy(placed, synth.truth(fam)), 0.9)
            back = dnapainter.claims(out / f"dnapainter_{fam['sibs'][0]}.txt", fam["sibs"][0])
            self.assertEqual(set(back.kind), {"phased", "lineage"})   # own blocks are no claims
            held = pd.read_csv(out / "holdout.csv")
            self.assertEqual(len(held), 4)
            self.assertGreater(held.agrees.min(), 0.8)

    def test_run_without_the_mother(self):
        """Three siblings alone: the relatives choose the sides."""
        fam = synth.family(seed=3, chroms=ONE_CHROM, spacing=25_000)
        with tempfile.TemporaryDirectory() as d:
            f = synth.write(fam, Path(d) / "family")
            out = Path(d) / "out"
            cli.main(["run", *[str(f[s]) for s in fam["sibs"]], "--names", ",".join(fam["sibs"]),
                      "--segments", str(f["segments"]), "--relatives", str(f["relatives"]),
                      "--out", str(out), "--force"])
            self.assertGreater(cli.agreement(out, synth.truth(fam)), 0.8)

    def test_relatives_from_the_tree(self):
        """The synthetic family's GEDCOM gives each relative its grandparent."""
        fam = synth.family(seed=1, chroms=ONE_CHROM, spacing=200_000)
        with tempfile.TemporaryDirectory() as d:
            f = synth.write(fam, d)
            rel = gedcom.relatives(gedcom.read(f["tree"]), "S2", pd.read_csv(f["links"], dtype=str))
            given = pd.read_csv(f["relatives"])
        self.assertEqual(rel.lineage.tolist(), given.lineage.tolist())


class ReadersTest(unittest.TestCase):
    def test_vendor_exports(self):
        """FTDNA and MyHeritage (Swedish UI) columns, titles, spacing, thousands
        separators, repeated header rows and triangulated groups."""
        ftdna = ("Name,Match Name,Chromosome,Start Location,End Location,Centimorgans,Matching SNPs\n"
                 "A,Mr.  Bo  Ek,1,\"1,000,000\",2000000,12.5,1500\n")
        mh = ("DNA-matchnings-ID,Namn,Namn på matchning,Kromosom,Startplats,Avsluta plats,"
              "Centimorgan,Snp's\nD-1-D-2,A,Cia Lund,2,5000,90000,8.1,900\n"
              "DNA-matchnings-ID,Namn,Namn på matchning,Kromosom,Startplats,Avsluta plats,"
              "Centimorgan,Snp's\nD-1-D-3,A,All selected DNA Matches,2,5000,90000,8.1,900\n")
        with tempfile.TemporaryDirectory() as d:
            for name, text in (("f.csv", ftdna), ("m.csv", mh)):
                (Path(d) / name).write_text(text, encoding="utf-8")
            a = readers.read_segments(Path(d) / "f.csv", "anna")
            b = readers.read_segments(Path(d) / "m.csv", "anna")
            (Path(d) / "g.html").write_text("<tr><td>7</td><td>1,234,567</td><td>9,876,543</td>"
                                            "<td>15.2</td><td>2,001</td></tr>")
            g = readers.one_to_one(Path(d) / "g.html", "anna", "bo")
        self.assertEqual(a[["match", "start", "cM"]].values.tolist(), [["Bo Ek", 1000000, 12.5]])
        self.assertEqual(b[["match", "chrom", "end"]].values.tolist(), [["Cia Lund", "2", 90000]])
        self.assertEqual(g[["chrom", "start", "end", "snps"]].values.tolist(), [["7", 1234567, 9876543, 2001]])


class PlaceTest(unittest.TestCase):
    def test_side_and_grandparent(self):
        """Mother shares it: maternal; long and absent from her list: paternal;
        short and absent: open. The grandparent from the painted blocks."""
        paint = pd.DataFrame([("a", "1", 0, 50e6, "F", "FF"), ("a", "1", 50e6, 100e6, "F", "FM"),
                              ("a", "1", 0, 100e6, "M", "MM")],
                             columns=["subject", "chrom", "start", "end", "parent", "lineage"])
        segs = pd.DataFrame([("a", "x", "1", 10e6, 30e6, 20), ("mum", "x", "1", 5e6, 35e6, 30),
                             ("a", "y", "1", 60e6, 80e6, 20), ("a", "z", "1", 40e6, 45e6, 5)],
                            columns=["subject", "match", "chrom", "start", "end", "cM"])
        got = place.segments(segs, paint, ["a"]).set_index("match")
        self.assertEqual(got.side.to_dict(), {"x": "M", "y": "F", "z": ""})
        self.assertEqual(got.grandparent.to_dict(), {"x": "MM", "y": "FM", "z": ""})
        m = place.matches(place.segments(segs, paint, ["a"])).set_index("match")
        self.assertEqual(m.loc["y", "grandparent"], "FM")


class NotebookTest(unittest.TestCase):
    def test_runs_as_a_script(self):
        """The jupytext notebook runs top to bottom on a small synthetic family."""
        import os
        import subprocess
        nb = PACKAGE / "notebooks"
        if not nb.exists():
            self.skipTest("an installed package has no notebooks; CI runs them from the checkout")
        done = subprocess.run([sys.executable, "phase_three_siblings.py"], cwd=nb, capture_output=True,
                              text=True, env={**os.environ, "VPHASE_QUICK": "1"})
        self.assertEqual(done.returncode, 0, done.stderr[-2000:])
        self.assertIn("sorted segments on the true grandparent", done.stdout)


class BoundaryTest(unittest.TestCase):
    def test_self_contained(self):
        """The package may be split out on its own: its modules import only
        the standard library, numpy, pandas, matplotlib and each other
        (relatively), never the rest of the project."""
        allowed = {"numpy", "pandas", "matplotlib", "vphase"} | set(sys.stdlib_module_names)
        for f in sorted(PACKAGE.rglob("*.py")):
            for node in ast.walk(ast.parse(f.read_text())):
                if isinstance(node, ast.Import):
                    names = [a.name for a in node.names]
                elif isinstance(node, ast.ImportFrom) and not node.level:
                    names = [node.module or ""]
                else:
                    continue
                for n in names:
                    self.assertIn(n.split(".")[0], allowed, f"{f.name} imports {n}")


if __name__ == "__main__":
    unittest.main()
