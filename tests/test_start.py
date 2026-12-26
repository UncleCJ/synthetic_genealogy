"""sg start: the questions, with typed answers, on made-up files. The build
itself is test_first_run's; here it is a stand-in."""
import gzip
import io
import string
import tempfile
import tomllib
import unittest
import zipfile
from pathlib import Path
from unittest import mock

from sg import start
from sg.common import config
from sg.readers import intake

from test_first_run import SEGMENTS, TREE, _couple, _person

FTDNA = ("Match Name,Chromosome,Start Location,End Location,Centimorgans,Matching SNPs\n"
         "Erik Example,1,10000000,90000000,80,5000\n")

RAW = "RSID,CHROMOSOME,POSITION,RESULT\nrs1000001,1,1000001,{}\n"
# Anna, Bertil and Cecilia Gift; their mother Cia took the name; Dag is Bo's brother
SIBLINGS = ("0 HEAD\n1 SOUR EXAMPLE\n1 CHAR UTF-8\n1 GEDC\n2 VERS 5.5.1\n"
            + _person(1, "Anna /Gift/", "F", "1 JAN 1940", ("FAMC", 1))
            + _person(2, "Bertil /Gift/", "M", "1 JAN 1942", ("FAMC", 1))
            + _person(3, "Cecilia /Gift/", "F", "1 JAN 1944", ("FAMC", 1))
            + _person(4, "Bo /Gift/", "M", "1 JAN 1910", ("FAMC", 2), ("FAMS", 1))
            + _person(5, "Gun /Provdotter/", "F", "1 JAN 1912", ("FAMS", 1))
            + _person(6, "Dag /Gift/", "M", "1 JAN 1914", ("FAMC", 2))
            + _couple(1, 4, 5, 1, 2, 3) + "0 TRLR\n")


class Typed(start.Talk):
    """A conversation with its answers given beforehand; what was said is kept."""

    def __init__(self, *answers, lang="en"):
        self.answers, self.said = list(answers), []
        super().__init__(lang, self._next, self.said.append)

    def _next(self, prompt):
        self.said.append(prompt)
        if not self.answers:
            raise EOFError
        return self.answers.pop(0)

    @property
    def heard(self):
        return "\n".join(self.said)


class Case(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name).resolve() / "my family"
        opened = mock.patch.object(start, "show_folder")
        self.opened = opened.start()
        self.addCleanup(opened.stop)
        for name in ("LAST", "LANGUAGE"):
            kept = mock.patch.object(start, name, Path(tmp.name) / name)
            kept.start()
            self.addCleanup(kept.stop)

    def bring(self, **files):
        (self.folder / "input").mkdir(parents=True, exist_ok=True)
        for name, text in files.items():
            (self.folder / "input" / name.replace("_ged", ".ged").replace("_csv", ".csv")).write_text(
                text, encoding="utf-8")

    def set_up(self, *answers, again=False):
        t = Typed(*answers)
        changed = start.set_up(t, self.folder, again)
        self.assertEqual(t.answers, [], t.heard)
        return t, changed

    def toml(self, name="family.toml"):
        return tomllib.loads((self.folder / name).read_text(encoding="utf-8"))


class TestTexts(unittest.TestCase):
    def test_both_languages_with_the_same_blanks(self):
        def blanks(text):
            return {f for _, f, _, _ in string.Formatter().parse(text) if f is not None}
        for key, both in start.TEXTS.items():
            self.assertEqual(set(both), {"sv", "en"}, key)
            self.assertEqual(blanks(both["sv"]), blanks(both["en"]), key)

    def test_every_view_has_its_line(self):
        for page, _ in start.check.viewkit.VIEWS:
            self.assertIn("view_" + page.removesuffix(".html"), start.TEXTS)

    def test_the_reports_heading_is_the_home_pages(self):
        pages = Path(start.__file__).parent / "views" / "pages"
        english = "Something wrong or missing?"
        swedish = next(ln.split(" = ")[1].strip('"') for ln in (pages / "texts.toml").read_text(encoding="utf-8").splitlines()
                       if ln.startswith(f'"{english}"'))
        self.assertIn(f"<h2>{english}</h2>", (pages / "home.html").read_text(encoding="utf-8"))
        for key in ("reported", "report_there"):
            self.assertIn(f'"{english}"', start.TEXTS[key]["en"])
            self.assertIn(f'"{swedish}"', start.TEXTS[key]["sv"])

    def test_whatever_a_view_can_lack_has_its_words(self):
        for step, _ in start.check.views(start.pipeline.NEEDS).values():
            for part in start.pipeline.NEEDS[step]:
                self.assertIn(start.NEED_TEXT[part], start.TEXTS)

    def test_the_computers_language(self):
        for said, lang in (("sv_SE.UTF-8", "sv"), ("en_US.UTF-8", "en"), ("C", "en"), ("", "en")):
            with mock.patch.dict(start.os.environ, {"LC_ALL": said}), mock.patch.object(start.sys, "platform", "linux"):
                self.assertEqual(start.language(), lang, said)

    def test_the_first_of_the_two_in_a_macs_list(self):
        for listed, lang in ((["en-US", "en-SE", "sv-SE"], "en"), (["de-DE", "sv-SE", "en-SE"], "sv"),
                             (["es-SV"], "en"), (["sv"], "sv")):
            said = mock.Mock(stdout="(\n" + ",\n".join(f'    "{x}"' if "-" in x else f"    {x}" for x in listed) + "\n)\n")
            with mock.patch.object(start.sys, "platform", "darwin"), mock.patch.object(start.subprocess, "run", return_value=said):
                self.assertEqual(start.language(), lang, listed)


class TestLanguage(Case):
    def test_asked_once_and_kept(self):
        t = Typed("s")
        start.ask_language(t)
        self.assertEqual(t.lang, "sv")
        t = Typed()                                     # nothing is asked the next time
        start.ask_language(t)
        self.assertEqual(t.lang, "sv")

    def test_enter_keeps_the_computers(self):
        t = Typed("", lang="sv")
        start.ask_language(t)
        self.assertEqual((t.lang, start.LANGUAGE.read_text(encoding="utf-8")), ("sv", "sv\n"))


class TestSetUp(Case):
    def test_enter_all_the_way(self):
        self.bring(tree_ged=TREE, segments_csv=SEGMENTS)
        t, changed = self.set_up("", "", "")
        self.assertTrue(changed)
        fam = self.toml()
        self.assertEqual(fam["gedcom"], {"file": "tree.ged", "proband": "@I1@"})
        self.assertEqual(fam["people"], {"anna-example": {"name": "Anna Example", "mh": "@I1@", "sex": "F", "role": "child"}})
        self.assertNotIn("TODO", (self.folder / "family.toml").read_text(encoding="utf-8"))
        self.assertIn("family tree, 8 people", t.heard)
        self.assertNotIn("@I", t.heard)                 # ids mean nothing to anyone

    def test_a_person_by_part_of_a_name(self):
        self.bring(tree_ged=TREE)
        self.set_up("", "zebra", "exam", "erik six", "", "")
        self.assertEqual(self.toml()["gedcom"]["proband"], "@I2@")

    def test_a_birth_year_narrows(self):
        self.bring(tree_ged=TREE)
        self.set_up("", "example 1914", "", "")
        self.assertEqual(self.toml()["gedcom"]["proband"], "@I7@")

    def test_a_kit_without_a_name(self):
        self.bring(tree_ged=TREE, B00001_Chromosome_Browser_Results_20260108_csv=FTDNA)
        t, _ = self.set_up("", "erik", "", "", "")      # whose: search, take it; start from: them
        fam = self.toml()
        self.assertEqual(fam["people"]["erik-sixten-example"]["mh"], "@I2@")
        self.assertEqual(fam["gedcom"]["proband"], "@I2@")
        self.assertEqual(self.toml("notes/accessions.toml")["segment_exports"][0]["subject"], "erik-sixten-example")

    def test_one_person_under_two_names(self):
        """A married name in one company's file, the tree's name for the other's kit."""
        self.bring(tree_ged=TREE, segments_csv=SEGMENTS.replace("Anna Example", "Anna Gift"),
                   B00001_Chromosome_Browser_Results_20260108_csv=FTDNA)
        t, _ = self.set_up("", "anna", "", "anna", "", "", "")
        self.assertEqual(self.toml()["people"], {"anna-gift": {"name": "Anna Gift", "mh": "@I1@", "sex": "F", "role": "child"}})
        self.assertEqual({e["subject"] for e in self.toml("notes/accessions.toml")["segment_exports"]}, {"anna-gift"})
        self.assertFalse(self.set_up()[1])              # and nothing is asked the next time

    def test_a_name_in_the_files_name_is_not_asked_about(self):
        """Not for a donor named in another file, nor for someone in the tree."""
        ftdna = {"Anna_ Gift 2026-01-08 B00001_Chromosome_Browser_Results_csv": FTDNA,
                 "Erik Sixten Example B00002_Chromosome_Browser_Results_csv": FTDNA.replace("80", "81")}
        self.bring(tree_ged=TREE, segments_csv=SEGMENTS.replace("Anna Example", "Anna* Gift"), **ftdna)
        t, _ = self.set_up("", "anna", "", "", "", )            # who Anna Gift is; start from; save
        self.assertNotRegex(t.heard, "Whose matches|Who took")
        self.assertEqual({k: p["mh"] for k, p in self.toml()["people"].items()},
                         {"anna-gift": "@I1@", "erik-sixten-example": "@I2@"})
        self.assertFalse(self.set_up()[1])

    def test_an_autocluster_run_asks_nothing_more(self):
        """The run's file spells the donor's name without the call-name star."""
        table = ("Identifier,Name,total shared cM,Tree,Tree Person Count,Notes,Cluster,1_Bo Example\n"
                 "00000000-0000-0000-0000-0000000000B1,Bo Example,50,,,,1,1\n")
        self.bring(tree_ged=TREE, segments_csv=SEGMENTS.replace("Anna Example", "Anna* Gift"),
                   **{"Anna Gift AutoClusters - MH-AB1234 - March 05 2026_csv": table})
        t, _ = self.set_up("", "anna", "", "", "")              # who Anna Gift is; start from; save
        self.assertIn("shared matches (AutoCluster) from MyHeritage, for Anna* Gift", t.heard)
        self.assertEqual([x["subject"] for x in self.toml("notes/accessions.toml")["icw"]], ["anna-gift"])
        self.assertFalse(self.set_up()[1])

    def test_many_files_of_one_kit_are_asked_about_briefly(self):
        """Bo Example, a match and in the tree, stands in some of the names."""
        self.bring(tree_ged=TREE)
        for n in range(5):
            name = f"B00001_Chromosome_Browser_Results_2026010{n + 1}{' - with Bo Example' * (n > 2)}.csv"
            (self.folder / "input" / name).write_text(FTDNA.replace("80,5000", f"{80 + n},5000"), encoding="utf-8")
        t, _ = self.set_up("", "anna", "", "", "")
        self.assertRegex(t.heard, r"Whose matches are in B00001_\S+ and 4 more files\?\nThe one who took the test")
        self.assertIn("one test, kit B00001", t.heard)
        self.assertNotIn("by the file's name", t.heard)

    def test_a_files_name_can_be_corrected(self):
        self.bring(tree_ged=TREE, **{"Anna Example B00001_Chromosome_Browser_Results_csv": FTDNA})
        t, _ = self.set_up("", "", "a", "", "erik", "", "", "")
        self.assertIn("Whose matches", t.heard)
        self.assertEqual(list(self.toml()["people"]), ["erik-sixten-example"])
        self.assertFalse(self.set_up()[1])

    def test_a_donor_outside_the_tree(self):
        self.bring(tree_ged=TREE, B00001_Chromosome_Browser_Results_20260108_csv=FTDNA)
        self.set_up("", "Ulla Utanför", "", "", "")
        self.assertEqual(self.toml()["people"], {"ulla-utanfor": {"name": "Ulla Utanför"}})

    def test_nobody_knows_whose(self):
        self.bring(tree_ged=TREE, B00001_Chromosome_Browser_Results_20260108_csv=FTDNA)
        self.set_up("", "", "", "")
        self.assertEqual(self.toml()["people"], {"kit-b00001": {"name": "kit-b00001"}})

    def test_answering_again(self):
        self.bring(tree_ged=TREE)
        self.set_up("", "bo", "", "a", "", "dag", "", "")
        self.assertEqual(self.toml()["gedcom"]["proband"], "@I7@")

    def test_an_empty_folder_waits_for_files(self):
        t = Typed("")
        with self.assertRaises(EOFError):
            start.set_up(t, self.folder)
        self.assertTrue((self.folder / "input").is_dir())
        self.opened.assert_called_with(self.folder / "input")
        self.assertFalse((self.folder / "family.toml").exists())

    def test_nothing_recognised(self):
        self.bring(notes_csv="a,b\n1,2\n")
        t = Typed("")
        with self.assertRaises(EOFError):
            start.set_up(t, self.folder)
        self.assertIn("not recognised, left alone", t.heard)
        self.assertIn("None of the files", t.heard)

    def test_q_writes_nothing(self):
        self.bring(tree_ged=TREE)
        for answers in (["q"], ["", "q"], ["", "", "q"]):
            with self.assertRaises(start.Stop):
                start.set_up(Typed(*answers), self.folder)
            self.assertEqual([p.name for p in self.folder.iterdir()], ["input"])


class TestRawKits(Case):
    def raw(self, *names):
        """Raw kits as FamilyTreeDNA names and packs them, each its own content."""
        (self.folder / "input" / "kits").mkdir(parents=True, exist_ok=True)
        for name, call in zip(names, ("AA", "AC", "AG", "AT")):
            (self.folder / "input" / "kits" / f"{name}.csv.gz").write_bytes(gzip.compress(RAW.format(call).encode()))

    def test_three_siblings_and_their_mother(self):
        self.bring(tree_ged=SIBLINGS)
        self.raw("Anna Gift B00001_Autosomal_o37_Results_20260108", "Bertil Gift B00002_Autosomal_o37_Results_20260108",
                 "37_C_Gift c_o Anna Gift_Chrom_Autoso_20260108", "37_G_Provdotter_Chrom_Autoso_20260108")
        t, _ = self.set_up("", "cecilia", "", "gun", "", "bertil", "", "")
        fam = self.toml()
        self.assertEqual({s: p["role"] for s, p in fam["people"].items()},
                         {"anna-gift": "child", "bertil-gift": "child", "cecilia-gift": "child",
                          "gun-provdotter": "mother"})
        self.assertEqual(fam["raw_kits"], {
            "mother": "kits/37_G_Provdotter_Chrom_Autoso_20260108.csv.gz",
            "children": {"bertil-gift": "kits/Bertil Gift B00002_Autosomal_o37_Results_20260108.csv.gz",
                         "anna-gift": "kits/Anna Gift B00001_Autosomal_o37_Results_20260108.csv.gz",
                         "cecilia-gift": "kits/37_C_Gift c_o Anna Gift_Chrom_Autoso_20260108.csv.gz"}})
        self.assertIn("divided by grandparent", t.heard)
        self.assertFalse(self.set_up()[1])              # and nothing is asked the next time

    def test_an_initial_is_a_guess_to_confirm(self):
        self.bring(tree_ged=SIBLINGS, segments_csv=SEGMENTS.replace("Anna Example", "Cecilia Gift"))
        self.raw("37_C_Gift c_o Anna Gift_Chrom_Autoso_20260108")
        t, _ = self.set_up("", "", "", "")              # the files; whose: Cecilia, as guessed; start; save
        self.assertIn("Who took the DNA test", t.heard)
        self.assertEqual(self.toml()["people"]["cecilia-gift"]["raw_kit"],
                         "kits/37_C_Gift c_o Anna Gift_Chrom_Autoso_20260108.csv.gz")
        self.assertNotIn("raw_kits", self.toml())       # one sibling is not enough
        self.assertIn("three full siblings", t.heard)
        self.assertFalse(self.set_up()[1])

    def test_a_tree_from_another_family_names_no_siblings(self):
        self.bring(tree_ged=SIBLINGS)
        self.raw("Anna Gift 1", "Bertil Gift 2", "Cecilia Gift 3")
        self.set_up("", "dag", "", "")
        self.assertNotIn("raw_kits", self.toml())
        self.assertFalse(any("role" in p for p in self.toml()["people"].values()))

    def zipped(self, **calls):
        """Raw kits as AncestryDNA packs them: every file has the same name."""
        (self.folder / "input").mkdir(parents=True, exist_ok=True)
        for name, call in calls.items():
            with zipfile.ZipFile(self.folder / "input" / f"{name}_dna-data-2026-01-08.zip", "w") as z:
                z.writestr("AncestryDNA.txt", "#AncestryDNA raw data download\nrsid\tchromosome\tposition\tallele1\tallele2\n"
                                              f"rs1000001\t1\t1000001\t{call[0]}\t{call[1]}\n")

    def test_kits_of_one_name_are_told_apart_by_their_zips(self):
        self.bring(tree_ged=SIBLINGS)
        self.zipped(bertil="AC", cecilia_gift="AG")
        t, _ = self.set_up("", "bertil", "", "", "", "")    # Cecilia, as the zip's name suggests
        self.assertIn("Who took the DNA test in bertil_dna-data-2026-01-08.zip / AncestryDNA.txt?", t.heard)
        self.assertIn("1. Cecilia Gift, born 1944  (by the file's name)", t.heard)
        self.assertNotIn("your last answer", t.heard)
        people = self.toml()["people"]
        self.assertEqual({s: p["raw_kit"] for s, p in people.items()},
                         {"bertil-gift": "intake/bertil_dna-data-2026-01-08 AncestryDNA.csv",
                          "cecilia-gift": "intake/cecilia_gift_dna-data-2026-01-08 AncestryDNA.csv"})
        self.zipped(anna="AA")                          # comes first, and moves nobody's answer
        self.set_up("", "anna", "", "", "", "", "")
        self.assertEqual({s: p["mh"] for s, p in self.toml()["people"].items()},
                         {"anna-gift": "@I1@", "bertil-gift": "@I2@", "cecilia-gift": "@I3@"})

    def test_part_of_a_name_suggests_the_one_it_fits(self):
        def guess(origin, *names):
            it = start.Item(intake.Found(f"input/{origin}", origin.split("/")[-1].split(" / ")[-1], b"", None, False),
                            intake.Shape("text"), "")
            people = [start.Person(f"@I{i}@", n) for i, n in enumerate(names)]
            p = start.by_part_of_name([it], people)
            return p and p.name
        zipped = "anna_example_dna-data-2026-01-08.zip / AncestryDNA.txt"
        self.assertEqual(guess(zipped, "Anna* Lisa Prov Example", "Bo Example"), "Anna* Lisa Prov Example")
        self.assertEqual(guess(zipped, "Lisa Anna* Example", "Lisa Example"), "Lisa Anna* Example")
        self.assertEqual(guess("Anna Example raw.txt", "Anna Lisa Example"), "Anna Lisa Example")
        self.assertEqual(guess(zipped, "Anna Lisa Example", "Anna Example"), "Anna Example")    # the full name first
        self.assertIsNone(guess(zipped, "Anna Lisa Example", "Anna Karin Example"))             # two fit
        self.assertIsNone(guess(zipped, "Lisa Anna Example", "Anna Prov", "Example"))           # one name is not enough

    def test_kits_of_one_name_left_unnamed_stay_two(self):
        self.bring(tree_ged=SIBLINGS)
        self.zipped(x="AC", y="AG")
        self.set_up("", "", "", "", "")
        self.assertEqual(len(self.toml()["people"]), 2)
        self.assertFalse(self.set_up()[1])

    def test_a_raw_kit_left_unnamed(self):
        self.bring(tree_ged=SIBLINGS, segments_csv=SEGMENTS.replace("Anna Example", "Cecilia Gift"))
        self.raw("37_C_Gift_Chrom_Autoso_20260108")
        self.set_up("", "0", "", "")
        self.assertFalse(self.set_up()[1])


class TestAgain(Case):
    def test_the_same_files_ask_nothing(self):
        self.bring(tree_ged=TREE, B00001_Chromosome_Browser_Results_20260108_csv=FTDNA)
        self.set_up("", "erik", "", "", "")
        t, changed = self.set_up()
        self.assertFalse(changed)
        self.assertIn("same files and answers", t.heard)

    def test_an_unknown_kit_stays_unknown_without_asking(self):
        self.bring(tree_ged=TREE, B00001_Chromosome_Browser_Results_20260108_csv=FTDNA)
        self.set_up("", "", "", "")
        self.assertFalse(self.set_up()[1])

    def test_a_new_file_keeps_the_old_answers(self):
        self.bring(tree_ged=TREE)
        self.set_up("", "bo", "", "")
        self.bring(segments_csv=SEGMENTS)
        t, changed = self.set_up("", "", "")
        self.assertTrue(changed)
        self.assertEqual(self.toml()["gedcom"]["proband"], "@I5@")
        self.assertIn("anna-example", self.toml()["people"])

    def test_an_edited_file_is_left_alone(self):
        self.bring(tree_ged=TREE)
        self.set_up("", "", "")
        path = self.folder / "family.toml"
        path.write_text(path.read_text(encoding="utf-8").replace('owner = ""', 'owner = "Anna"'), encoding="utf-8")
        edited = path.read_bytes()
        self.bring(segments_csv=SEGMENTS)
        t, changed = self.set_up(again=True)
        self.assertFalse(changed)
        self.assertIn("by hand", t.heard)
        self.assertEqual(path.read_bytes(), edited)
        self.assertFalse((self.folder / "notes" / "accessions.toml").exists() and
                         "anna-example" in (self.folder / "notes" / "accessions.toml").read_text(encoding="utf-8"))


class TestFolder(Case):
    def test_not_inside_the_code(self):
        t = Typed(str(config.ROOT / "mine"), f"'{self.folder}'")
        self.assertEqual(start.ask_folder(t), self.folder)
        self.assertIn("inside the program", t.heard)

    def test_a_dragged_folder(self):
        self.assertEqual(start.ask_folder(Typed(str(self.folder).replace(" ", "\\ "))), self.folder)


    def test_the_folder_from_last_time(self):
        self.folder.mkdir()
        with mock.patch.dict(start.os.environ, {"FAMILY_CONFIG": "/nowhere/family.toml"}):
            start.LAST.write_text(f"{self.folder}\n", encoding="utf-8")
            self.assertEqual(start.known_folder(), self.folder)

    def test_not_among_the_downloads(self):
        with mock.patch.object(start.Path, "home", lambda: self.folder):
            for code, at in ((self.folder / "Downloads" / "sg-main", self.folder / "Documents"),
                             (self.folder / "Code" / "sg", self.folder / "Code")):
                with mock.patch.object(start.config, "ROOT", code):
                    self.assertEqual(start.home(), at)


class TestRun(Case):
    """start() as a whole, with the pipeline and the server stood in for."""

    def run_start(self, *answers, steps=(("tree", "ok"),), record=True, unasked=0):
        self.ran = []
        left = [unasked] if unasked else []

        def fake(module, *args, folder, offline=False):
            self.ran.append(module + (" offline" if offline else ""))
            out = folder / "output"
            out.mkdir(exist_ok=True)
            if module == "sg.pipeline" and record:
                (out / "index.html").write_text("", encoding="utf-8")
                (out / "BUILD.json").write_text(start.json.dumps(
                    {"status": "ok", "code": {"label": "week/2026-W52", "pinned": True}, "steps": [{"name": n, "status": s, "error": "", "warnings": []}
                                               for n, s in steps]}), encoding="utf-8")
            if module == "sg.pipeline":
                (out / start.stepdeps.MANIFEST).write_text(start.json.dumps(
                    {"places": {"outputs": [], **({"unasked": left.pop()} if left else {})}}), encoding="utf-8")
            said = "serving x at http://127.0.0.1:8001/" if module == "sg.serve" else "tree  ok"
            return start.subprocess.Popen([start.sys.executable, "-c", f"print({said!r})"],
                                          stdout=start.subprocess.PIPE, text=True)
        t = Typed(*answers)
        with mock.patch.object(start, "_run", fake), mock.patch.object(start.sys.stdout, "isatty", lambda: False):
            start.start(t, self.folder)
        self.assertEqual(t.answers, [], t.heard)
        return t

    def test_first_and_second_time(self):
        self.bring(tree_ged=TREE)
        t = self.run_start("", "", "", "")
        self.assertEqual(self.ran, ["sg.pipeline offline", "sg.serve"])
        self.assertIn("http://127.0.0.1:8001/", t.heard)
        self.assertIn("Family", t.heard)
        self.assertTrue((self.folder / "output" / "report.txt").exists())   # also when all went well
        self.assertIn("look wrong or empty", t.heard)
        self.run_start("")                              # Enter opens what is there
        self.assertEqual(self.ran, ["sg.serve"])
        self.run_start("b")
        self.assertEqual(self.ran, ["sg.pipeline offline", "sg.serve"])

    def test_the_pages_come_before_the_lookups(self):
        self.bring(tree_ged=TREE)
        t = self.run_start("", "", "", "", unasked=7)
        self.assertEqual(self.ran, ["sg.pipeline offline", "sg.serve", "sg.pipeline"])
        self.assertLess(t.heard.index("The pages open"), t.heard.index("Everything is looked up"))
        self.run_start("")                              # nothing left: they just open
        self.assertEqual(self.ran, ["sg.serve"])

    def test_lookups_left_go_on_the_next_time(self):
        self.bring(tree_ged=TREE)
        self.run_start("", "", "", "")
        (self.folder / "output" / start.stepdeps.MANIFEST).write_text('{"places": {"unasked": 2}}', encoding="utf-8")
        self.assertIn("Everything is looked up", self.run_start("").heard)
        self.assertEqual(self.ran, ["sg.serve", "sg.pipeline"])

    def built(self, unplaced="Nowhere Example"):
        """A build with two places and two record books, one of each not found."""
        self.bring(tree_ged=TREE)
        self.run_start("", "", "", "")
        (self.folder / "store").mkdir(exist_ok=True)
        db = start.sqlite3.connect(self.folder / "store" / "tree.sqlite")
        db.execute("create table event (place, place_id)")
        db.executemany("insert into event values (?,?)", [("Vadstena", "p1"), ("Vadstena", None), (unplaced, None), ("", None)])
        db.commit()
        db.close()
        (self.folder / "output" / "volume_refs.csv").write_text(
            "volume,ra_code,ra_status\nA,SE/X/1/A/1,found\nB,SE/X/1/A/2,no such volume at Riksarkivet\nC,,\n", encoding="utf-8")

    def test_the_menu_says_where_it_stands(self):
        self.built()
        t = self.run_start("")
        self.assertRegex(t.heard, r"my family, built \d{4}-")
        self.assertIn("Places        1 of 2 found", t.heard)
        self.assertIn("Record books  1 of 2 found", t.heard)
        self.assertNotIn("look up the rest", t.heard)

    def test_the_menus_report_names_what_was_not_found(self):
        self.built()
        t = self.run_start("r", "")
        self.assertIn("  Nowhere Example\n", t.heard)
        self.assertIn("  SE/X/1/A/2\n", t.heard)
        self.assertNotIn("  Vadstena", t.heard)
        self.assertNotIn("Nowhere", (self.folder / "output" / "report.txt").read_text(encoding="utf-8"))   # it is emailed
        self.assertEqual(self.ran, ["sg.serve"])        # and the menu came back

    def test_clean_asks_and_then_builds(self):
        self.bring(tree_ged=TREE)
        self.run_start("", "", "", "")
        self.run_start("c", "", "")                     # Enter leaves it; the menu again
        self.assertEqual(self.ran, ["sg.serve"])
        t = self.run_start("c", "c")
        self.assertIn("files deleted", t.heard)
        self.assertEqual(self.ran, ["sg.pipeline offline", "sg.serve"])
        self.assertTrue((self.folder / "input" / "tree.ged").exists())

    def test_settings_saved_after_the_build_are_built(self):
        self.bring(tree_ged=TREE)
        self.run_start("", "", "", "")
        later = start._record_time(self.folder) + 10**9
        start.os.utime(self.folder / "family.toml", ns=(later, later))
        self.assertIn("Build the pages now?", self.run_start("").heard)
        self.assertEqual(self.ran, ["sg.pipeline offline", "sg.serve"])

    def test_told_to_stop_it_says_nothing_of_a_failed_build(self):
        self.folder.mkdir()
        run = start.subprocess.Popen([start.sys.executable, "-c", "print('KeyboardInterrupt')"],
                                     stdout=start.subprocess.PIPE, text=True)
        closing, t = start.threading.Event(), Typed()
        closing.set()
        start.look_up(t, self.folder, start.Build(run, None), closing)
        self.assertEqual(t.said, [])

    def test_every_step_has_its_part(self):
        self.assertEqual([start._part(Typed(), n) for n in ("painter", "relatives", "tree", "residences", "geography", "index")],
                         ["DNA"] * 2 + ["Tree and archives"] * 2 + ["The pages"] * 2)

    def test_a_build_forces_no_step(self):
        self.assertEqual(start.pipeline.STEPS[0][0], "tests")
        self.assertEqual(start._ARGS, ("--keep-going", start.pipeline.STEPS[1][0]))

    def test_a_view_without_its_files_says_what_it_takes(self):
        self.bring(tree_ged=TREE)
        self.assertRegex(self.run_start("", "", "", "").heard, r"lack files so far:\n  Genome +takes a list of the DNA segments")
        self.bring(segments_csv=SEGMENTS)
        self.assertNotIn("lack files", self.run_start("", "", "", "").heard)

    def test_the_step_under_way_is_shown(self):
        said = ("import time; time.sleep(1); print('tree ok', flush=True); "
                "print('  progress: places looked up: 3 of 70, about 6 min left', flush=True); time.sleep(1); print('places ok')")
        run = start.subprocess.Popen([start.sys.executable, "-c", said], stdout=start.subprocess.PIPE, text=True)
        out = io.StringIO()
        with mock.patch.object(out, "isatty", lambda: True), mock.patch.object(start.sys, "stdout", out):
            lines = list(start._progress(Typed(), run, ["tree", "places"]))
        self.assertEqual(lines, ["tree ok", "places ok"])
        self.assertIn("step 1 of 2, tree, 0 min", out.getvalue())
        self.assertIn("Tree and archives: step 2 of 2, places, 0 min (3 of 70, about 6 min left)", out.getvalue())

    def test_changing_the_answers_builds(self):
        self.bring(tree_ged=TREE)
        self.run_start("", "", "", "")
        self.run_start("a", "", "bo", "", "", "")
        self.assertEqual(self.ran, ["sg.pipeline offline", "sg.serve"])
        self.assertEqual(self.toml()["gedcom"]["proband"], "@I5@")

    def test_the_language_changed_on_the_way(self):
        self.bring(tree_ged=TREE)
        t = self.run_start("", "", "", "l", "")
        self.assertIn("Bygger", t.heard)

    def test_a_failed_step_offers_a_report(self):
        self.bring(tree_ged=TREE)
        with mock.patch.object(start.report, "write", lambda folder: "what went wrong"):
            t = self.run_start("", "", "", "", steps=[("tree", "ok"), ("family", "failed")])
        self.assertIn("1 of the steps failed: family", t.heard)
        self.assertTrue((self.folder / "output" / "report.txt").exists())
        self.assertIn(start.report.ADDRESS, t.heard)

    def test_a_stranger_among_the_files_is_offered_a_description_once(self):
        self.bring(tree_ged=TREE, odd_csv="colour,weight\nred,1\nblue,2\n")
        t = self.run_start("", "", "", "")
        self.assertIn("didn't recognise these files: odd.csv", t.heard)
        self.assertIn(start.report.ADDRESS, t.heard)
        self.assertNotIn("didn't recognise", self.run_start("b").heard)

    def test_a_build_that_never_began(self):
        self.bring(tree_ged=TREE)
        t = self.run_start("", "", "", "", record=False)
        self.assertIn("didn't get going", t.heard)
        self.assertIn("no pages", t.heard)


if __name__ == "__main__":
    unittest.main()
