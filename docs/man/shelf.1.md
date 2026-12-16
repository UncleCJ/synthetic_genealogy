# SHELF(1)

## NAME

sg shelf — keep cited archive volumes locally as a readable shelf (sketch)

## SYNOPSIS

    sg shelf fetch [--phases 1,3,4,6] [--only TEXT[,TEXT...]] [--floor-gb 15] [--root DIR]
    sg shelf index [--root DIR]
    sg shelf ocr [--follow] [--root DIR]
    sg shelf htr [--follow] [--only TEXT] [--cited] [--root DIR]
    sg shelf rush <viewer URL> [--floor-gb 15] [--root DIR]
    sg shelf frontmatter [--root DIR]
    sg shelf pages [--root DIR]
    sg shelf prune [--apply] [--trash DIR] [--root DIR]
    sg shelf why [--backfill] [--root DIR]

## DESCRIPTION

A sketch, unvalidated. It keeps a personal copy of the Riksarkivet
volumes the tree cites: not a cache, but a store to browse and to build
presentations from. The volumes are those in the family's
`output/volume_refs.csv` (`ra_images`) and `cache/iiif/volumes.tsv`.

Families share one shelf: the volumes, images and OCR are public
records, fetched and read once. It lives in the shared store, outside any
family's folder (`[shared] dir` in each `family.toml`; data.md), and
`families.txt` lists the families using it. Every tool is run with the
family's `FAMILY_CONFIG`:

    FAMILY_CONFIG=data-example/family.toml sg shelf fetch --phases 1,3

`fetch` and `rush` get that family's volumes; `volume.md`, `index` and
`frontmatter` cover the cited images of every family listed in
`families.txt`. Which people cite a page stays in each family's own files
(rows(1)).

`fetch` works breadth first: each phase covers every volume before the
next begins, phases in the order given (default 1, 3, 4, 6: cited and
index pages first), with older volumes first and the most cited
first among them. `--only` limits it to the volumes whose
image-series id or the family's name for them (`volume_refs.csv`'s
volume, "Socken A I/8") contains one of the texts, case ignored: the
images a change brings for one volume, without the rest. Each pass first prints how many images it will fetch
(those not yet on the shelf, of those wanted, in how many volumes), then
one line per image fetched or failed with its count (`k/N`) and an
estimated end; a volume that turns out to be login-only drops out of the
count. Phase 3 runs as three passes: 3a the cited images (by number, or
by a page Riksarkivet labels), 3b the guesses and second looks for cited
pages no label names, 3c the image after each; so every volume's sure
pages come before the looking around them.

1. The IIIF manifest: page labels ("Bild N / Sida M") and Riksarkivet's
   structure (parish / record type / years → image ranges).
2. Images 1, 2 and the last one, full size: filming cards and inside
   covers, not in the default run (the outside and spine are scouted).
3. Cited images and the image after each, full size. A citation with
   only a page number (MyHeritage's) is mapped to the image Riksarkivet
   labels with that page, or, where Riksarkivet labels a spread by its
   left page only, the image labelled one lower; else the image that page
   number is written on (`pages.tsv`: books whose images Riksarkivet labels
   by count while the pages number each side). A page no label names
   gets three guessed images, on a line through the nearest written page
   numbers when one lies within 12 pages, else through the nearest labels (two on
   one side past the first or last label; none past the volume's end);
   past the last label of a volume labelled one page an image, eight
   below half the page and four above (MyHeritage counts sides there),
   and the same around half of a labelled page whose image left the person
   unsure (`direct` in rows(1)'s `citations_read.tsv`),
   for rows(1) to look for the person on; `volume.md` lists these separately ("sida →
   bild", or no label when Riksarkivet has none).
4. Index pages: structure ranges named register, index, innehåll,
   förteckning or alfabet, full size.
6. Scout: the last three images before the first page number, and
   spines (images over 2.5 times wider than high), 1000 px wide into
   `scout/`. Spines stay small, as illustration.
7. Unpaginated images between numbered pages: not in the default run.
8. Full size for the scouted images `frontmatter` classes as index;
   covers and spines stay at scout size. Run `ocr` and `frontmatter`
   between 6 and 8.
5. Thumbnails 200 px wide of the images between a volume's first and
   last pertinent (cited or index) image: blurry stand-ins for the pages
   not kept. Not in the default run (tens of thousands of requests);
   `thumbs/` may be deleted when space is short, the viewer then links
   those pages to Riksarkivet.

A rerun skips files already on disk. One request at a time, about one
per second, with the viewer as Referer, through the one web client
(`sg/common/web.py`). Network errors are retried with
back-off; client errors (4xx) are not, and a scout asked wider than its image
(400) is taken at full size. The run stops when free disk falls below `--floor-gb`.

Volumes younger than about 110 years need a login. A cookie header in
`ROOT/cookie.txt` is sent with each request (from a browser export,
cookies for `.riksarkivet.se`). Without it, or once it expires, the first
401 in a volume skips the rest of that volume and is listed in
`pending-login.tsv`; rerun with a fresh cookie.

The held pages are read on this machine in two passes, by two readers
that share one set of line boxes:

1. `ocr`: Apple Vision finds the text lines on every full-size image
   and reads print and typed text, about 0.4 s a page, into
   `ocr/<image>.vision.tsv`.
2. `htr`: Riksarkivet's TrOCR handwriting model re-reads Vision's boxes
   on the handwritten pages, about 25 s a page, into `.trocr.tsv`
   beside, with the same boxes.

Whoever reads the text (rows(1), table(1), serve(1)) takes TrOCR's
where it read a box and Vision's otherwise. Vision sets the layout: where
its boxes split or merge a handwritten line, TrOCR's text does too.

`ocr` runs Vision (`vision.swift`, compiled once per version into
`~/.cache/sg-vision`) on each full-size image that has no output yet.
`--follow` polls every ten minutes while `fetch` adds images and stops
after an idle day.

`rush` takes one image now, from a viewer link
(`sok.riksarkivet.se/bildvisning/<volume>_<image>`, or an IIIF
`arkis!<volume>_<image>` URL): the manifest and `volume.md` if the volume
is new, the image full size, and its Vision text, stored as `fetch` and
`ocr` store them. It prints the image and Vision file paths.

`htr` runs TrOCR on each Vision file without a `.trocr.tsv`, skipping
covers and typed pages. The model needs torch and `transformers<5`, so
`htr` runs `htr.py` with `~/.cache/sg-htr-venv/bin/python` and
`HF_HUB_OFFLINE=1` (set up once as in `register_ocr/README.md`;
`htr.py ROOT …` can also be run there directly). `--follow` as for
`ocr`. Greedy decoding (3 beams took twice as long; on 40 cited
pages 95 of 99 citation verdicts were unchanged, and the 4 changes went both ways).
`--only TEXT` reads just the Vision files whose path contains TEXT (say
`C0023142/ocr/Bild 0062`), covers and unclassed pages included.
`--cited` reads just the images the family in `FAMILY_CONFIG` cites (what
rows(1) reads), so a second family on the shelf need not wait for the rest.

`frontmatter` classes each unpaginated image with Vision text as spine
(by shape), target (filming cards and Riksarkivet's notes and labels:
BEGIN/BÖRJAN, county and date, SVAR, volymnummer), form (printed tables
such as Barnhusbarn or Folkmängden), cover (few short lines, or a title
page: Församlingsbok, Husförhörs-Bok, …bok within the first three lines
of at most twelve), index (15 lines or more, most with digits; mostly
farm registers), other or blank, into `frontmatter.tsv`. Rough rules,
spot-checked on text only, unvalidated. `htr` reads unpaginated pages
only when classed as index, and leaves typed or printed pages (Vision
confident on 80% of the lines) to Vision.

`pages` writes `pages.tsv`: the page number written on each held image
beside Riksarkivet's label. Numbers in the outer top corners, and a
number standing alone in the bottom band (some books write it under each
side of a spread), years left out, vote for a line page = image + b, or 2 × image + b for spreads; a
line two or more images agree on is a run, so a single misreading is
outvoted, and images inside a run get the fitted number when nothing was
read, unless that number was read on another image, or an image between
the run's nearest readings has a label read on it that the run
contradicts (a run of two stray readings far apart then fills nothing).
A label read on the page wins. Verdicts: agrees, label differs,
no label, each with ", fitted" when not read on that image; read, no
run; unread. Unvalidated.

`prune` trashes the images whose looking is done. Once the citation
check (`citations_read.tsv`) has found the row or the farm of a cited
page, in every family on the shelf, the guesses, second looks and
following images fetched for that page alone held nothing wanted; in a
volume where every cited page is found, images with no current reason
(an earlier rule's guesses) go too. Filming cards (`frontmatter.tsv`'s
target), full size and scouted, go in any volume. Without `--apply` it
only counts them. With it, each goes to the Trash (`--trash DIR`, default
`~/.Trash/shelf-pruned-<time>/`, in the shelf's layout) and gets a line
in the volume's `pruned.tsv`. The read text in `ocr/` stays, and `fetch`
does not take a pruned image again unless a citation names it. Kept
always: cited images, the image of a cited page, the image the check
read, index pages, covers, and any image TrOCR has not read. Volumes
fetched for other tools (sweep's place searches, the old maps) have no
citations and keep their pages.

`why` counts the shelf's images by why they are held. `fetch`, `rush`
and sweep(1) note each image they take in the volume's `fetched.tsv`
("cited image 381", "cited p. 763", "guess for p. 763", "second look for
p. 741", "after image 388", "index (structure)", "scout", "sweep TAG",
"rush: a viewer link"). Images taken before that have no line until
`--backfill` writes one, marked "backfilled: ...", its why worked out from
today's rules: the citations, `frontmatter.tsv`'s kinds (filming card,
index, other front matter), the first and last images, sweep's lists
(other pages of a volume sweep searched count as read while locating),
the old maps the gazetteer cites; else "unknown". A backfilled why is
today's reading, not a record.

`index` writes `ROOT/README.md` (one row per volume: images held, and the
commonest whys in `fetched.tsv`) and
`structure.tsv`.

## FILES

ROOT is the shared store's `archive/` (`[shared] dir` in the family's
`family.toml`), without one `<data_dir>/archive`, unless `--root` is given.

- `<Arkiv>/<ref> <serie> (<dates>) <id>/`: `manifest.json.gz`,
  `volume.md` (catalogue fields, viewer link, cited images, structure),
  `Bild NNNN - Sida M.jpg`, `thumbs/`, `scout/` (with its own `ocr/`), `ocr/Bild NNNN - Sida M.vision.tsv` and `.trocr.tsv`
  (one text line per row: box x y w h as page fractions from top left,
  tab, three candidates `text|confidence`).
- `structure.tsv`: volume, reference, archive, series, dates, images,
  section, first and last image. Structure only, no person data.
- `frontmatter.tsv`: volume, reference, image, front or inner, lines,
  kind, the three tallest lines' text.
- `pages.tsv`: volume, image, Riksarkivet's label, page written,
  verdict, numbers read.
- `<volume>/fetched.tsv`: image, file (from the volume folder: `scout/`
  and `thumbs/` copies too), bytes, why, when fetched.
- `<volume>/pruned.tsv`: image, file, bytes, sha256, what it was
  fetched for (a guess for p. N, after image N, a filming card, or no
  current reason), the verdicts of the cited pages it was fetched for,
  when pruned.
- `families.txt`: the data folders sharing the shelf, one a line (a
  family is added on its first run).
- `log.tsv`, `pending-login.tsv`, `cookie.txt`.

## ENVIRONMENT

`FAMILY_CONFIG` — another family's `family.toml` (its citations, and its
`archive` link as the default ROOT).

## SEE ALSO

fetch(1), volumes(1), riksarkivet(1), serve(1) (browse the shelf)
