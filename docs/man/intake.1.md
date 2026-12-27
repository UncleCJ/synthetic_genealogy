# intake(1)

## NAME

sg intake — what is in a family's input/, and a draft of its accession register and family.toml

## SYNOPSIS

    sg intake DATA_DIR
    sg intake DATA_DIR --write

## DESCRIPTION

Reads every file under *DATA_DIR*`/input/`, works out what each one is by
its content and drafts the wiring, in steps:

1. **Unpack:** zips are opened, nested ones too (to depth 3), with each
   file's origin kept (`input/export.zip / tree/family.ged`). Hidden
   files and `__MACOSX/` are left out; a `.gz` is read as the file it
   holds, unless damaged; a member whose path leaves the
   folder, or one larger than 200 MB, stops the run.
2. **Sniff:** encoding (UTF-8, with or without a BOM; UTF-16, Excel's
   "Unicode text"; else cp1252), delimiter (comma, semicolon or tab), an
   xlsx's first sheet, a GEDCOM's head; PDF and saved web pages are named
   but not read.
3. **Identify** through the format signatures of the rule packs in use,
   shipped and the family's own (rules(5)). A title line above the header
   is skipped: the header is the first of the first ten rows a rule
   identifies. Each file shows the rule and its score, or the nearest
   rule when none identifies it; such a file is also described (below).
   A raw DNA kit is known by its header line; its rows are not read, and
   nothing in it says whose it is.
4. **Versions:** identical files are found by content hash (the original
   is the one in `input/` itself with the shortest name). A file's date
   comes from its content (a GEDCOM head's `DATE`, a match list's latest
   match date), else its name (`2026-01-08`, `20260108`), else its own
   or its zip entry's time, which the draft marks to check. Per kit (an
   FTDNA kit from the file name, a MyHeritage kit from the match IDs,
   else the donor's name) and kind of data, the newest export is used and
   the one before it becomes `earlier`. A segment list over a panel is
   `partial`: MyHeritage's one-to-many download (no match ID column), or
   an FTDNA chromosome-browser file labelled after its date
   (`B000001_Chromosome_Browser_Results_20260108 - paternal - 3.csv`).
   Files whose names differ only by a page number at the end (`- 3`,
   ` 3`) are the pages of one panel. A match list at most half the size
   of another from the same day's download (the day in its name, else its
   file time), with nine in ten of its matches in it, is a `subset`, a
   filtered view such as FTDNA's paternal side, and is left out. An
   AutoCluster table (Genetic Affairs' zip from MyHeritage) goes with the
   kit whose files name the same donor as its own name does (`Anna Example
   AutoClusters - MH-AB1234 - March 05 2026.csv`), and every run is used.
   The table is enough: the web page that came with it is only read for
   the cM limits of the run, and the PDF not at all. A run whose matches
   have no MyHeritage IDs is not recognised.
5. **Draft:** `notes/accessions.toml` (one `[[segment_exports]]` per
   kit, with its match list and earlier export; one per panel, in a group
   of its own, its pages as a list of files; one `[[icw]]` per
   AutoCluster run, and one per panel whose label says it holds only the
   matches one person shares with, which makes it shared-match evidence
   as well as segments — start(1) asks before that entry is kept) and `family.toml` (a
   person per kit, the newest tree). A subject is a guess, named from the
   donor's name or the kit: the user says whose kit it is. A donor whose
   name one person in the tree has is linked to them (`mh`), and the tree
   starts from the first such donor, else from the first person in the
   file (`proband`): both are guesses, marked `TODO`. A file the
   readers can't read as it is (not UTF-8, not comma-separated, a header
   below a title, inside a zip) gets a readable copy in `cache/intake/`,
   which the draft names as `intake/<file>` (a file it reads as it is goes
   by its path in `input/`, subfolder included; a raw kit's copy is named
   after its zip too): UTF-8, comma-separated, and
   decimal commas with one or two decimals (Excel in a Swedish locale)
   as points. Raw kits are listed in a comment: `[raw_kits]` takes
   knowing whose each is, which start(1) asks.

Intake never changes `input/`. Without `--write` it writes nothing: it
prints what each file is, what `--write` would write, and the drafts.
An existing register or `family.toml` is never written over: the report
shows how the draft differs, to merge by hand.

## FILES NO FORMAT IDENTIFIES

The report ends with what each looks like, files of one form together: its
rows, column headers and the commonest values of each column, masked
(letters as `a`, digits as `9`: `Erik Example` is `aaaa aaaaaaa`). A text
that is no table shows its first lines, masked. PDFs, saved web pages and
binary files are named in the list above only.

A header is shown only when its row is surely one (no numbers in it, over
a column of numbers or dates), its letters don't also stand as a value in
the table and it holds no number of four digits or more (a kit's); from the first of two such on, as in a matrix of matches,
none is shown. A matrix naming people only above its columns still shows
their names, so read a description before sending it to anyone.

Where a table resembles a known format (more than half of its
required fields), the report says which, and which column may be which: `=` for a
header the rule knows, `?` for one that is only like it. A column whose
values don't fit the field (a chromosome, a position, cM) is not
suggested. A guess is never used in the drafts. To have the file read, add
its headers to a rule pack in *DATA_DIR*`/rules/` (rules(5)).

## OPTIONS

`--write` — write the readable copies, and each draft whose file is not
there yet.

## FILES

*DATA_DIR*`/input/` (read), *DATA_DIR*`/rules/` (the family's packs),
*DATA_DIR*`/cache/intake/` (readable copies: rebuilt by running intake
again), *DATA_DIR*`/notes/accessions.toml`, *DATA_DIR*`/family.toml`.

## EXAMPLES

`tests/test_intake.py` builds a data folder of mixed synthetic downloads
(`downloads()`): an FTDNA match list re-saved by Excel, MyHeritage
segments in UTF-16 with Swedish headers, zips in zips, an xlsx match
list, a duplicate and files no format reads.

## SEE ALSO

start(1), check(1), rules(5), `examples/accessions.example.toml`,
`examples/family.example.toml`, docs/data.md,
docs/design/distribution.md (section 4).
