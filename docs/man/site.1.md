# SITE(1)

## NAME

sg site — a build of the views for an audience, as a folder

## SYNOPSIS

    sg site --to DIR [--for contributor] [--archive [--cited]] [--input]

## DESCRIPTION

Writes the views, reports and tables for one audience into *DIR*, with
`serve.py`, its launchers (`view.cmd`, `view.sh`) and a README: the same
folder `sg backup snapshot` zips. Serve it with `python3 serve.py --dir
DIR` or any static server (data.md). Files are hard-linked where the disk
allows, so a build beside the data costs little space. *DIR* is emptied
first if it holds an earlier build; a folder that does not is refused, as
is one inside the data folder (other than `snapshots/`).

The audiences and their rules are declared in `sg/site.py` (decisions.md,
"audience"):

- **me**: everything; the maintainer's build is `data/output` itself,
  served by serve(1), so this is rarely needed.
- **contributor** (default): the licence rule: a volume within 110 years
  of its last year keeps only its catalogue, and the text read from its
  pages is left out of the reading tables and the family page (backup(1)
  has the detail).
- **public**: not built yet. The living and DNA rules are not tagged in
  the views, so `--for public` says so and stops.

An output table of read text (`*_read.tsv`) not declared in
`site.READ_TABLES` stops a contributor build: the licence rule could not
filter it.

## OPTIONS

`--to DIR` — the folder to write (required).

`--for AUDIENCE` — `contributor` (default), `me` or `public`.

`--archive` — add the family's cited shelf volumes as `archive/`;
`--cited` only their cited images (backup(1)).

`--input` — add the downloads in `input/`.

## SEE ALSO

backup(1), serve(1), shelf(1); data.md, "Audiences and the shared store".
