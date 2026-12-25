# SERVE(1)

## NAME

sg serve — browse the pipeline's results in a browser, without Claude

## SYNOPSIS

    sg serve [--port N] [--no-browser] [--lan]
    sg serve --index
    sg serve --dir FOLDER [--port N] [--no-browser]

## DESCRIPTION

Writes `outputs.html` into the output folder (every output grouped as the report to
email (report(1)), Views, Summaries, Tables, Images, Other, with a line on what each is, and the
research notes after the views), and `index.html` too where there is no
home page (the pipeline's `home` step, homeview.py), then serves that folder over HTTP and
opens the browser. Stop with Ctrl-C, or by closing its window.

Markdown files open as formatted pages that can follow changes (on by
default for logs, so `pipeline_log.md` updates during a run; a "running"
badge shows while it does). CSV files open as sortable, filterable tables,
2000 rows shown at a time, 50000 read. Add `?raw=1` to any URL for the
file itself. Rendering Markdown loads `marked` from a CDN, so it needs
internet; without it the page falls back to plain text.

The hand-kept notes folder is served read-only under `/notes/`.
The archive shelf (the shared store's `archive/`, shelf(1)) is served read-only under
`/archive/`: volume folders, `README.md` and `structure.tsv` only, never
its cookie, login files or logs. `/archive/held.json` lists the images held
per volume, and which volumes are behind Riksarkivet's login, and `/archive/view.html#v=<volume>&n=<image>` pages through a
volume: the full image when kept, a blurred thumbnail as stand-in, else a
link to Riksarkivet, with the shelf's raw OCR text (TrOCR, else Vision) as
boxes over the image and as a list. The Archives and Family views show a ⌂ link beside an
image or volume once held.json says it is on the shelf; Archives marks the
others instead: 🔒 (behind the login), "not fetched" (the volume is on the
shelf, the image is not) or "not on shelf", and a citation with no image
link says why (no volume found at Riksarkivet, not digitised, no page
cited, a page outside the volume's known pages). The dated map layers
(`data/cache/maps`, maplayers(1)) are served read-only under `/maps/`, the
folder's own files only. Pages hold
names and DNA results, so it listens on 127.0.0.1 only.

`/review/` checks a tool's claims by eye, one at a time. A tool writes a
review queue into `output/review/<queue>.tsv` (columns key, group,
score, title, detail, claim, image, box, link; `sg/views/review.py`);
rows.py writes `citations.tsv`, one name line read by the citation check
a row. The page shows what the tree says beside the claim and, with an
image and a box, two crops: the line magnified and the row across the
page (`m` for more context). Right, wrong or unsure (keys 1, 2, 3, with
an optional note) appends a line to `notes/reviews.tsv`: when, queue,
key, judged, note, and the group, score and claim as judged. Items come
in a fixed shuffled order, unreviewed first, so those judged are a random
sample of their group; "Precision so far" gives right / (right + wrong)
per group. A key judged against another claim than today's shows as
changed since. The page needs the repository (not a snapshot's lone
serve.py).

## OPTIONS

`--port` *N* — default 8000. If the port answers already: when it is
this same folder's server (another start, a second double-click on
`view.cmd`), the browser opens on it and nothing new starts; else (another
program, another snapshot) the next free port is taken, and said. Each
response carries `X-Served-Folder`, a short hash of the folder, for that
check. On Windows the port is bound without `SO_REUSEADDR`, which there
would let two servers share a port silently.

`--no-browser` — do not open a browser tab.

`--lan` — listen on all interfaces and print the machine's local-network
addresses. There is no password: a home network only.

`--index` — write `outputs.html` (and `index.html` without a home page)
and exit; no server. The pipeline's last step does this.

`--dir` *FOLDER* — serve an unzipped snapshot from backup(1) instead of the
configured data folder; needs no `family.toml`. Notes are read from the
folder's `notes/`.

## FILES

Reads the family's `output/` and `notes/` layers (`--dir`: the folder and
its `notes/`). Writes `outputs.html` in the folder served (and `index.html`
where no home page is), and appends the
review page's judgements to `notes/reviews.tsv`. The output
folder is created if missing.

## ENVIRONMENT

`FAMILY_CONFIG` — another family's `family.toml` (and so its folders).
Not read with `--dir`.

## EXAMPLES

    sg serve
    sg serve --port 8765 --no-browser
    sg serve --dir ~/Downloads/example_snapshot

## SEE ALSO

pipeline(1), backup(1), maplayers(1), `docs/data.md`
