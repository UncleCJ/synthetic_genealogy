# TABLE(1)

## NAME

register_ocr/table.py — printed register pages on the shelf as tables, row by row (sketch)

## SYNOPSIS

    python3 table.py [ROOT] [--series "A II a"] [--volume ID]

## DESCRIPTION

A sketch, unvalidated. For every volume of the series (default `A II a`,
the printed församlingsböcker) on the shelf (ROOT, default
`<data_dir>/archive`; shelf(1)), it turns each page's line files into a
table: every person a row, every column a cell. Text only, like rows(1):
TrOCR's text where it read a box, Vision's otherwise; no image, no model.

- **Columns.** Writers start each entry at the left edge of its cell, so
  across a volume's pages the left edges of the text lines pile up at
  the column starts; each pile is a column of the volume's template. A
  printed header (rows(1)'s list) over a column names it; an unnamed
  column whose cells are mostly numbers is `date`. The name column is
  the one headed so, else the leftmost holding words.
- **Rows.** A line of four letters or more in the name column starts a
  row (two boxes on one height are one name); every other line goes to
  the row whose name line is nearest in height.
- **Cells.** A line goes to the column its left edge falls in; a cell's
  lines are joined top to bottom with " / ".
- **Birth.** The birth column is the one whose cells most often read as
  a date before the volume's first year (moves in and out fall within
  its years), a column headed born first, in a fifth of the rows at
  least. Its cell is parsed as A II a writes it, 'yy d/m Place': the
  century the latest not after the volume's last year (120 years at
  most before it), a year of three or four digits outside 1500-1999 read
  by its last two (TrOCR's "1018" for 1918), a year alone where the
  slash is lost ("35 15"); the place the words after the date, or the
  next column's when nothing follows it. Taking the date from the
  columns beside the birth column was tried and dropped (mostly move
  dates).
- **Birthplace.** The place read as a parish (or town) through the
  gazetteer (`Gazetteer.written_parish`), as a register of the volume's
  own parish (its archive) writes it: "ibm" or "d:o" for that parish;
  the gazetteer's reading of a place string, a stray letter after the
  name dropped ("Linderås v"); a parish or town before a farm, and a
  farm only in the home parish; a lone name with namesakes, the one in
  the home parish's county ("Tuna"); the home parish's name misread
  ("Öderhög"), then one of the gazetteer's own parishes misread
  ("Lindenås", same first letter, one alone close). Words of the form
  ("förs.", "Summa") name none.

Columns and rows land mostly right; the readings are the weak part
(TrOCR misreads digits, so "124 22/3" for 24 22/3), and a volume whose
pages are few or whose headers are misread gets a poor template. On the
maintainer's shelf (2026-11-29) 8 638 of 21 718 rows have a birth; on the 814 rows
the citation check found with a full birth in the tree, 526 have one
parsed: 281 the tree's date, 179 its year only (mostly a misread day),
66 another year. Of 4 734 places read, 2 042 are parishes or towns
(the rest mostly misread); on the rows the check found where both the
row and the tree give a parish, 82 agree and 7 differ.

## FILES

- `<volume>/table.tsv` on the shelf: image, row, y (the name line's top,
  page fraction), born (`yyyy-mm-dd`, or `yyyy`), born_place (as read),
  born_parish (the gazetteer's parish or town, empty when none), then one column per template column headed `c<n>:<label>` (label empty
  when neither a header nor the content names it; the birth column's is
  `born`). Public records only.

## SEE ALSO

rows(1), shelf(1), gazetteer(1), `shelf.py htr` (the TrOCR pass over the shelf)
