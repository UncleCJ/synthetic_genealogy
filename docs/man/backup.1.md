# BACKUP(1)

## NAME

sg backup — which hand-kept private files changed since the last backup, and zip snapshots for reading elsewhere

## SYNOPSIS

    sg backup [status]
    sg backup mark [FILE ...]
    sg backup snapshot [--input] [--archive [--cited]] [--to DIR]

## DESCRIPTION

**status** (the default; any unknown word prints the usage and exits 1)
lists every tracked file as new, changed, unchanged or gone locally,
compared by SHA-256 with the record of the last backup, with the Drive
subfolder it belongs in, its size and the date last marked. The last line
counts files to back up and unchanged ones.

**mark** records the current checksums as backed up. With no *FILE*, all
tracked files; otherwise only those named (by the key shown in `status`, or
by path). Run it after the upload, not before.

**snapshot** zips the contributor's build (site(1)): one dated zip of `output/` (at the top) and `notes/`
(as `notes/`), plus `serve.py`, its launchers `view.cmd` (Windows) and
`view.sh` (macOS, Linux), and a README. `--input` adds the downloads in
`input/`. `--archive` adds the family's shelf as `archive/` (shelf(1)),
so the views' ⌂ links and the volume viewer work in the snapshot: only
the volumes the family cites (a shelf shared between families holds
others' too), with their images, OCR and notes, and the shelf's
structure; never the cookie or the logs. The pages of a volume whose
years end within 110 years are held back, since Riksarkivet's login
guards them, whoever fetched them; its catalogue entry goes, and
`archive/held-back.tsv` names it, so the views mark it 🔒 ("within 110
years: kept out of this copy") and still link it at Riksarkivet. What
was read from such a volume's pages stays out too, in every snapshot
(with or without `--archive`): its rows of the reading tables
(`households_read.tsv`, `moves_read.tsv`, `remarks_read.tsv`,
`review/citations.tsv`) go, its rows of `citations_read.tsv` keep the
verdict and score without the text, and the family page is built again
for the snapshot without it. The data folder keeps all of it. Images are about 1.75 MB each (a shelf of 1,400
cited images makes a zip of about 2.4 GB). It goes to `--to`, else `[backup] snapshot_dir` in
`family.toml`, else `snapshots/` in the data folder. On another computer,
unzip and double-click `view.cmd` (or run `./view.sh`): it serves the
folder (formatted reports, the index page, the maps over http) and opens
the browser. `serve.py` needs only Python's standard library; the
launchers take uv's Python (`uv run --no-project`; uv installs per user,
no admin: `winget install --id=astral-sh.uv -e`), else one already
there (`py -3`, `python3`). winget asks once to agree to its sources'
terms and may add the Visual C++ runtime; uv is on the Path only in a new
window, which `view.cmd` and `README.txt` say. By hand: `python3 serve.py --dir .`. The
review page needs the repository. A snapshot is for reading, not the
backup of record.

The program never uploads. The upload is done by hand or through the
Drive connector, then `mark`. What is tracked and where it goes:
`docs/privacy-workflow.md`, "Backing up the private side".

## OPTIONS

`--input` — snapshot also the downloads.

`--archive` — snapshot also the family's cited volumes from the shelf.

`--cited` — with `--archive`, only the images the citations point at (a
citation's own image, the shelf's image for its page, the image the
citation check read; rows(1)), with their text: no neighbouring pages,
guesses, thumbnails or covers. On a shelf of 1,400 images, about a third.

`--to` *DIR* — snapshot destination (`~` is expanded; created if missing).

## FILES

Tracked: `family.toml`; for the main family also `PRIVATE_NOTES.md` and
`docs/concepts.md`, `glossary.md`, `decisions.md`, `roadmap.md`, `CHANGELOG.md` (for chats that cannot reach GitHub);
everything under the data folder's `notes/` except `INDEX.md`; the store's
`tree_edits.json` and `tree_notes.md`; and the small Markdown reports in
`output/` (read-only copies).

Writes `cache/backup_state.json` in the data folder (`mark` only) and the
snapshot zip (written as `.part`, then renamed, so a synced folder never
sees half a zip). All private.

## ENVIRONMENT

`FAMILY_CONFIG` — another family's `family.toml`. That family's file is the
one tracked, and `PRIVATE_NOTES.md` and the public docs are left out.

## EXAMPLES

    sg backup status
    sg backup mark notes/research/q-example.md
    sg backup snapshot --input --to ~/Example/snapshots

## SEE ALSO

serve(1), `docs/privacy-workflow.md`, `docs/data.md`
