# PIPELINE(1)

## NAME

sg pipeline — run the analysis chain in order and log what each step did

## SYNOPSIS

    sg pipeline [--keep-going] [--all] [--note TEXT]
    sg pipeline [--keep-going] [--all] [--note TEXT] <step>
    sg pipeline [--keep-going] [--note TEXT] --only <step> [<step> ...]
    sg pipeline --clean

## DESCRIPTION

Runs each step of the chain as `python3 <script> ...` in a subprocess, in
the fixed order of `STEPS` in the source, and prints one line per step:
its name, status, seconds, and the reason, first warning or error. The steps and why they come in this order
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
regardless. A step that left questions to web services unasked
(SG_OFFLINE, below) runs again at the next run with the network, whatever
else is unchanged. Not seen: files a subprocess or C library opens by itself, web
answers not kept in a cache file, and a missing file a step only tested
with exists(). After changes like those, use `--all`.

A step slow to answer says how far it has come (`progress: ` on stderr,
`status.progress`); the line is printed at once, indented, and kept out of
the log.

The first failing step stops the run, exit status 1. With `--keep-going`
the run continues and the failed steps are listed at the end; steps that
read a failed step's output will fail too. Exit status is 1 if any step
failed, else 0.

Each step ends with one of four statuses (`sg/common/status.py`):

- **ok:** it ran and exited 0.
- **warned:** it exited 0 but wrote a `warning: ` line on stderr
  (`status.warn`); its result is usable but worth a look. The log keeps
  every warning; a later run that skips the step for unchanged inputs
  repeats the first.
- **skipped:** it did not run, with the reason: its inputs are unchanged,
  the family lacks what it needs, or the step itself said so (`status.skip`,
  exit status 3, with a `skipped: ` line).
- **failed:** any other exit status; the last line of stderr is its error
  (`status.fail` puts what to do there).

A step that needs a part of `family.toml` the family lacks does not apply
and is skipped with the reason, not failed (`sg/pipeline.py`, NEEDS):
without `[raw_kits]` (three siblings' raw kits) `phasing`, `consistency`,
`placement2` and `gedmatch`, placement then reading an empty painting;
without segment exports every step that places segments or reads the
placement; without `[icw]` (shared-match files) `icw`; without a
`[gedcom]` the tree, records and views. check(1) shows which steps apply
to a family, and what would add more.

`PYTHONHASHSEED=0` is set for every step so runs are reproducible.
One run at a time: the lock `output/.pipeline.lock` holds the running pid;
a second run exits with a message, a lock left by a dead run is taken over.

## OPTIONS

`--keep-going` — may stand anywhere among the arguments.

`--all` — run every step taken, whether or not its inputs changed.

`--clean` — delete what the steps made, after listing it and asking, and
stop; the next run makes it again. It deletes the files in `output/` that
`.pipeline_steps.json` says a step wrote, the runs' records (`BUILD.json`,
`pipeline_log.md`, `report.txt`, `.pipeline_steps.json`) and
`store/tree.sqlite`. It keeps input, notes, caches, `logs/`, the store's
edits and every other file in `output/`: pages read by OCR
(`*_read.tsv`), review queues, what tools run by hand wrote. It refuses
while a run is going, or when the store holds edits `tree_edits.json`
lacks.

`--note TEXT` — one line kept in `BUILD.json`: what to look at in this
build ("Geography: the layer menu dims layers outside the view").

## FILES

Reads nothing itself; the steps read and write the data folder. Writes, in
the family's `output/` layer:

`pipeline_log.md` — the current or latest run, rewritten after every step
with a status line (running, stopped, finished, interrupted). Watch it with
serve(1).

`logs/pipeline_<date>_<time>.md` — the same, kept for each run.

`BUILD.json` — the build record, rewritten after every step like the log:
`status` (running, ok, warned, failed, interrupted), `started`,
`finished`, `note`, `code` (commit, branch, tag, whether tracked files
had uncommitted changes, the caches in `gazetteer/cache/` aside, and
whether a remote branch holds the commit: `sg/common/version.py`),
`system` (OS, Python, locale, file-system
encoding), `steps` (name, status, seconds, reason, error, warnings, and
`web`: what the step asked each host), `counts` per status, and `web`,
those summed by host: requests, retried, refused, failed, bytes, seconds
in requests, seconds waiting (pacing and back-off) and questions left
unasked; and `rules`, the
rule packs in use (id, version, layer: shipped or the family's own
`rules/`, and file) and those refused, with why (rules.py). The terminal line
of a step that fetched ends with its requests and waiting; the run ends
with the sums by host. It holds no data from the family: hosts and
counts only, never what was asked.

`.pipeline.lock` — see above.

`.pipeline_steps.json` — what each step read and wrote at its last
successful run (see DESCRIPTION). Delete it, or pass `--all`, to rerun
everything. Every checkout that runs the pipeline on the same data folder
shares it, so repository files are kept relative to the checkout
(`repo:sg/...`) and compared with the files of the checkout running now.

Each log entry shows the command, seconds, status and the last 25 lines of
the step's output (noise lines filtered; of stderr, its warnings, or all
of it on failure). The logs
are private; `docs/pipeline.md` shows an anonymised example.

## ENVIRONMENT

`FAMILY_CONFIG` — another family's `family.toml`, and so its data folder.
Passed on to every step.

`SG_OFFLINE=1` — ask no web service: every step does with the answers
saved in the caches, and those that lacked one are noted. start(1) builds
so first. The next run without it asks for the rest.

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

check(1), serve(1), research_log(1), `docs/pipeline.md`, `docs/data.md`
