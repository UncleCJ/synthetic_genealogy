# PIPELINE(1)

## NAME

sg pipeline — run the analysis chain in order and log what each step did

## SYNOPSIS

    sg pipeline [--keep-going] [--all]
    sg pipeline [--keep-going] [--all] <step>
    sg pipeline [--keep-going] --only <step> [<step> ...]

## DESCRIPTION

Runs each step of the chain as `python3 <script> ...` in a subprocess, in
the fixed order of `STEPS` in the source, and prints one line per step
(name, ok or FAILED, seconds). The steps and why they come in this order
are in `docs/pipeline.md`; do not rely on the list here.

With no argument every step is taken in turn. A step name starts from that
step. `--only` runs just the steps named (still in chain order). An unknown
step name stops with the usage and the list of steps.

A step runs only if something it read last time has changed; otherwise the
log says "skipped (inputs unchanged)". Each step runs under an audit hook
(`sg/common/stepdeps.py`) that records the files it opened, the folders it
listed, the databases it connected to and the repository modules it imported.
After the step succeeds the pipeline stores the size, mtime and sha256 of
each. Next time the step runs if its command differs, an input's content
differs, a listing differs, or a file it wrote is missing. The log says which
one. Content decides, not mtime, so a step that rewrites the same bytes does
not rerun the steps after it. A file a step changes while it runs counts as its
output even if it also read it: the tree store, or a cache it added answers to. `--only` and `--all` run their steps
regardless. Not seen: files a subprocess or C library opens by itself, web
answers not kept in a cache file, and a missing file a step only tested
with exists(). After changes like those, use `--all`.

The first failing step stops the run, exit status 1. With `--keep-going`
the run continues and the failed steps are listed at the end; steps that
read a failed step's output will fail too. Exit status is 1 if any step
failed, else 0.

A step that needs a part of `family.toml` the family lacks does not apply
and is skipped with the reason, not failed: without `[raw_kits]` (three
siblings' raw kits) `phasing`, `consistency`, `placement2` and `gedmatch`
("skipped (no [raw_kits] in family.toml)"); placement then reads an empty
painting (`sg/pipeline.py`, NEEDS).

`PYTHONHASHSEED=0` is set for every step so runs are reproducible.
One run at a time: the lock `output/.pipeline.lock` holds the running pid;
a second run exits with a message, a lock left by a dead run is taken over.

## OPTIONS

`--keep-going` — may stand anywhere among the arguments.

`--all` — run every step taken, whether or not its inputs changed.

## FILES

Reads nothing itself; the steps read and write the data folder. Writes, in
the family's `output/` layer:

`pipeline_log.md` — the current or latest run, rewritten after every step
with a status line (running, stopped, finished, interrupted). Watch it with
serve(1).

`logs/pipeline_<date>_<time>.md` — the same, kept for each run.

`.pipeline.lock` — see above.

`.pipeline_steps.json` — what each step read and wrote at its last
successful run (see DESCRIPTION). Delete it, or pass `--all`, to rerun
everything. Every checkout that runs the pipeline on the same data folder
shares it, so repository files are kept relative to the checkout
(`repo:sg/...`) and compared with the files of the checkout running now.

Each log entry shows the command, seconds, status and the last 25 lines of
the step's output (noise lines filtered; stderr only on failure). The logs
are private; `docs/pipeline.md` shows an anonymised example.

## ENVIRONMENT

`FAMILY_CONFIG` — another family's `family.toml`, and so its data folder.
Passed on to every step.

## EXAMPLES

Everything, watching the log in another terminal:

    sg pipeline
    sg serve

After new segment exports, from placement onward:

    sg pipeline placement

Rebuild the tree, the records views and the errata report (a new
GEDCOM also changes tree links, so prefer a full run then):

    sg pipeline tree

A second family, whatever fails:

    FAMILY_CONFIG=data-example/family.toml sg pipeline --keep-going

## SEE ALSO

serve(1), research_log(1), `docs/pipeline.md`, `docs/data.md`
