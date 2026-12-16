"""Source links pinned to a version (sg/common/version.py)."""
import unittest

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
