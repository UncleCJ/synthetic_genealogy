"""Rule packs: the loader, its schema, layers and self-test, on made-up
packs; and the shipped packs' own self-test."""
import tempfile
import textwrap
import unittest
from pathlib import Path

from sg.common import rules

SEGMENTS = '''
[pack]
id = "formats-example"
kind = "format"
version = 1
requires = ">= week/2026-W52"

[[rule]]
id = "example-segments"
data_kind = "segment list"
platform = "Example DNA"
required = ["chrom", "start", "end", "cM"]
examples = [{ headers = ["Chr", "Start", "End", "cM", "Match"] },
            { headers = ["Kromosom", "Startplats", "Slut", "Centimorgan"] }]
counterexamples = [{ headers = ["Chr", "Start", "cM"] }]
[rule.columns]
match = ["Match"]
chrom = ["Chr", "Kromosom"]
start = ["Start", "Startplats"]
end = ["End", "Slut"]
cM = ["cM", "Centimorgan"]

[[rule]]
id = "example-tree"
data_kind = "tree"
lines = ['^0 HEAD\\b', '^1 GEDC\\b']
examples = [{ lines = ["0 HEAD", "1 SOUR Example", "1 GEDC", "2 VERS 5.5.1"] }]
counterexamples = [{ lines = ["0 HEAD", "1 SOUR Example"] }]
'''


def pack(text, **swap):
    """SEGMENTS with some lines changed: swap={old: new}."""
    for old, new in swap.items():
        assert old in text, old
        text = text.replace(old, new)
    return textwrap.dedent(text)


class Loader(unittest.TestCase):
    def setUp(self):
        self.d = Path(tempfile.mkdtemp())
        self.shipped, self.local = self.d / "shipped", self.d / "local"
        self.shipped.mkdir()
        self.local.mkdir()

    def write(self, folder, name, text):
        (folder / name).write_text(text, encoding="utf-8")

    def load(self):
        return rules.load([("shipped", self.shipped), ("local", self.local)])

    def test_columns_and_identify(self):
        self.write(self.shipped, "a.toml", SEGMENTS)
        p = self.load()
        self.assertEqual(p.refused, [])
        r = p.rule("example-segments")
        self.assertEqual(r.field("  kromosom "), "chrom")        # folded
        self.assertEqual(r.field("﻿Chr"), "chrom")
        self.assertIsNone(r.field("Notes"))
        self.assertEqual(r.fields, ["match", "chrom", "start", "end", "cM"])
        ms = p.identify(headers=["Chr", "Start", "End", "cM", "Notes"])
        self.assertIs(rules.best_of(ms), r)
        self.assertEqual(ms[0].score, 0.8)
        self.assertEqual(rules.best_of(p.identify(headers=["Chr", "Start"])), None)
        self.assertEqual(p.identify(headers=["Chr", "Start"])[0].missing, ("end", "cM"))
        self.assertIs(rules.best_of(p.identify(lines=["﻿0 HEAD", "1 GEDC"])), p.rule("example-tree"))
        self.assertEqual(p.record()["packs"], [{"id": "formats-example", "version": 1,
                                                "layer": "shipped", "file": "a.toml"}])
        with self.assertRaises(KeyError):
            p.rule("nothing")

    def test_local_layer_replaces_by_id(self):
        self.write(self.shipped, "a.toml", SEGMENTS)
        self.write(self.local, "mine.toml", pack(SEGMENTS, **{'version = 1': 'version = 2',
                   'end = ["End", "Slut"]': 'end = ["End", "Slut", "Slutplats"]'}))
        p = self.load()
        self.assertEqual([(x.id, x.version, x.layer) for x in p.packs], [("formats-example", 2, "local")])
        self.assertEqual(p.rule("example-segments").field("Slutplats"), "end")

    def test_failing_local_pack_leaves_shipped_one(self):
        self.write(self.shipped, "a.toml", SEGMENTS)
        self.write(self.local, "bad.toml", pack(SEGMENTS, **{'version = 1': 'version = 2',
                   'end = ["End", "Slut"]': 'end = ["End"]'}))
        p = self.load()
        self.assertEqual([(x.id, x.version) for x in p.packs], [("formats-example", 1)])
        [(path, layer, why)] = p.refused
        self.assertEqual((path.name, layer), ("bad.toml", "local"))
        self.assertIn("example-segments example 2 is identified as nothing (it lacks end)", why)

    def test_pack_that_breaks_another_is_refused(self):
        self.write(self.shipped, "a.toml", SEGMENTS)
        # a second format that reads the same headers just as well: example 1 now ties
        other = pack(SEGMENTS, **{'id = "formats-example"': 'id = "formats-other"',
                                  'id = "example-segments"': 'id = "other-segments"',
                                  'id = "example-tree"': 'id = "other-tree"',
                                  'lines = [': 'lines = ["^0 TRLR", '})
        self.write(self.local, "other.toml", other)
        p = self.load()
        self.assertEqual([x.id for x in p.packs], ["formats-example"])
        self.assertIn("example-segments example 1 is identified as nothing", p.refused[0][2])

    def test_rule_id_clash(self):
        self.write(self.shipped, "a.toml", SEGMENTS)
        self.write(self.shipped, "b.toml", pack(SEGMENTS, **{'id = "formats-example"': 'id = "formats-b"'}))
        p = self.load()
        self.assertIn("rule ids already in use: example-segments (in formats-example)", p.refused[0][2])

    def test_schema(self):
        cases = {
            "unknown keys colums": {'[rule.columns]': '[rule.colums]'},
            "requires week/2099-W01 or later": {'week/2026-W52': 'week/2099-W01'},
            'write it as ">= week/YYYY-Www"': {'">= week/2026-W52"': '"2026"'},
            "kind 'citations'": {'kind = "format"': 'kind = "citations"'},
            "data_kind 'segments'": {'"segment list"': '"segments"'},
            "required fields not in columns: cM": {'cM = ["cM", "Centimorgan"]': 'cm = ["cM", "Centimorgan"]'},
            "header 'chr' is both chrom and start": {'start = ["Start", "Startplats"]': 'start = ["Start", "chr"]'},
            "give either columns": {"lines = ['^0 HEAD": "columns = { x = ['X'] }\nlines = ['^0 HEAD"},
            "give at least one example": {
                'examples = [{ lines = ["0 HEAD", "1 SOUR Example", "1 GEDC", "2 VERS 5.5.1"] }]': 'examples = []'},
            "version must be a whole number": {'version = 1': 'version = "1"'},
            "not readable as TOML": {'[pack]': '[pack'},
        }
        for i, (msg, swap) in enumerate(cases.items()):
            with self.subTest(msg):
                f = self.shipped / f"{i}.toml"
                self.write(self.shipped, f.name, pack(SEGMENTS, **swap))
                with self.assertRaises(rules.PackError) as e:
                    rules.read(f)
                self.assertIn(msg, str(e.exception))

    def test_no_folder(self):
        p = rules.load([("shipped", self.d / "absent"), ("local", None)])
        self.assertEqual((p.packs, p.refused), ([], []))



class Shipped(unittest.TestCase):
    """The packs in the repository's rules/: each loads, and every example
    identifies as its own rule with all of them in use (the self-test)."""

    def test_self_test(self):
        p = rules.load([("shipped", rules.SHIPPED)])
        self.assertEqual(p.refused, [])
        self.assertTrue(p.packs)
        self.assertEqual(rules.self_test(p.packs), [])
