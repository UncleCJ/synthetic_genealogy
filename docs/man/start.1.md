# start(1)

## NAME

sg start — from a family's files to the pages, by questions in Swedish or English

## SYNOPSIS

    sg start [DATA_DIR] [--lang sv|en]
    Start.command (Mac, Linux), Start.cmd (Windows): the same, by double-click

## DESCRIPTION

For someone who has never seen `family.toml`. It asks, and Enter takes the
suggestion within brackets; `q` stops, and nothing is written before the
answers are confirmed.

It first asks for Swedish or English, the computer's language suggested,
and keeps the answer; `l` at the question about building changes it.

1. **Folder.** *DATA_DIR*, else the configured family's, else last time's,
   else `min-familj/` or `my-family/` beside the code (in the user's
   Documents when the code is among the downloads). Else it asks. Never inside
   the code's own folder. An empty `input/` is made and shown in the file
   manager, and it waits for files.
2. **Files.** What intake(1) makes of each file, to agree with or to look
   again after changing the files.
3. **Whose DNA.** A donor a file names is found in the tree by name, and
   asked about only when none or several there have it. A list of matches
   is asked about as the matches of the one tested, with the kit; of more
   than three files, the first is named. A kit whose file
   names no one goes by the file's own name, when the full name of one such
   donor, or of one person in the tree, stands in each of its files' names; it says so, and
   answering again asks. Else it asks: a person in the tree, found by part
   of a name or birth year, or a name typed in. Names linked to one person
   in the tree (married in one file, maiden in another) become one donor.
   A raw kit named by initial and surname, as FamilyTreeDNA names them
   (`37_A_Example_Chrom_…`), gives a suggestion to confirm; whom it was
   sent care of (`c_o …`) is passed over. A file in a folder or a zip is
   asked about with that name first (`anna.zip / AncestryDNA.txt`), since
   AncestryDNA calls every kit the same. A person whose full name stands
   there or in the file's name is suggested, or whose first (or call) name
   and one more do, when only one fits.
4. **Whom the tree starts from.** First suggestion: someone with DNA here,
   with the most tested siblings. By the tree, the donors who are that
   person and their full siblings get `role = "child"`, their mother
   `role = "mother"`. Raw kits of three such siblings, and their
   mother's, become `[raw_kits]`, which turns on the phasing; the summary
   says so, or what is missing. Of more than three, the first three. A
   raw kit not used is kept as the person's `raw_kit`, so that it isn't
   asked about again.
5. **Save, build, look.** Writes the settings, says which views the files
   give and what the others lack, runs pipeline(1) without the program's own tests, and opens the
   pages with serve(1). Each build writes report(1)'s
   text, `output/report.txt`; when a step failed, or a new file isn't
   recognised, it says so. The home page links to it, under "Something
   wrong or missing?". The step under way is shown with its
   minutes. The build asks no web service: it does with the gazetteer and
   the answers already saved (`SG_OFFLINE`, pipeline(1)), so the pages open
   soon, with some places and archive links missing.
6. **Look up the rest.** While the pages are open, the steps that lacked
   answers run again with the network, and those that read them: record
   books at Riksarkivet, places at OpenStreetMap, one a second, which for a
   large tree can take over half an hour. It shows how far it has come, and
   says when to reload the page. The answers are saved along the way:
   stopped with Ctrl-C, it goes on the next time the pages are opened.

Run again with the same files, it asks nothing but shows a menu: when the
pages were built, how many of the tree's places and record books were
found, and what can be done.

- **Enter** opens the pages, and looks up what is left meanwhile.
- **b** builds again what has changed.
- **r** lists the places and record books not found (here only: the
  report, whose place it gives, holds no names).
- **a** changes the answers, **l** the language.
- **c** cleans and builds everything again, once confirmed: `sg pipeline
  --clean`, pipeline(1).

Settings saved since the last build are built first. With new files it asks again, last time's answers suggested.

## THE DOUBLE-CLICK STARTS, AND UV

Everything here runs on uv: it reads `.python-version`, `pyproject.toml`
and `uv.lock`, fetches that Python and those packages, and runs `sg`. The
starts look for uv on the path and where its installer puts it. Without
one they ask, then run Astral's installer for the version named in them
(`https://astral.sh/uv/VERSION/install.sh`, `.ps1`), which checks what it
downloads by checksum. That uv, its Python and its cache stay in `.uv/`
beside the code; the user's path and settings are not touched. Then:

    uv run --frozen --no-dev sg start

that is, the locked versions as they stand, without the tools for
developing. The packages go in `.venv/`. To remove it all, delete the
program's folder; with a uv of one's own, `uv cache clean` and
`uv python uninstall --all` empty its folders.

Raise the version in both files together (`tests/test_launchers.py`
compares them). `tests/try_start.py` runs a start for real on a made-up
family; CI does so on Windows and macOS (`.github/workflows/start.yml`).
Neither file is signed, so macOS and Windows warn at the first start; the
README says how to go on.

## OPTIONS

`--lang sv|en`
:   The language of the questions, without asking and for this run only.
    The pages choose from the browser's list, and have a switch in their
    menu.

## FILES

- `family.toml`, `notes/accessions.toml` in the data folder: written with a
  checksum in the first line. Once edited by hand they are the user's, and
  `sg start` leaves both alone; intake(1) then shows what a new file adds.
- `.last-folder`, `.last-language` beside the code: the folder and the
  language from last time.
- `output/report.txt`: the report to email, new at each build.
- `cache/intake/`: readable copies, as intake(1) makes them.
- `sg/start.toml`: every text it says, in both languages.

## SEE ALSO

intake(1), check(1), pipeline(1), serve(1), report(1),
docs/design/distribution.md (section 3).
