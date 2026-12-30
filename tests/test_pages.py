"""The view pages' templates and scripts (sg/views/pages): each page's
template takes its script once, and every script parses (node --check;
skipped without node). Placeholders such as __DATEJS__ are plain
identifiers, so the files parse as they are."""
import json
import shutil
import subprocess
import unittest

from sg.views import page_rows, viewkit


class TestPages(unittest.TestCase):
    def test_each_template_takes_its_script_once(self):
        for html in viewkit.PAGES.glob("*.html"):
            self.assertEqual(html.read_text(encoding="utf-8").count("__JS__"), 1, html.name)
            self.assertTrue(html.with_suffix(".js").exists(), html.name)

    @unittest.skipUnless(shutil.which("node"), "node not installed")
    def test_scripts_parse(self):
        for js in sorted(viewkit.PAGES.rglob("*.js")):
            p = subprocess.run(["node", "--check", str(js)], capture_output=True, text=True)
            self.assertEqual(p.returncode, 0, f"{js.name}: {p.stderr[:300]}")

    @unittest.skipUnless(shutil.which("node"), "node not installed")
    def test_selection_rules(self):
        """rules.js on three synthetic people (no real names)."""
        js = page_rows.script(page_rows.GEOGRAPHY) + viewkit.FOLD_JS + "\n" + viewkit.RULES_JS + r"""
const T={t:['birth','death','household examination'],place:['A-by/Gården','parish:A-by','parish:B-by',''],
 parish:['A-by','B-by',''],name:['Gården, A-by, Landskap','A-by','B-by, Landskap','']};
// the rows as the page has them, their fields in page_rows' order
const P=asRows('MapPerson',[['p0','Anna Svensdotter','Svensdotter','ancestor','F','FM',1820,null,[],''],
 ['p1','Per Svensson','Svensson','relative','F','FMF',1830,null,[],''],
 ['p2','Lisa Persdotter','Persdotter','spouse of relative','','',1850,1900,[],'']]);
const R=asRows('Point',[[0,0,0,1820,1820,0,0,0,0,0,0,0],[1,0,0,1830,1830,0,0,0,0,1,0,1],[1,2,0,1850,1855,0,0,0,0,0,0,0],
 [2,0,0,1850,1850,0,0,0,0,2,1,2],[2,1,0,1900,1900,0,0,0,0,2,1,2]]);
const ST=asRows('Step',[[1,2,220,0]]),EN=asRows('LooseEnd',[[2,1855,25,'','SE/X/A I/3 (1856–1860)','v','open','household','p. 5, Anna']]);
const RU=makeRules(P,R,T,ST,EN);
const out={};for(const q of process.argv.slice(1)){const r=RU.parse(q);out[q]=r.error?'error':[...(RU.pick(r)||[])].sort()}
console.log(JSON.stringify(out))"""
        cases = {"born@Gården": [0], "born@A-by": [0, 1], "born@a-by/gården": [0], "person:born@Landskap": [0, 2],
                 "line@FM": [0, 1], "line@FMF": [1], "!died": [0, 1], "born:1840-1860": [2],
                 "kin@ancestor|relative": [0, 1], "lived@Gården": [1], "surname@Svenson": [1],
                 "name@per": [1, 2], "born@A-by,!lived": [0], "foo@x": "error",
                 "born:18x": "error", "line": "error",
                 "step:km>30": [0], "step:km<30": [], "step:line@FMF": [0], "step:line@FM,to@Gården": [0],
                 "step:year:1800-1849": [], "end:open": [0], "end:age<20": [], "end:year:1850-1860": [0],
                 "end:at@Gården,!left": [0], "end:none": [], "end:household": [0], "end:cited": [], "end:km>3": "error", "step:age<3": "error",
                 "step:km=3": "error"}
        p = subprocess.run(["node", "-e", js, *cases], capture_output=True, text=True)
        self.assertEqual(p.returncode, 0, p.stderr[:500])
        self.assertEqual(json.loads(p.stdout), cases)


class TestGeography(unittest.TestCase):
    @unittest.skipUnless(shutil.which("node"), "node not installed")
    def test_spouses_in_a_popup_by_given_name(self):
        """givenOf (name.js) on what the map page holds: a starred name, a
        double surname, a surname alone, none, a pseudonym (synthetic)."""
        js = "const tx=s=>s;" + viewkit.NAME_JS + "\nconsole.log(JSON.stringify(JSON.parse(process.argv[1]).map(a=>givenOf(...a))))"
        cases = [("Anna Maria* Example", "Example", "Maria"), ("Anna Maria von Example", "von Example", "Anna Maria"),
                 ("Stina", "", "Stina"), ("Example", "Example", "Example"), ("", "", "name unknown"),
                 ("No. 2", "FF… line", "No. 2")]
        p = subprocess.run(["node", "-e", js, json.dumps([c[:2] for c in cases])], capture_output=True, text=True)
        self.assertEqual(p.returncode, 0, p.stderr[:500])
        self.assertEqual(json.loads(p.stdout), [c[2] for c in cases])

    def test_pack(self):
        """People and points as named rows, their strings in the tabs; the
        step between two places and the loose end after it (synthetic)."""
        from sg.views import geoview
        who = dict(surname="Example", kin="ancestor", branch="F", lineage="F", died=None)
        people = {"I1": dict(who, id="I1", name="Per Example", born=1800, spouses=["I2", "I9"]),
                  "I2": dict(who, id="I2", name="Anna Example", born=1805, spouses=["I1"], unk="s")}
        at = lambda t, y, farm, lat: dict(p="I1", t=t, l="tree", y0=y, y1=y, d="year", date=str(y), name=farm, det="",
                                          parish="A-by", place=f"A-by/{farm}", lv="farm", lat=lat, lon=14.0)
        d = geoview.pack(people, [at("birth", 1800, "Gården", 57.0), at("residence", 1840, "Torpet", 57.1)])
        per, anna = d["people"]
        self.assertEqual((per.name, per.spouses, per.unknown), ("Per Example", [1], ""))      # I9 is not on the map
        self.assertEqual((anna.id, anna.unknown), ("I2", "s"))
        home = d["rows"][1]
        self.assertEqual((home.person, home.y0, home.lat, home.stay, home.entries), (0, 1840, 57.1, 2, 1))
        self.assertEqual([d["tabs"]["t"][home.type], d["tabs"]["name"][home.name], d["tabs"]["place"][home.place]],
                         ["residence", "Torpet", "A-by/Torpet"])
        step, = d["steps"]
        self.assertEqual((step.start, step.end, round(step.km), step.approx), (0, 1, 11, 0))
        end, = d["ends"]
        self.assertEqual((end.point, end.year, end.age, end.left, end.status), (1, 1840, 40, "", "?"))


class TestWorklist(unittest.TestCase):
    def test_tasks(self):
        """Loose ends become tasks by what to do (synthetic data)."""
        from sg.views import worklistview
        data = dict(tabs=dict(t=["birth", "residence"], name=["Gården, A-by"], parish=["A-by"]),
                    people=[["MH:I1", "Per*", "", "ancestor", "F", "FM", 1800, None, [], ""],
                            ["MH:I2", "Anna", "", "relative", "M", "MF", 1810, None, [], ""]],
                    rows=[[0, 0, 0, 1800, 1800, 0, 0, 0, 0, 0, 0, 0, "1800", "", "", 2, 1],
                          [1, 1, 0, 1840, 1845, 0, 0, 0, 0, 0, 0, 0, "1840–1845", "", "", 1, 1]],
                    ends=[[0, 1800, 0, "", "SE/X/A I/1 (1800–1810)", "v", "open", "household", "p. 3, father Nils"],
                          [1, 1845, 35, "emigrated", "", "", "?", "", ""]])
        t = worklistview.tasks(data)
        self.assertEqual([x[5] for x in t], ["page", "left"])
        self.assertEqual(t[0][8:], ["birth", "Gården, A-by", "A-by", "SE/X/A I/1 (1800–1810)", "v", "p. 3, father Nils"])
        self.assertEqual(t[1][8], "emigrated")

    def test_errata_tasks(self):
        """Errata by their state; a person's death fix read against the store."""
        from sg.views import worklistview
        people = {"MH:I1": dict(name="Per", kin="ancestor", lineage="FM", born=1800)}
        report = [(dict(key="person:MH:I1", field="death", was="1838", now="29 OCT 1838", date="2026-11-16"), "bad field 'death'", 0),
                  (dict(key="mh:9", field="page", was="35", now="36"), "applied", 1),
                  (dict(key="mh:8", field="page", was="1", now="2"), "retired", 1),
                  (dict(key="plac:X", text="two farms named X"), "orphan", 0),
                  (dict(key="mh:9", text="check the volume"), "attached", 1)]
        rows = [dict(mh_item="9", mh_id="MH:I1")]
        t = worklistview.errata_tasks(report, rows, people, {("MH:I1", "death"): "1838"})
        self.assertEqual([x[5] for x in t], ["upstream", "upstream", "retire", "orphan", "note"])
        self.assertEqual(t[1][0], "MH:I1")
        self.assertEqual(t[0][8], "death: 1838 → 29 OCT 1838")
        t = worklistview.errata_tasks(report[:1], rows, people, {("MH:I1", "death"): "29 OCT 1838"})
        self.assertEqual(t[0][5], "retire")

    def test_research_tasks(self):
        """A research entry hangs on the ancestor of its shortest lineage code,
        else its first tree evidence, else no one (synthetic data)."""
        from sg.views import worklistview
        people = {"a": dict(name="Per*", kin="ancestor", lineage="MF", born=1800),
                  "b": dict(name="Anna", kin="relative", lineage="MFF MFM", born=1830)}
        entries = {"q-x": dict(kind="question", status="open", title="Who?", created="2026-01-02",
                               lineage=["MFMM", "MF"]),
                   "f-y": dict(kind="finding", status="settled", title="So.", updated="2026-02-03",
                               evidence=["tree:b", "tree:gone"]),
                   "n-z": dict(kind="note", status="done", title="Aside", created="2026-03-04")}
        t = {r[9]: r for r in worklistview.research_tasks(entries, people)}
        self.assertEqual(t["q-x"][0], "a")
        self.assertEqual(t["q-x"][5:9], ["research", "2026-01-02", None, "question (open)"])
        self.assertEqual((t["f-y"][0], t["f-y"][6]), ("b", "2026-02-03"))
        self.assertEqual(t["n-z"][0], "")
        self.assertEqual(worklistview.anchors(dict(people=[["a", "Per*", "", "ancestor", "M", "MF", 1800, None, []],
                                                           ["b", "Anna", "", "relative", "F", "MFF MFM", 1830, None, []]])),
                         {"MF": "Per*"})

    def test_a_town_is_not_a_parish_we_failed_to_find(self):
        """A string naming a town, a kommun or a county has no parish in
        it: the work list says so instead of calling it unresolved."""
        from sg.views import worklistview
        pairs = [("Göteborg, Göteborg och Bohus län", "I1"), ("Malmöhus län", "I1"),
                 ("Ölmevalla, Hallands län", "I1")]
        why = {r[8]: r[9] for r in worklistview.place_tasks({}, [], pairs)}
        self.assertEqual(why["Göteborg, Göteborg och Bohus län"], "names a town or county, no parish")
        self.assertEqual(why["Malmöhus län"], "names a town or county, no parish")
        self.assertEqual(why["Ölmevalla, Hallands län"], "no parish known")

    def test_age_tasks(self):
        from sg.views import worklistview
        people = {"a": dict(name="A", born=1700, died=1810), "b": dict(name="B", born=1750, died=1800),
                  "c": dict(name="C", born=1790)}
        mis = [dict(xref="@I3@", name="C C", union="@F1@", parents="P & Q", partners=["X (✻ 1700)"],
                    why="the mother over 50 at the birth", candidates=["@F2@ (X ✻ 1700 @I9@)"]),
               dict(xref="@I2@", name="B B", union="@F1@", why="born after the mother's death", candidates=[])]
        t = worklistview.age_tasks(people, mis, {"@I3@": "c", "@I2@": "b"}, skip={"b"})
        self.assertEqual([(x[0], x[1], x[8], x[9], x[11]) for x in t],
                         [("c", "C", "the mother over 50 at the birth", "P & Q", "other unions: X (✻ 1700)"),
                          ("a", "A", "a life of 110 years", "", "born 1700, died 1810")])

    def test_age_tasks_name_people_a_tree_only_knows_by_xref(self):
        """No MyHeritage ids: the store keys people by the xref, and a child
        it doesn't hold at all is still named."""
        from sg.views import worklistview
        people = {"@I3@": dict(name="C", born=1790)}
        mis = [dict(xref="@I3@", name="C (✻ 1790)", union="@F1@", why="the father under 14 at the birth", candidates=[]),
               dict(xref="@I8@", name="H (✻ 1800)", union="@F2@", why="born after the mother's death", candidates=[])]
        t = worklistview.age_tasks(people, mis, {})
        self.assertEqual([(x[0], x[1]) for x in t], [("@I3@", "C"), ("", "H (✻ 1800)")])

    def test_place_tasks(self):
        from sg.views import worklistview
        people = {"a": dict(name="A", kin="relative", lineage="FMF"), "b": dict(name="B", kin="ancestor", lineage="FM")}
        t = worklistview.place_tasks(people, [("Ekeby", "a"), ("Ekeby", "b"), ("Ekeby", "b")],
                                     [("X-by, Y län, Sverige", "a"), ("Chicago, Illinois", "a")])
        self.assertEqual([(x[0], x[8], x[9], x[11]) for x in t],
                         [("b", "Ekeby", "not on the map", "3 events, 2 people"),
                          ("a", "X-by, Y län, Sverige", "no parish known", "1 event, 1 person")])

    def test_parent_and_gap_tasks(self):
        import tempfile, pathlib
        from sg.views import worklistview
        people = {"a": dict(name="A", kin="ancestor", born=1800), "b": dict(name="B", kin="ancestor", born=1830),
                  "c": dict(name="C", kin="relative", born=1860), "d": dict(name="D", kin="relative")}
        fams = {"F1": ("a", None), "F2": ("b", "x")}
        kids = {"F1": ["b"], "F2": ["c"]}
        t = {x[0]: x[8] for x in worklistview.parent_tasks(people, fams, kids, {"a": "A-by"})}
        self.assertEqual(t, {"a": "both parents unknown", "b": "mother unknown"})
        with tempfile.TemporaryDirectory() as d:
            f = pathlib.Path(d) / "r.csv"
            f.write_text("mh_id,label,kin,kind,start,end,parish,place,detail\n"
                         "b,B,ancestor,gap,1841,1850,,A-by X → A-by Y,SE/X/A I/3 (1846–1850)\n"
                         "b,B,ancestor,record,1830,1840,A-by,X,v\n", encoding="utf-8")
            g = worklistview.gap_tasks(f, people)
        self.assertEqual([(x[5], x[6], x[11]) for x in g], [("gap", "1841–1850", "SE/X/A I/3 (1846–1850)")])

    @unittest.skipUnless(shutil.which("node"), "node not installed")
    def test_links(self):
        js = viewkit.LINKS_JS + r"""
console.log(JSON.stringify([linkTo('family.html',{person:'MH:I1'}),linkTo('geography.html',{person:'MH:I1',sel:'end:open'}),
 linkTo('archives.html',{parish:'A-by'}),linkTo('genome.html',{person:'MH:I1'}),linkTo('worklist.html',{person:'MH:I1'})]))"""
        p = subprocess.run(["node", "-e", js], capture_output=True, text=True)
        self.assertEqual(json.loads(p.stdout), ["family.html#p=MH:I1", "geography.html#sel=end:open",
                                                "archives.html#parish=A-by&kin=all", "genome.html",
                                                "worklist.html#person=MH:I1"])


if __name__ == "__main__":
    unittest.main()
