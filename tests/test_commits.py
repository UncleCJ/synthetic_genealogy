"""Commit-message form and the changelog read from trailers (synthetic messages)."""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sg.commits import Commit, changelog, problems, values  # noqa: E402

GOOD = """Places: parish namesakes kept apart by the county beside them

Two parishes share a name; the county written beside it decides.

Work: feature
Changelog: Parish namesakes are told apart by their county
Co-Authored-By: Anna Example <anna@example.org>
"""


class Form(unittest.TestCase):
    def test_a_well_formed_message_passes(self):
        self.assertEqual(problems(GOOD), [])

    def test_trailers_are_read_by_git(self):
        self.assertEqual(values(GOOD, "Work"), ["feature"])
        self.assertEqual(values(GOOD, "changelog"),
                         ["Parish namesakes are told apart by their county"])

    def test_subject(self):
        self.assertIn("subject is 73 characters, over 72", problems("x" * 73 + "\n\nWork: tend\n"))
        self.assertIn("subject ends with a period", problems("Fixed it.\n\nWork: tend\n"))
        self.assertIn("no blank line after the subject", problems("Subject\nbody\n\nWork: tend\n"))

    def test_body_width_spares_urls(self):
        url = "Subject\n\nSee https://example.org/" + "a" * 80 + "\n\nWork: tend\n"
        wide = "Subject\n\n" + "word " * 20 + "\n\nWork: tend\n"
        self.assertEqual(problems(url), [])
        self.assertEqual(problems(wide), ["line 3 is over 72 characters"])

    def test_work_trailer_is_required_and_closed(self):
        self.assertEqual(problems("Subject\n\nBody.\n"),
                         ["needs one Work: trailer (feature, explore, sources, research, tend), has 0"])
        self.assertEqual(problems("Subject\n\nWork: build\n"),
                         ["Work: build is not a kind of work (feature, explore, sources, research, tend)"])

    def test_one_changelog_at_most(self):
        two = "Subject\n\nWork: feature\nChangelog: one\nChangelog: two\n"
        self.assertEqual(problems(two), ["has 2 Changelog: trailers, at most one"])

    def test_folds_are_skipped(self):
        self.assertEqual(problems("fixup! Places: parish namesakes kept apart\n"), [])

    def test_tainted_words(self):
        msg = "Subject\n\nAs Erik Example found.\n\nWork: explore\n"
        self.assertEqual(problems(msg, {"erik example"}),
                         ["line 3 names a private person or kit (taint(1))"])


class Changelog(unittest.TestCase):
    def test_by_week_only_commits_with_the_trailer(self):
        found = [
            Commit("a", "2026-W50", GOOD),
            Commit("b", "2026-W50", "Tidy\n\nWork: tend\n"),
            Commit("c", "2026-W51", "Views: a map\n\nWork: feature\nChangelog: A map\n"),
        ]
        self.assertEqual(changelog(found),
                         "## 2026-W50\n\n- Parish namesakes are told apart by their county"
                         "\n\n## 2026-W51\n\n- A map")


if __name__ == "__main__":
    unittest.main()
