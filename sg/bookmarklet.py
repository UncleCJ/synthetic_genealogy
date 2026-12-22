"""A bookmarklet that loads Page Notes and its rules: one click instead of pasting.

    sg bookmarklet                         # the core, the MyHeritage rule, a session started
    sg bookmarklet RULE.js ... [--use ID]  # other rules; --use starts a session of rule ID
    sg bookmarklet | pbcopy                # then paste it as a new bookmark's address
    sg bookmarklet --page > FILE.html      # a page in Swedish to send someone, bookmark included

Prints one `javascript:` address: docs/page-notes.js, then each rule file,
then `window.notes = pageNotes.use(ID)`, percent-encoded as a browser's
encodeURIComponent would, line breaks kept (the files have // comments).
Clicking the bookmark on a page runs them there, as pasting into the
console would. Regenerate it when a file changes. bookmarklet(1).

--page is for someone without the repository or the console: an HTML page
with the MyHeritage bookmark to drag to the bookmarks bar, which asks for
a number of pages, reads them and saves the CSV (the rule's ask()).
"""
from __future__ import annotations

import html
import json
import sys
from collections.abc import Sequence
from pathlib import Path
from urllib.parse import quote

DOCS = Path(__file__).resolve().parents[1] / "docs"
CORE = DOCS / "page-notes.js"
DEFAULT_RULE = DOCS / "myheritage-js-extractor.js"
DEFAULT_USE = "myheritage"
PAGE = Path(__file__).with_name("bookmarklet.sv.html")
SAFE = "!'()*-._~"   # what encodeURIComponent leaves as it is, besides letters and digits


def source(rules: Sequence[Path], use: str | None, ask: bool = False) -> str:
    """The core and rules joined, a session started if asked, and no value left for the page.
    As page-notes-bookmarklet in the dotfiles repository makes it; with ask, the rule's dialogs
    run in a session of their own instead."""
    code = [path.read_text(encoding="utf-8").rstrip() for path in (CORE, *rules)]
    if use and ask:
        code.append(f"pageNotes.use({json.dumps(use)}).ask()")
    elif use:
        # A second click on the same page keeps the session, and so its unexported rows
        kept = "Page Notes: kept the session in notes; pageNotes.use(...) starts a new one"
        code.append(f"if (typeof window.notes?.here === 'function') console.log({json.dumps(kept)}); "
                    f"else {{ window.notes = pageNotes.use({json.dumps(use)}); "
                    f"console.log({json.dumps(f'Page Notes: {use} ready as notes')}) }}")
    code.append("void 0")   # a value would replace the page
    return ";\n".join(code) + ";\n"


def address(script: str) -> str:
    """The bookmark's address for a script."""
    return "javascript:" + quote(script, safe=SAFE)


def page() -> str:
    """The Swedish page to send someone, with the MyHeritage bookmark in it."""
    link = address(source([DEFAULT_RULE], DEFAULT_USE, ask=True))
    return PAGE.read_text(encoding="utf-8").replace("{{address}}", html.escape(link))


def parse(argv: Sequence[str]) -> tuple[list[Path], str | None]:
    """Rule files and the rule id to start, from the arguments."""
    args = list(argv)
    if {"-h", "--help"} & set(args):
        sys.exit(print(__doc__) or 0)
    use = DEFAULT_USE if not args else None
    if "--use" in args:
        i = args.index("--use")
        if i + 1 >= len(args):
            sys.exit("bookmarklet: --use needs a rule id (bookmarklet(1))")
        use = args[i + 1]
        del args[i:i + 2]
    rules = [Path(a) for a in args] or [DEFAULT_RULE]
    for path in rules:
        if not path.is_file():
            sys.exit(f"bookmarklet: no such rule file: {path} (bookmarklet(1))")
    return rules, use


def main(argv: Sequence[str] | None = None) -> None:
    args = sys.argv[1:] if argv is None else argv
    if list(args) == ["--page"]:
        print(page(), end="")
        return
    rules, use = parse(args)
    print(address(source(rules, use)))


if __name__ == "__main__":
    main()
