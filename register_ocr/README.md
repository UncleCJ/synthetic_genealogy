# Register OCR

Riksarkivet's register pages read on this machine, with no cloud AI.
Two readers do it now, in two passes over the archive shelf (shelf(1)):
Apple Vision (on-device, macOS) finds the text lines and reads print
(`shelf.py ocr`); Riksarkivet's TrOCR model reads the handwriting on
Vision's lines (`shelf.py htr`, which runs `htr.py` in its venv). rows(1) and table(1) read their text.

It began as a proof of concept, "are they there?" for a few pages of a
household examination: Tesseract for print, Vision for everything else,
numpy for the form's grid, on one Västergötland volume (pre-printed
Tullberg forms, 1890s). The tools below up to the table are from then.

- `fetch.py` (man page: `docs/man/fetch.1.md`): IIIF images or pixel regions, cached on disk, one per second.
  The image server is IIIF level 1 (pixel regions, `w,` sizes; no `pct:`)
  and refuses requests without the viewer as Referer. Riksarkivet's
  terms: see docs/records.md (the archive shelf); bulk use is a matter
  of capacity, so ask them first.
- `vision.swift`: text lines with boxes and three candidates
  (built on first use into `~/.cache/sg-vision`, named by a hash of
  the source; about 0.4 s per page, 50 s on a new build's first run).
- `find.py`: scans a few images for a name (fuzzy), with the year column
  as a squinted tie-breaker; prints each image's page number and farm.
- `grid.py`, `extract.py`: frame rules, 30 evenly spaced rows, the year
  column; which rows are filled; name and year crops for review.

What worked on that volume:

| Task | Reader | Result |
|---|---|---|
| Printed page number and farm heading, top strip only (26 KB) | Vision | 9 of 12 images; page = image − 16 throughout, gaps interpolated |
| Farm index ("Register", front of volume) | Vision | page numbers 19 of 30 exact; farm names rough, need fuzzy match against the parish's farms |
| Filled rows | ink in the grid | 10 of 10, no false rows |
| Names in a household | Vision + fuzzy | 5 of 5 found, the right row first |
| Two-digit birth years | Vision | about 6 of 10; Tesseract none |

The year reader is the weak part: Vision merges year and birthplace into
one line and reads digits as letters. Crops of the year cell are the
fallback, for a person to read.

## Riksarkivet's handwriting model (TrOCR)

Vision finds lines and reads print, page numbers and header years, but
rarely names in older hands. Riksarkivet's open model
`Riksarkivet/trocr-base-handwritten-hist-swe-2` (Hugging Face, runs
locally, about 25 s a page on Apple MPS) reads them. Set up once, in a
venv of its own (torch is large; the `htr` group in `pyproject.toml`), on
top of the project's dependencies so the shelf tools and `sg` import there too:

```bash
uv venv ~/.cache/sg-htr-venv
uv pip install -p ~/.cache/sg-htr-venv -r pyproject.toml --group htr
```

After the first download, run with `HF_HUB_OFFLINE=1`.

- `htr.py ROOT [--follow] [--only TEXT] [--cited]`: the shelf's second
  pass, TrOCR on Vision's line boxes; usually run as `shelf.py htr`
  (`docs/man/shelf.1.md`).
- `cells.py IMG OUT [--vision TSV] [--cols name,in,out]`: one reader for
  ruled forms. Printed headers in the page's Vision lines name the columns
  (name, moved in, moved out, born, died, age; loosely, Vision misreads
  print too), the form's rules (`grid.py`) give their edges; without
  headers, the widest gap on the left page is the name column and the
  next the age. Rows are text lines from the ink profile of the name
  column, tall bands split at ink valleys; each cell read with TrOCR.
  Output: name-cell box, then `column=text` per column.

On six cited pages with printed migration headers (2026-11-17), the row
picked by name and birth date (the birth cell against the tree's): the
cited person's row on 5 of 6, on household-examination forms
(1880s–90s) and församlingsböcker (1920s) alike. In the församlingsbok
the name column has no printed header: it is placed left of the birth
column, or, with neither header read, at a fixed offset from the
moved-in column (the same on every form seen); headers a page lacks come
from the volume's median. The miss: the tree's birth was not at hand and
a longer namesake in the row below scored higher. Migration cells read
as parish, year and date, rough but legible ("V. Tolstad 1873", "Sct Per
9. 1/2", "Wadstena 25 8/5", "Sofia 29", "fol. 28"); the person's own
cells were often empty (no move in that book), the neighbours' rows full
of moves.

On 12 known death-book entries (ruled print forms, 1850s–1890s, seven
parishes): Vision alone found no names; TrOCR on Vision's boxes (as `htr.py`) found 5–6; `cells.py` found
9 of 12 names (score ≥ 0.8), with the age on the same row for 6. Free-form
ledgers without columns fail. Match on name and age together: a namesake
on the same page once scored higher. The scoring and tree-matching
scripts hold names and stay private (`data/cache/death_pass/`).

`rows.py` (man page: `docs/man/rows.1.md`) reads the cited people's
rows from these line files without touching the images: columns from the
printed headers, each person's rows by name and birth (everyone cited on
a page placed at once, all rows a person wins), moves and remarks
(lyte, frejd, notes; flagged words such as sinnessjuk, dömd, fattighjon).
It replaces the private migration review, which read only the pages
`cells.py` had cut into cells. First run (2026-11-23): 2,195 of 2,917
citations on pages with line files placed at score ≥ 0.9, about 17 of 20
right in a sample; flagged words held up (sinnessjuk, a discharge from a mental hospital, a
conviction, a fattighjon, a foundling), column names less so (nearest
header). Households (same day): the clerk's titles before the names
give the person's role (2,195 rows: 1,399 heads, 268 sons, 241
daughters, 219 wives, 27 drängar, 17 pigor); size is rough (965 rows
come out alone, a lost title cuts the household short) and elders in
the household are rare in what the OCR reads (3 named).

Which reader for what: Vision on every held page (cheap: the line boxes,
page numbers, headings, farm index, year headers, typed pages); TrOCR on
every handwritten page the shelf holds full size, on Vision's boxes
(slower, but reads names: 2,304 rows found against Vision's 618 alone,
docs/roadmap.md); `cells.py` where a ruled form must be cut into cells.
