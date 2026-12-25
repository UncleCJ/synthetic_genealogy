"""Source links pinned to a version (sg/common/version.py)."""
import unittest
from pathlib import Path

from sg.common import version
from sg.views import viewkit

SHA = "0123456789abcdef0123456789abcdef01234567"
PINNED = version.Version(SHA, "main", None, False, True)
DIRTY = version.Version(SHA, "topic", None, True, True)
UNPUSHED = version.Version(SHA, "topic", None, False, False)
BASE = version.REPO + "/blob/"


class SourceLinks(unittest.TestCase):
    def test_pinned_or_main(self):
        self.assertEqual(version.source_url("README.md", PINNED), f"{BASE}{SHA}/README.md")
        self.assertEqual(version.source_url("README.md", DIRTY), f"{BASE}{SHA}/README.md")
        self.assertEqual(version.source_url("README.md", UNPUSHED), f"{BASE}main/README.md")
        self.assertEqual(version.source_url("sg/common", PINNED), f"{version.REPO}/tree/{SHA}/sg/common")

    def test_man_pages_and_anchors(self):
        self.assertEqual(version.source_url("pipeline(1)", PINNED), f"{BASE}{SHA}/docs/man/pipeline.1.md")
        self.assertTrue(version.source_url("docs/design/assertions.md#epistemic-kind", PINNED).endswith("#epistemic-kind"))
        self.assertIsNone(version.man_url("no_such_tool"))

    def test_symbols_by_line(self):
        url = version.source_url("sg/common/version.py:Version.label", PINNED)
        line = int(url.rsplit("#L", 1)[1])
        src = (version.ROOT / "sg/common/version.py").read_text(encoding="utf-8").splitlines()
        self.assertIn("def label", src[line - 1])
        self.assertIn("REPO =", src[int(version.source_url("sg/common/version.py:REPO", PINNED).rsplit("#L", 1)[1]) - 1])

    def test_a_wrong_target_fails(self):
        for t in ("no/such.md", "README.md#no-such-heading", "sg/cli.py:no_such", "nosuch(1)",
                  "sg/common/version.py:Version.nope"):
            with self.assertRaises(LookupError, msg=t):
                version.source_url(t, PINNED)

    def test_slugs(self):
        self.assertEqual(version._slug("The public build's rule"), "the-public-builds-rule")
        self.assertEqual(version._slug("1. One coherent codebase"), "1-one-coherent-codebase")
        self.assertEqual(version._slug("Setup and shared helpers (`sg/common`)"),
                         "setup-and-shared-helpers-sgcommon")
        self.assertEqual(version._slug("Åker och äng"), "åker-och-äng")

    def test_views_link_their_writer(self):
        nav = viewkit.nav("geography.html")
        self.assertIn('class="src"', nav)
        self.assertIn("sg/views/geoview.py", nav)
        self.assertNotIn('class="src"', viewkit.nav("outputs.html"))


if __name__ == "__main__":
    unittest.main()


class ArchiveStamp(unittest.TestCase):
    """A download's commit, which `git archive` writes into the zip."""

    def stamp(self, text):
        import tempfile
        d = Path(tempfile.mkdtemp())
        (d / version.STAMP).write_text(text, encoding="utf-8")
        return d

    def test_a_filled_stamp_is_the_version(self):
        sha = "0" * 39 + "a"
        v = version._archived(self.stamp(f"commit: {sha}\nrefs: HEAD -> main\ndate: 2026-12-26T00:00:00+01:00\n"))
        self.assertEqual((v.commit, v.branch, v.tag, v.dirty, v.pushed), (sha, "main", None, False, True))
        self.assertEqual((v.label, v.pinned, v.ref), (sha[:7], True, sha))

    def test_a_tag_among_the_refs(self):
        sha = "1" * 40
        v = version._archived(self.stamp(f"commit: {sha}\nrefs: tag: week/2026-W52, main\n"))
        self.assertEqual((v.tag, v.branch, v.label), ("week/2026-W52", "main", "week/2026-W52"))

    def test_a_checkout_keeps_the_placeholders(self):
        self.assertIsNone(version._archived(self.stamp("commit: $Format:%H$\nrefs: $Format:%D$\n")))
        self.assertIsNone(version._archived(Path("/nonexistent-folder-for-this-test")))

    def test_this_repository_ships_the_stamp_unfilled(self):
        """The file is in the repository with its placeholders, and
        .gitattributes marks it export-subst, or no zip is ever stamped."""
        self.assertIn("$Format:%H$", (version.ROOT / version.STAMP).read_text(encoding="utf-8"))
        self.assertIn(f"{version.STAMP} export-subst",
                      (version.ROOT / ".gitattributes").read_text(encoding="utf-8"))
