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

The audiences are declared in `sg/site.py`, their rules under RULES below:

- **me**: everything; the maintainer's build is `data/output` itself,
  served by serve(1), so this is rarely needed.
- **contributor** (default): the licence rule: a volume within 110 years
  of its last year keeps only its catalogue, and the text read from its
  pages is left out of the reading tables and the family page (backup(1)
  has the detail).
- **public**: the home, family, geography and archives pages with the
  public rule applied to their data (RULES; `sg/public.py`): nothing dated within 110 years, people born
  before it open, their siblings and the proband's chain as placeholders,
  no DNA, no other trees, edit notes or work list. Geography keeps the
  open people's points; Archives their citations dated by the event and
  the volume's span up to the cutoff, each field as its public kind says
  (`archivesview.FIELDS`: a later year in a source's name blanks it, a
  later death reads "† after"), without notes or errata. `maps/` holds the map layers and old-map thumbnails
  dated by the cutoff, each scan linked at Riksarkivet. The build is
  refused when the data still mentions a later year or a tainted word
  (taint(1)), and when its pages' source links could not show the code
  that made them: when the commit of this checkout, or of the pipeline
  run that wrote the geography and archives pages (its `BUILD.json`), is
  not on GitHub. Uncommitted changes do not stop it. No `serve.py`: the folder is meant for GitHub Pages (the map
  needs http, which Pages gives). Published as the `gh-pages` branch, one
  commit per build pushed from the built folder (`git init -b gh-pages`,
  commit, push), at https://unclecj.github.io/synthetic_genealogy/.

An output table of read text (`*_read.tsv`) not declared in
`site.READ_TABLES` stops a contributor build: the licence rule could not
filter it.

## RULES

Three rules decide what an audience may see, declared together in
`sg/site.py`, each row tagged where it is made and filtered by the build
rather than scrubbed afterwards: **licence** (a page within 110 years of
its volume's last year, and the text read from it, stays with its
fetcher: Riksarkivet's terms), **living** (born within 100 years and no
death recorded) and **DNA** (never public). The first two are dated and
move with the clock; a build says its date.

The public build's rule: nothing dated within the last 110 years is
published, the archive licence's span, so one cutoff serves both. A
person is **open** when born before the cutoff; an undated person gets a
birth estimated from relatives (about 25 years a generation), and one
still unknown is never open. Two kinds of people stay in as
**placeholders**, without name, dates, events or tree id: the siblings of
an open person (a family keeps its size) and the chain from the proband
up to the open ancestors (the lineage code still says "grandfather").
Everyone else is left out. An open person's data younger than the cutoff
goes ("died after 1916"). A citation is dated by its event and its
volume's span, never by a year written on it. DNA columns, other
people's trees and free text that cannot be checked mechanically stay
out; living people are never opened by hand.

Research notes and tree notes are judged one by one before they go in,
by whoever builds: one about open people only, with nothing younger than
the cutoff and no DNA, goes in; one that names a living person or
carries match data stays out or is cut. The archive shelf is not copied:
images link to Riksarkivet, which serves them openly.

## OPTIONS

`--to DIR` — the folder to write (required).

`--for AUDIENCE` — `contributor` (default), `me` or `public`.

`--archive` — add the family's cited shelf volumes as `archive/`;
`--cited` only their cited images (backup(1)).

`--input` — add the downloads in `input/`.

## SEE ALSO

backup(1), serve(1), shelf(1); data.md, "Audiences and the shared store".
