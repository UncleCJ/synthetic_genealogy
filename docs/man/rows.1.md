# ROWS(1)

## NAME

experiments/register_ocr/rows.py — the cited people's rows on the archive shelf: moves and remarks (sketch)

## SYNOPSIS

    python3 rows.py [ROOT] [--person MH:ID]

## DESCRIPTION

A sketch, unvalidated. For every citation in the family's `output/volume_refs.csv`
whose page has line files on the shelf (ROOT, default `<data_dir>/archive`,
shared between families; shelf(1)), it finds the person's row and reads what stands in it, from the
text the shelf already holds: Vision's `ocr/<image>.vision.tsv`, TrOCR's
`.trocr.tsv` on the same boxes (preferred where present), and `cells.py`'s
`.cols.tsv` for the moved-in and moved-out cells where `read_pages` ran. It
reads no image and needs no model.

- **Columns.** Printed headers in the top quarter of the page name them:
  name, born, moved in, moved out, died, marriage, occupation, and the
  remark columns lyte, frejd, notes (anteckningar, anmärkningar), reading,
  communion (nattvard, bevistat husförhör), vaccination, military and
  guardian. A kind the page lacks comes from the volume's other pages
  where it stands on three or more. Each line goes to the nearest header
  by x: rough, so a remark can carry the wrong column name.
- **Rows.** Everyone cited on a page is placed at once. Each line in the
  name column goes to the cited person it fits best: the name fuzzily
  (each token's closest reading, a given name required) plus the birth
  read on the same height. Names are compared spelling-blind (w/v, c/k,
  ph/f, doubled letters), another form of the same given name (Pehr for
  Petrus, Stina for Kristina) counts 0.9, an abbreviation or a word
  broken at the line's end ('Joh.', 'Anders¬') 0.85; a given name never
  reads as a patronymic (Anders is not Andersson) nor a patronymic as the
  father's name alone. Given names without the surname (a child) count
  with the birth read; the birth adds only to a name read at 0.55 or
  more, or to one given name read closely with the birth's year and day. A person keeps every line won at score 0.9 or
  more, so someone who left and came back has all their rows; otherwise
  their best line, marked unsure in `rows.tsv`. A row runs from halfway up
  to the previous name (a note starts at the top of the ruled cell, above
  the name) down to the next name line.
- **Moves.** Moved in/out text is parsed into year and parish (the
  gazetteer, abbreviations expanded) and checked against the parishes the
  tree cites the person in: known, new, within the book, abroad (America),
  unread, empty.
- **Remarks.** Any line in a remark column, and any line anywhere with a
  flagged word (sinnessjuk, svagsint, blind, dövstum, hospital, sjukhus,
  utskriven, intagen, fattighjon, inhyses, oäkta, hittebarn, dömd,
  fängelse, stöld, obefintlig, omyndig, …; fuzzy, so TrOCR's "vinnesjuk"
  counts). Lines in the name column count only when flagged; printed
  header text read into a row is dropped.

- **Citation check.** Each citation in a shelf volume gets one verdict:
  does the page's text agree with it? `row found` (the person's line at
  0.9 or more), `farm read` (the cited farm's first word, fuzzily,
  anywhere on the page, but not the person), `unsure` (a name line below
  0.9: often a namesake, such as a daughter of the same name), `not read`
  (neither), `no text` (images not on the shelf or not OCR'd yet). A
  MyHeritage page no Riksarkivet label names is guessed (shelf(1),
  phase 3: three images on a line through the nearest labels); the
  person is looked for on each and the verdict, prefixed "page not
  labelled, guessed N-M", is the best one. In a volume labelled one page
  an image (each opening numbered once) a page past the last label is
  read as MyHeritage counting sides: the halved page, eight images below
  it and four above, prefixed "counted by sides? p. N". The same window
  is a second look at a labelled page in such a volume whose own image
  left the person `unsure` (column `direct`, the verdict on the cited
  image alone); it replaces the verdict only when it finds the row. Without a guess: `no page
  labels` (the volume has none), `past the last label` (MyHeritage
  numbers the book differently, or cites another volume), `before the
  first label`, `no page label`.

- **Household.** The clerk's title before each name (S., D., H./Hr,
  Dr., Pig., Inh., Fosterb., Undant., Enk., Fadern, Svärmor, d:o for
  ditto; a stray token before it skipped, a title boxed apart just left
  of the name read too) gives the person's place. A name line without a
  member title starts a household, and so does a widow followed by her
  children; a gap of a tenth of the page ends one. Reported: the role,
  the size (rough: a title the OCR lost splits a household, a name over
  two lines counts twice), servants, lodgers, and the elders in it
  (father, mother, in-laws, undantag, widows; named, not the person).
  "Dr." is dräng in most hands, dotter in some: the Family view decides
  by the person's sex.

## FILES

In the family's data folder (`data/` by default):


- `output/moves_read.tsv`: mh_id, dir, year, place, text, volume,
  page, verdict (rows at score ≥ 0.9).
- `output/remarks_read.tsv`: mh_id, column, flag, text, alt (Vision's
  reading), volume, page, image (rows at score ≥ 0.9).
- `output/households_read.tsv`: mh_id, role, size, servants,
  lodgers, elders ("role: text | …"), volume, years, page, name_read
  (rows at score ≥ 0.9).
- `output/citations_read.tsv`: mh_id, volume, page, cited (image or
  page), image, verdict, score, name_read, farm, farm_read: every
  citation in a shelf volume.
- `output/review/citations.tsv`: a review queue for serve(1)'s
  `/review/` page: every citation whose name line was read (row found or
  unsure; group "row found, by sides" and so on for the second looks and
  guesses), with the tree's label and birth, the line read, its image and
  box. Key: mh_id, volume id, cited page or image.
- `cache/rows/rows.tsv`: every citation tried, with score, the name
  as read, the headers found, moves and remarks, for checking the pass.

The Family view shows the files as hints: each reference's verdict under
it, households and remarks under a person's references, service, lodging, undantag and elders in
the household among the life events
(familyview.py's `shelf_hints`): read from the pages, never stored.

## OPTIONS

`--person MH:ID` prints that person's citation verdicts and rows (moves and remarks) and
writes nothing.

## ENVIRONMENT

`FAMILY_CONFIG` — another family's `family.toml`: its citations are read
and its output written, from the shared shelf, e.g.
`FAMILY_CONFIG=data-example/family.toml python3 rows.py`.

## SEE ALSO

shelf(1), `experiments/register_ocr/README.md` (cells.py, htr.py),
docs/records.md (the Family view).
