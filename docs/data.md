# Data folder and viewing the results

The data folder (set by `data_dir` in `family.toml`, read from that file's
own folder) is private and lives outside the repository: `Data/<family>/`
beside `Src/`, the family's `family.toml` in it
([privacy-workflow.md](privacy-workflow.md)); a quick start may keep
`family.toml` and `data/` in the checkout, both git-ignored. It is split by
what a file *is*:

| Folder | Holds | Written by code? | Back up? |
| --- | --- | --- | --- |
| `input/` | downloads as received: vendor exports (FTDNA, MyHeritage, GEDmatch pages), GEDCOM exports, raw genotype files, AutoCluster runs, DNA Painter backups | never | yes: it cannot be downloaded again later |
| `notes/` | files kept by hand: `accessions.toml` (the accession register: segment exports, ICW runs, GEDmatch pairs), `errata.toml`, `plac_map.toml`, `successors.tsv`, `reviews.tsv`, `research/` entries | only `research_log.py` (its INDEX.md), `sg gedcom_audit successors --keep` and serve.py's review page (appends to `reviews.tsv`) | yes |
| `rules/` | the family's own rule packs (rules.py): column maps and signatures for files the shipped packs don't know, used after them | no | yes |
| `store/` | `tree.sqlite` (rebuildable), `tree_edits.json` and `tree_notes.md` (the edits made in the store and their log: not rebuildable) | yes | the two text files, yes |
| `cache/` | answers from web services for private place strings; map layers cut from `input/maps/` (maplayers(1)); readable copies of received files, in `intake/` (intake(1)) | yes | no: refetched on demand |
| `output/` | everything the pipeline writes: views (HTML), reports (Markdown), tables, images, logs | yes | no: delete it and run `sg pipeline` (a data export for reading elsewhere: below); five small Markdown reports are copied to the cloud folder for reading |

What to back up and where (a private cloud folder, kept current with
`sg backup status`): [privacy-workflow.md](privacy-workflow.md), "Backing up the private side".

Code does not need to know about the folders. `cfg["data_dir"] / "name"`
finds a file in whichever folder holds it, and a new file goes to `output/`
unless it is one of the known notes, store or cache files (`config.py`).
`family.toml` names files without a folder (`file = "export.ged"`).

New downloads go into `input/`; the next pipeline run picks them up through
`family.toml`. Public reference data (the gazetteer of places)
is not here but in `gazetteer/`, on the public line; the archive shelf,
the web caches and other reference files are in the shared store (below).

## Audiences and the shared store

Data is sorted by kind, each kind with one home (decisions.md):

| Kind | Examples | Home |
|---|---|---|
| reference | gazetteer, genetic map, historic maps, archive pages older than 110 years | `gazetteer/` (public line); the shared store |
| licensed | pages behind Riksarkivet's login, and what is read from them | the shared store's shelf, and the family's outputs; never in a contributor's or public build |
| family-private | accessions, hand-kept notes, store edits; DNA the strictest | the family's data folder |
| rebuilt | caches, outputs | the family's data folder |

The **shared store** is a folder outside any family, named in each
family's `family.toml`:

```toml
[shared]
dir = "../Shared"            # beside the family's folder, in Data/
```

| In it | Holds | Used by |
|---|---|---|
| `archive/` | the archive shelf: volumes, images, OCR, `families.txt` (who uses it), the login cookie | shelf(1) and its readers, the views' ⌂ links, snapshots |
| `reference/` | reference files named in `family.toml` by a relative path, e.g. `[genetic_map] dir = "genetic_map/hapmap2_grch37/autosomes"` | `config.reference`; a path not found there is read from `input/` |
| `cache/` | the web caches: public answers from Riksarkivet, Wikidata and TORA, GeoNames dumps | `webcache.py`; one copy for every family and worktree, a save keeping what another session added |

Without `[shared]`, the shelf and reference files fall back to the data
folder (`<data_dir>/archive`, `input/`), the web caches to the repository's
`gazetteer/cache/`. The answers committed there are a starting point: read
until the shared store has the file, and not written once it does. Families point to the store and never copy it. It is one
machine's folder today; it is the seed of the **commons** (roadmap, direction),
which a later step may publish.

A build of the views is for an **audience**: the maintainer (`data/output`
itself, served by `sg serve`), a contributor (`sg site --for contributor`,
the folder a snapshot zips: the licence rule applied) or the public (`sg
site --for public`). The rules are declared together in `sg/site.py`
(site(1), RULES).

## Viewing the results without Claude

Each view is one static page that carries its own data (gzipped into the
page, `viewkit.embed`); nothing queries the store at viewing time. What
works depends on how the folder is opened (a decision, decisions.md):

| Opened | Family, Archives | Geography | Reports, tables | Research notes |
|---|---|---|---|---|
| as a file (`file://`) | work; Archives' map has no tiles and says so | says it needs a server, with a link | plain text | not reachable |
| `serve.py` (also `--lan`, `--dir`) | work | works | formatted | read-only under `/notes/` |
| any static server (below) | work | works | plain text or a download | if mounted at `notes/` |

Assumed everywhere: an internet connection for the maps (Leaflet from
cdnjs, tiles from OpenStreetMap; the tile servers refuse pages opened as
files), a current browser (the data is unpacked with
`DecompressionStream`: Chrome 80, Firefox 113, Safari 16.4), and that
whoever reaches the server may see names and DNA results. Geography's
link points to serve.py's default address, `127.0.0.1:8000`. The home
page notes when it is opened as a file. To use everything:

```bash
sg serve
```

writes `data/output/outputs.html` (every output with a one-line description,
and the research notes, served read-only from `data/notes` under `/notes/`)
and serves `data/output` at <http://127.0.0.1:8000>, on this machine only.
The address opens on the home page (`index.html`, the pipeline's `home`
step): a search over the tree's people and the cited parishes that opens
each in the views that can show it, the views with a line on each, and a
link to the list of outputs.
`--lan` opens it to the local network and prints the address to share
(this machine's IP and its `.local` name). There is no password, so use it
on a home network only and stop it when done.
With Docker instead of a local Python (run `sg serve --index` once
for the list of outputs):

```bash
docker run --rm -p 127.0.0.1:8000:8000 -v "$PWD/data/output:/srv:ro" -v "$PWD/data/notes:/srv/notes:ro" python:3.12-slim python -m http.server 8000 --directory /srv
```

Markdown reports open as formatted pages and CSV tables as sortable,
filterable tables (`?raw=1` gives the file itself). The pipeline log
follows a run while it goes: `output/pipeline_log.md` is the current or
latest run (it says which step is running), and every run keeps its own
file in `output/logs/`, so nothing is rotated or overwritten. A lock lets
only one pipeline run at a time.

The two views, `geography.html` and `archives.html`, link to each other
from a row at the top. They take their state from the address, so links can
be bookmarked or shared between views, e.g.
`geography.html#person=MH:I1,MH:I2&lines=1` or
`archives.html#parish=Example&q=Farm` (see `geoview.py` for the full scheme).

## Reading the results on another computer

```bash
sg backup snapshot            # output/ + notes/ as one dated zip
sg backup snapshot --input    # ... with the downloads in input/ too
```

writes `synthetic_genealogy_output_<date>.zip` to `data/snapshots/` (or
`--to DIR`, or `[backup] snapshot_dir` in `family.toml`, e.g. a folder that
Google Drive for desktop syncs). Put it in the Drive folder by hand if that
folder isn't synced. The zip holds `serve.py`, so on the other computer,
with only Python 3:

```bash
python3 path/to/unzipped/folder/serve.py --dir path/to/unzipped/folder
```

This is a point-in-time copy for reading, not the backup of record: the
hand-kept files go through `sg backup status`, the downloads to their
archive folders ([privacy-workflow.md](privacy-workflow.md)). With `--input` it is also a single
restorable copy of all the downloads at that date. It holds names and DNA
results, so keep it in the private folder only.

## Another family's data

Everything family-specific comes from `family.toml` and `data/`. To try the
tools on another person's kits and tree, copy `examples/family.example.toml` to a new
file pointing at another data folder and run with it:

```bash
FAMILY_CONFIG=other/family.toml sg pipeline
```
