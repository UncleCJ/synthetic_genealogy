# TABLE(1)

## NAME

experiments/register_ocr/table.py — printed register pages on the shelf as tables, row by row (sketch)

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

Columns and rows land mostly right; the readings are the weak part
(TrOCR misreads digits, so "124 22/3" for 24 22/3), and a volume whose
pages are few or whose headers are misread gets a poor template. The
birth date and birthplace share a column where they start close
together.

## FILES

- `<volume>/table.tsv` on the shelf: image, row, y (the name line's top,
  page fraction), then one column per template column headed
  `c<n>:<label>` (label empty when neither a header nor the content names
  it). Public records only.

## SEE ALSO

rows(1), shelf(1), htr.py (the TrOCR pass over the shelf)
