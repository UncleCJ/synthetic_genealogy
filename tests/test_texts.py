"""The views in Swedish and English (sg/views/pages/texts.toml): every text
the pages ask for has a Swedish one with the same blanks, no entry is left
over, the language is chosen as start(1) chooses it, and a relation is
named the Swedish way."""
import json
import re
import shutil
import subprocess
import unittest
from collections.abc import Iterator
from html.parser import HTMLParser

from sg.common import kits
from sg.views import geoview, homeview, viewkit, worklistview

PAGES = ("home", "family", "geography", "archives", "genome", "worklist")
SHARED = ("date", "name", "offline")          # scripts whose texts are in [shared]
QUOTED = re.compile(r"'((?:[^'\\]|\\.)*)'")
BLANK = re.compile(r"\{\w+\}")


class Markup(HTMLParser):
    """The texts, tooltips and placeholders standing in a template."""

    def __init__(self, html: str) -> None:
        super().__init__()
        self.found: set[str] = set()
        self.inside = ""
        self.feed(html)

    def handle_starttag(self, tag, attrs):
        self.inside = tag
        self.found |= {v for k, v in attrs if k in ("title", "placeholder") and v}

    def handle_endtag(self, tag):
        self.inside = ""

    def handle_data(self, data):
        text = " ".join(data.split())
        if self.inside not in ("script", "style", "code") and re.search(r"[A-Za-z]{2}", text) and "__" not in text:
            self.found.add(text)


def calls(js: str) -> Iterator[str]:
    """The texts a script gives tx, txn and family.js's kin: the quoted ones
    outside the blanks' values, a comparison's own string left out."""
    for m in re.finditer(r"\b(?:txn?|kin)\(", js):
        depth, i, start = 1, m.end(), m.end()
        while depth and i < len(js):
            if js[i] == "'":
                i = QUOTED.match(js, i).end()
                continue
            if js.startswith(",{", i) and depth == 1:
                break
            depth += (js[i] in "(") - (js[i] in ")")
            i += 1
        said = re.sub(r"[=!]==?'[^']*'|\['[^']*'\]", "", js[start:i])
        yield from (q.replace("\\'", "'") for q in QUOTED.findall(said))


def asked(page: str) -> set[str]:
    js = "\n".join((viewkit.PAGES / f"{page}.js").read_text(encoding="utf-8").splitlines())
    return {t for t in calls(js) if re.search(r"[A-Za-z]", t)} | Markup((viewkit.PAGES / f"{page}.html").read_text(encoding="utf-8")).found


class TestTexts(unittest.TestCase):
    def held(self, page):
        return viewkit.TEXTS["shared"] | viewkit.TEXTS.get(page, {})

    def test_every_text_has_a_swedish_one(self):
        for page in PAGES:
            self.assertEqual(sorted(asked(page) - set(self.held(page))), [], page)
        for name in SHARED:
            js = (viewkit.PAGES / "shared" / f"{name}.js").read_text(encoding="utf-8")
            self.assertEqual(sorted(set(calls(js)) - set(viewkit.TEXTS["shared"])), [], name)

    def test_the_words_that_come_with_the_data(self):
        self.assertLessEqual({t for _, t in viewkit.VIEWS}, set(viewkit.TEXTS["shared"]))
        self.assertLessEqual(set(homeview.ABOUT.values()), set(self.held("home")))
        self.assertLessEqual({t for kind in worklistview.KINDS for t in kind}, set(self.held("worklist")))
        self.assertLessEqual({lab for _, lab, *_ in kits.ENTRY}, set(self.held("genome")))
        self.assertLessEqual({geoview.SERVED, *geoview.RECORD_EVENTS.values()}, set(self.held("geography")))

    def test_the_same_blanks(self):
        for page, texts in viewkit.TEXTS.items():
            for en, sv in texts.items():
                self.assertTrue(sv.strip(), (page, en))
                self.assertEqual(set(BLANK.findall(en)), set(BLANK.findall(sv)), (page, en))

    def test_nothing_left_over(self):
        """An entry whose English text stands nowhere in the code any more."""
        code = "\n".join(p.read_text(encoding="utf-8").replace("\\'", "'").replace("&amp;", "&")
                         for p in [*viewkit.PAGES.rglob("*.js"), *viewkit.PAGES.glob("*.html"),
                                   *(viewkit.PAGES.parents[1]).rglob("*.py")])
        flat = " ".join(code.split())
        for page, texts in viewkit.TEXTS.items():
            self.assertEqual([en for en in texts if " ".join(en.split()) not in flat], [], page)


@unittest.skipUnless(shutil.which("node"), "node not installed")
class TestInTheBrowser(unittest.TestCase):
    def node(self, js: str, *args: str):
        p = subprocess.run(["node", "-e", js, *args], capture_output=True, text=True)
        self.assertEqual(p.returncode, 0, p.stderr[:500])
        return json.loads(p.stdout)

    def test_the_language(self):
        """The first of the two in the browser's list; one chosen before wins."""
        js = viewkit.texts_js("family.html").replace("langNav();", "") + """
console.log(JSON.stringify([LANG,tx('Family'),txn(2,'{n} child','{n} children'),ofName('Nils'),tx('constructor')]))"""
        for listed, kept, lang in ((["en-US", "en-SE", "sv-SE"], None, "en"), (["de-DE", "sv-SE", "en"], None, "sv"),
                                   (["fi-FI"], None, "en"), (["en-US"], "sv", "sv"), (["es-SV"], None, "en")):
            env = (f"Object.defineProperty(globalThis,'navigator',{{value:{{languages:{json.dumps(listed)}}},configurable:true}});"
                   f"Object.defineProperty(globalThis,'localStorage',{{value:{{getItem:()=>{json.dumps(kept)}}},configurable:true}});")
            said = {"en": ["en", "Family", "2 children", "Nils's", "constructor"],
                    "sv": ["sv", "Familj", "2 barn", "Nils", "constructor"]}[lang]
            self.assertEqual(self.node(env + js), said, listed)

    def test_relations_in_swedish(self):
        cases = {"F||": "far", "FM||": "farmor", "FFM||": "farfars mor", "MFFM||": "morfars farmor",
                 "|M|": "son", "|F,M|": "dotterson", "|M,M,F|": "sonsons dotter", "|,|": "barnbarn", "|M,|": "sons barn",
                 "F|M|": "bror", "F|F|half": "halvsyster", "F||?": "far", "F|M,M|": "brorson", "F|M,F|": "brorsdotter",
                 "F|F,F|": "systerdotter", "F|,|": "syskonbarn", "F|M,M,F|": "brors sondotter",
                 "FF|M|": "farbror", "MF|F|": "moster", "FF||": "farfar", "FFF|M|": "farfars bror",
                 "FF|M,F|": "kusin", "FFF|M,F|": "fars kusin", "FF|M,F,M|": "kusins son",
                 "FFF|M,F,M|": "syssling", "FFFF|M,F,M,M|": "brylling", "MFFF|M,F|": "morfars kusin"}
        js = viewkit.SLAKT_JS + """
console.log(JSON.stringify(process.argv.slice(1).map(c=>{const [u,d,h]=c.split('|');return slakt(u,d?d.split(','):[],h==='half')})))"""
        self.assertEqual(dict(zip(cases, self.node(js, *cases), strict=True)), cases)


if __name__ == "__main__":
    unittest.main()
