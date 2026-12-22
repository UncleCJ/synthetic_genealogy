# bookmarklet(1)

## NAME

sg bookmarklet — the Page Notes core and its rules as one bookmark

## SYNOPSIS

    sg bookmarklet
    sg bookmarklet RULE.js ... [--use ID]
    sg bookmarklet --page > FILE.html

## DESCRIPTION

Prints a `javascript:` address that runs, in the page it is clicked on,
`docs/page-notes.js` (the Page Notes core), then each *RULE.js*, then
`window.notes = pageNotes.use(ID)`: what pasting the files into the
console and starting a session would do, in one click. Without arguments
the rule is the MyHeritage card reader (`docs/myheritage-js-extractor.js`)
and the session is `myheritage` (myheritage-js-extractor.md).

To use it, copy the address (`sg bookmarklet | pbcopy`), add a bookmark
in the browser and paste it as the bookmark's address. The files are in
the bookmark, not fetched: make it again when one of them changes.

The script is percent-encoded as `encodeURIComponent` does, line breaks
kept, and ends in `void 0` so that the click does not replace the page.

## OPTIONS

*RULE.js* — rule files to load after the core, in order, instead of the
MyHeritage rule. With rule files, no session is started unless asked.

`--page` — print an HTML page in Swedish instead, to send to someone
without the repository: how to add the bookmark by dragging it, use it
and send the file on. Its bookmark needs no console: it runs the
MyHeritage rule's `ask()`, which asks for a number of pages (at most 10),
reads them and saves the CSV. The page holds the script as it was when
made. Its text is `sg/bookmarklet.sv.html`.

`--use ID` — start a session of the rule *ID* as `notes`.

## SEE ALSO

docs/myheritage-js-extractor.md, docs/source-terms.md, intake(1).
