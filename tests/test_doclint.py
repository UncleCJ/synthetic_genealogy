"""Docs kept to their shape: status words, dates, budgets and links (synthetic docs)."""

import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sg import doclint  # noqa: E402


class Checks(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        (self.root / "docs").mkdir()
        (self.root / "docs" / "views.md").write_text("# Views\n")

    def tearDown(self):
        self.tmp.cleanup()

    def check(self, path, text):
        return doclint.problems(path, text, self.root)

    def test_status_words_only_in_the_roadmap_and_designs(self):
        text = "The parser is not built yet.\n"
        self.assertEqual(len(self.check("docs/records.md", text)), 1)
        self.assertEqual(self.check("docs/roadmap.md", text), [])
        self.assertEqual(self.check("docs/design/parser.md", text), [])

    def test_dates_only_where_they_belong(self):
        text = "Checked on 2026-11-12 against one tree.\n"
        self.assertEqual(len(self.check("docs/genetics.md", text)), 1)
        for ok in ("CHANGELOG.md", "docs/decisions.md", "docs/glossary.md"):
            self.assertEqual(self.check(ok, text), [], ok)

    def test_code_is_not_prose(self):
        text = "Name it `Anna 2026-11-10 segments.csv`.\n\n```\n- 2026-11-09 a sketch\n```\n    date = \"2026-11-14\"\n"
        self.assertEqual(self.check("docs/man/x.1.md", text), [])

    def test_links_resolve_relative_to_the_doc(self):
        text = "[views](views.md#the-model) [web](https://example.org) [gone](gone.md)\n"
        found = self.check("docs/records.md", text)
        self.assertEqual(len(found), 1)
        self.assertIn("gone.md", found[0])

    def test_budget(self):
        found = self.check("CLAUDE.md", "line\n" * (doclint.BUDGETS["CLAUDE.md"] + 1))
        self.assertEqual(len(found), 1)
        self.assertIn("budget", found[0])


if __name__ == "__main__":
    unittest.main()
