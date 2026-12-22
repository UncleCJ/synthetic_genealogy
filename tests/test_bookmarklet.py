"""sg bookmarklet: the core and rules as one javascript: address."""
import html
import unittest
from urllib.parse import unquote

from sg import bookmarklet as bm


class BookmarkletTest(unittest.TestCase):
    def test_default_loads_core_rule_and_session(self):
        rules, use = bm.parse([])
        self.assertEqual((rules, use), ([bm.DEFAULT_RULE], "myheritage"))
        url = bm.address(bm.source(rules, use))
        self.assertTrue(url.startswith("javascript:"))
        script = unquote(url[len("javascript:"):])
        core, rule = (p.read_text(encoding="utf-8").rstrip() for p in (bm.CORE, bm.DEFAULT_RULE))
        self.assertLess(script.index(core), script.index(rule))
        self.assertIn('window.notes = pageNotes.use("myheritage");', script)
        self.assertIn("if (typeof window.notes?.here === 'function')", script)   # a second click keeps it
        self.assertTrue(script.endswith("void 0;\n"))

    def test_encoded_as_encode_uri_component(self):
        url = bm.address("a = 'x' + \"y\"; // å % #\n")
        self.assertEqual(url, "javascript:a%20%3D%20'x'%20%2B%20%22y%22%3B%20%2F%2F%20%C3%A5%20%25%20%23%0A")

    def test_page_holds_a_bookmark_that_asks(self):
        page = bm.page()
        self.assertNotIn("{{address}}", page)
        link = html.unescape(page.split('class="bookmark" href="')[1].split('"')[0])
        self.assertTrue(link.startswith("javascript:"))
        script = unquote(link[len("javascript:"):])
        self.assertTrue(script.endswith('pageNotes.use("myheritage").ask();\nvoid 0;\n'))
        self.assertNotIn("window.notes = pageNotes.use(\"myheritage\"); console", script)

    def test_other_rule_starts_no_session_unless_asked(self):
        self.assertEqual(bm.parse([str(bm.DEFAULT_RULE)])[1], None)
        self.assertEqual(bm.parse([str(bm.DEFAULT_RULE), "--use", "x"]), ([bm.DEFAULT_RULE], "x"))
        with self.assertRaises(SystemExit):
            bm.parse(["no-such-rule.js"])


if __name__ == "__main__":
    unittest.main()
