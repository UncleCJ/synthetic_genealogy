# Design: the archive shelf as an optional pipeline step

Drafted 2026-12-22; its roadmap item is under waypoint 2. The aim: a new
tree export with new archive references gets their pages found, downloaded
and read by the next `sg pipeline`, with nothing more to run.

## Where it stands

`register_ocr/` began in `experiments/` as a trial of reading print and
handwriting, and moved to the top level when the shelf came into use. It
is a folder of scripts, not a package: each puts the repository on the
path by itself, and `sg` runs it by file name. Two things live there: the
shelf (`shelf`, `htr`, `rows`, `table`, `sweep`, `prune`, `provenance`,
`fetch`, `vision.swift`) and the first trial's tools (`find`, `grid`,
`extract`, with `cells`).

The chain already exists, by hand: `volumes` resolves the citations
(`volume_refs.csv`), then `sg shelf fetch`, `ocr`, `htr`, `pages`, `sg
rows`, and the views read `citations_read.tsv`. Every pass skips what is
on disk, so each can stop and go on later.

## What doesn't fit a pipeline step

1. **Time.** A page takes about a second to fetch, half a second for
   Vision and 25 seconds for the handwriting model. A hundred new pages
   are 40 minutes; a first run is days.
2. **"Inputs unchanged".** The pipeline skips a step whose inputs are the
   same. A step that stopped with pages left would never go on.
3. **Shared.** Families share one shelf; the pipeline's lock is per family.
4. **Capabilities.** Vision needs a Mac; the model has a Python
   environment of its own (torch).
5. **A circle.** `volumes` writes the citations the shelf fetches, and also
   reads `citations_read.tsv`, which `rows` writes from the shelf, to mark
   which pages were checked.

## The design

**Two steps**, after `volumes` and before the views:

| Step | Does | Takes |
| --- | --- | --- |
| `shelf` | fetches the cited pages missing (phases 1 and 3), then Vision, handwriting and page numbers on what is unread | up to its budget |
| `rows` | reads the people's rows from the text on the shelf | what `sg rows` takes today |

- **Opt-in:** `[shelf]` in `family.toml`, one of the pipeline's `NEEDS`.
  Without it both steps are skipped, with the reason. This is also the
  user's consent to ask Riksarkivet (distribution.md, section 8).
- **A budget:** `[shelf] minutes = 15`. The step works through the queue,
  the most direct ancestors' pages first, stops at a page's end when the
  time is up, and says what is left: "40 pages read, 260 left (about 2 h);
  `sg shelf work` goes on". That is `ok`, not a warning.
- **`sg shelf work [--minutes N]`** is the same queue without the
  pipeline, for a night's run. One command in place of today's five; the
  passes stay as they are, for one pass at a time.
- **Work left counts as a changed input:** the step's status line says how
  many are left, the manifest keeps it, and a step with work left is not
  skipped as unchanged.
- **A lock on the shelf**, beside its `families.txt`: a second family's run
  finds it taken and is skipped with that reason; its views use what is read.
- **Missing capabilities** end a pass, not the step: without Vision or the
  model the pages are still fetched, and the status says what was not read.
- **The circle is cut** by moving that marking (`volumes.mark_shelf`) into
  a part that runs after `rows`, so one run shows what it read.
- **Only cited pages.** Whole volumes, index pages and sweeps stay by hand.
  Riksarkivet asks to be written to before bulk use.

**One package:** the shelf's modules move to `sg/shelf/`, imported and run
like the others. `htr.py` keeps running in its own environment, so it
imports nothing heavy from `sg`. `find`, `grid`, `extract` and `cells` go
back to `experiments/`, unless `cells` proves to be used by a pass.

## Order of work

1. The move to `sg/shelf/`, behaviour unchanged (tend).
2. `sg shelf work`: the queue, the budget, the lock (feature).
3. The `shelf` and `rows` steps, with `[shelf]` in `NEEDS` (feature).

## The three questions

Is there already a way? Yes, by hand, in five commands; this runs them.
Waypoint 2: a page's own words are what the family and archive views show.
Kill test: if after two tree exports the pages are still being fetched and
read by hand, the budget or the queue is wrong.

## Open questions for CJ

1. Is 15 minutes a fair default for a pipeline that now takes about 8?
2. New volumes met this way are kept for good. Should the step stop at a
   size (`--floor-gb` guards the disk only)?
