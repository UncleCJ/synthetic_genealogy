"""The family page on a synthetic store: lineage codes and counts."""
import json
import shutil
import sqlite3
import subprocess
import unittest

from sg.views import familyview as fv
from sg.views import archivesview
from sg.views.viewkit import FOLD_JS, name_fold


def store():
    db = sqlite3.connect(":memory:")
    db.executescript("""
    create table person(id, given, surname, sex);
    create table event(owner, tag, type, date, place, value, n, place_id);
    create table place(id, name, parish);
    create table family(id, husb, wife);
    create table child(family, child);
    create table citation(owner);
    create table dna_match(person);
    create table out_assertions_tree(lineage, match_key);
    insert into person values ('me','A','X','M'),('f','B','X','M'),('m','C','Y','F'),
                              ('ff','D','X','M'),('sib','E','X','F'),('kid','G','X','M');
    insert into event(owner, tag, date) values ('me','BIRT','1980'),('f','BIRT','ABT 1950'),('f','DEAT','2010');
    insert into family values ('F1','f','m'),('F2','ff',null),('F3','me',null);
    insert into child values ('F1','me'),('F1','sib'),('F2','f'),('F3','kid');
    insert into citation values ('f'),('f');
    insert into out_assertions_tree values ('FF','a'),('FF','a'),('FF','b'),('M','c');
    """)
    return db


class FamilyLens(unittest.TestCase):
    def test_lineage_codes_collapse(self):
        # one person reached by two paths keeps both codes
        par = {"me": ("f", "m"), "f": ("x", None), "m": ("x", None)}
        self.assertEqual(fv.lineage_codes(par, "me")["x"], ["FF", "MF"])

    def test_death_erratum(self):
        fix = [dict(key="person:sib", field="death", was="", now="ABT OCT 2026", source="CJ")]
        d = fv.collect(store(), "me", fixes=fix)
        p = {r.id: r for r in d["people"]}
        self.assertEqual((p["sib"].death, p["sib"].death_date), (2026, "ABT OCT 2026"))
        self.assertEqual(d["life"]["sib"][-1][:2], ("DEAT", "ABT OCT 2026"))
        # the store now says something else: the erratum does not apply
        fix[0]["was"] = "1990"
        self.assertIsNone({r.id: r for r in fv.collect(store(), "me", fixes=fix)["people"]}["sib"].death)

    def test_unknown_names(self):
        # the tree's markers for an unknown name read as absent; a doubt is a name
        db = store()
        db.executescript("insert into person values ('u1','okänd','','F'),('u2','','Svensson','M'),"
                         "('u3','Anders','NN','M'),('u4','Peter?','','M');")
        p = {r.id: r for r in fv.collect(db, "me")["people"]}
        self.assertEqual([p[x].name for x in ("u1", "u2", "u3", "u4")], ["", "Svensson", "Anders", "Peter?"])
        self.assertEqual([p[x].unknown for x in ("u1", "u2", "u3", "u4", "me")], ["gs", "g", "s", "s", ""])
        self.assertEqual([p[x].given_len for x in ("u2", "u3", "me")], [0, 6, 1])

    def test_collect(self):
        d = fv.collect(store(), "me")
        p = {r.id: r for r in d["people"]}
        self.assertEqual(p["f"].codes, ["F"])
        self.assertEqual((p["f"].birth, p["f"].death), (1950, 2010))
        self.assertEqual(p["f"].citations, 2)
        self.assertEqual(p["ff"].matches, 2)    # matches a, b counted once each
        self.assertEqual(p["sib"].codes, [])       # not an ancestor
        self.assertIn(("F1", "f", "m", ["me", "sib"], None, "", None), d["fams"])


if __name__ == "__main__":
    unittest.main()


class ReferenceOrder(unittest.TestCase):
    VARIANTS = [("Oscar", "Oskar"), ("Carl", "Karl"), ("Gustaf", "Gustav"),
                ("Christina", "Kristina"), ("Eric", "Erik"), ("Fredric", "Fredrik"),
                ("Johan", "Johann"), ("Margareta", "Margaretha"), ("Svenning", "Svening"),
                ("Josephina", "Josefina"), ("Wilhelm", "Vilhelm"), ("Alexander", "Aleksander"),
                ("Gustafsson", "Gustavson"), ("Söderström", "Soderstrom")]

    def test_added_beside_myheritage(self):
        db = sqlite3.connect(":memory:")
        db.executescript("""
        create table event(owner, tag, type, date, n);
        create table source(id, title);
        create table citation(n, owner, event, source, page, origin);
        create table change(at, who, what, why);
        insert into event(owner, tag, date, n) values ('p','DEAT','1 JAN 1850',5),('p','BURI','9 JAN 1850',6);
        insert into source values ('SRC:a','Exempel kyrkoarkiv, F:1');
        insert into citation values (1,'p',5,'SRC:a','nr 3; bild C0000001_00012','edit:T'),
                                    (2,'p',6,'SRC:a','nr 3; bild C0000001_00012','edit:T');
        insert into change values ('2026-01-02 10:00','T','p: cited SRC:a nr 3; bild C0000001_00012 on event 5','the entry quoted');
        """)
        fix = [dict(key="person:p", field="death", was="2 JAN 1850", now="1 JAN 1850", source="F:1", date="2026-01-02")]
        note = [dict(key="person:p", text="a lead", date="2026-01-03"), dict(key="volume:x", text="not a person")]
        a = fv.added(db, note, fix)["p"]
        self.assertEqual([r.kind for r in a], ["fix", "src", "note"])
        self.assertEqual(a[1][1:], ("2026-01-02", "death, burial — Exempel kyrkoarkiv, F:1; nr 3; bild C0000001_00012",
                                    "the entry quoted", "C0000001_00012"))
        self.assertEqual(fv.added(store(), note, fix)["p"][-1].text, "a lead")   # a store without edits

    def test_name_fold_variants(self):
        for a, b in self.VARIANTS:
            self.assertEqual(name_fold(a), name_fold(b), (a, b))
        self.assertNotEqual(name_fold("Anna"), name_fold("Hanna"))
        # a partial query still finds the longer name
        self.assertIn(name_fold("Gustaf"), name_fold("Gustafsson"))
        self.assertIn(name_fold("Osc"), name_fold("Oskar"))
        # archive volume codes stay apart: doubled letters fold only inside a word
        self.assertNotIn(name_fold("A I/3"), name_fold("A II/3"))
        self.assertEqual(name_fold("Qvarnby"), name_fold("Kvarnby"))

    @unittest.skipUnless(shutil.which("node"), "node not installed")
    def test_page_fold_matches_python(self):
        for page in (fv.HTML, archivesview.HTML):
            self.assertIn("__FOLDJS__", page)
        names = [n for pair in self.VARIANTS for n in pair] + ["Ann-Mari (Lind)*", "A II/3"]
        prog = f"{FOLD_JS}\nconsole.log(JSON.stringify({json.dumps(names)}.map(fold)))"
        out = subprocess.run(["node", "-e", prog], capture_output=True, text=True, check=True).stdout
        self.assertEqual(json.loads(out), [name_fold(n) for n in names])

    def test_order_key(self):
        from sg.readers import references as r
        refs = [("1830-1835", "B", "A I", "10"), ("1830-1835", "B", "A I", "9"),
                ("1830-1835", "A", "C I", "1"), ("1820-1830", "Z", "F I", "1"),
                ("1830-1835", "B", "A IX", "1"), ("1830-1835", "B", "A V", "1"), ("", "A", "A I", "1")]
        got = sorted(refs, key=lambda x: r.order_key(*x))
        self.assertEqual(got, [("1820-1830", "Z", "F I", "1"), ("1830-1835", "A", "C I", "1"),
                               ("1830-1835", "B", "A I", "9"), ("1830-1835", "B", "A I", "10"),
                               ("1830-1835", "B", "A V", "1"), ("1830-1835", "B", "A IX", "1"),
                               ("", "A", "A I", "1")])

    def test_references_split(self):
        rows = [dict(mh_id="x", tier="tree", url="https://www.myheritage.se/person-1_SITEA_SITEA/x"),
                dict(mh_id="x", tier="tree", source_title="Geni World Family Tree"),
                dict(mh_id="x", tier="mh-record", years="1850-1855",
                parish="P", series="A I", vol="3", volume="P A I/3", page="12", event="person"),
                dict(mh_id="x", tier="plac-only")]
        refs, trees = fv.references(rows)
        self.assertEqual(trees, {"x": ["SITEA", "Geni"]})
        self.assertEqual(refs["x"][0][2:5], ("P A I/3", "1850-1855", "12"))
        self.assertEqual(refs["x"][0][7:], ("P", 1, [], [], ""))

    def test_references_same_page_merged(self):
        base = dict(mh_id="x", tier="mh-record", years="1850-1855", parish="P", series="A I",
                    vol="3", volume="P A I/3", page="12")
        rows = [dict(base, event="person", url="https://www.myheritage.se/r/1"),
                dict(base, event="birth", event_date="1850", url="https://sok.riksarkivet.se/bildvisning/C1_00020"),
                dict(base, event="person", url="https://www.myheritage.se/r/1")]
        refs, _ = fv.references(rows)
        self.assertEqual(len(refs["x"]), 1)
        r = refs["x"][0]
        self.assertEqual(r.count, 3)
        self.assertEqual(r.more, [["birth", "1850"]])
        self.assertEqual(r.urls, ["https://sok.riksarkivet.se/bildvisning/C1_00020"])

    def test_references_copy_folded_into_lead(self):
        base = dict(mh_id="x", years="1850-1855", parish="P", series="A I", vol="3", volume="P A I/3",
                    event="person")
        rows = [dict(base, tier="mh-record", page="13", same_as="ra-full P A I/3 p. 12 bild 9 (person)"),
                dict(base, tier="ra-full", page="12")]
        refs, _ = fv.references(rows)
        self.assertEqual([(r.page, r.tier, r.count) for r in refs["x"]], [("12", "ra-full", 2)])

    def test_check_hint(self):
        rows = [dict(mh_id="x", tier="mh-record", years="1850-1855", parish="P", series="A I", vol="3",
                     volume="P A I/3", page="12", event="person")]
        checks = {("x", "P A I/3", "12"): ("page not labelled, guessed 8-10: row found", "9", "H. Anna", "")}
        refs, _ = fv.references(rows, None, checks)
        self.assertEqual(refs["x"][0].hint, "page not labelled; on image 9: read on the page: 'H. Anna'")
        self.assertEqual(fv.check_hint(("counted by sides? p. 64, guessed 70-78: row found", "74", "A.", "")),
                         "counted by sides? p. 64; on image 74: read on the page: 'A.'")
        self.assertTrue(fv.check_hint(("counted by sides? p. 12, looked at 9-10: row found", "10", "L", ""))
                        .startswith("counted by sides? p. 12; on image 10"))
        self.assertIn("another volume", fv.check_hint(("past the last label", "", "", "")))
        self.assertEqual(fv.check_hint(("farm read", "3", "", "Byn")), "the farm read on the page ('Byn'), not the person")

    def test_page_hint(self):
        pages = {("C1", 20): ("406", "407", "label differs")}
        url = "https://sok.riksarkivet.se/bildvisning/C1_00020"
        self.assertEqual(fv.page_hint(pages, [url], "407"), "")          # the cited page is the one written
        self.assertIn("p. 407 written", fv.page_hint(pages, [url], "406"))
        self.assertEqual(fv.page_hint(pages, ["https://x/y"], "1"), "")

    def test_shelf_hints_absent(self):
        import tempfile
        with tempfile.TemporaryDirectory() as d:
            self.assertEqual(fv.shelf_hints(d, d), ({}, {}, {}, {}, {}))

    def test_page_data_round_trip(self):
        from sg.views import viewkit
        data = dict(people=[["MH:I1", "Å </script> ö", 1850]])
        page = fv.HTML.replace("__NAV__", "").replace("__DATEJS__", "")
        out = viewkit.embed(page, data)
        self.assertNotIn("__DATA__", out)
        self.assertNotIn("</script> ö", out)
        head, back, tail = viewkit.embedded(out)
        self.assertEqual(back, data)
        self.assertEqual(head + viewkit.pack_data(back) + tail, out)
