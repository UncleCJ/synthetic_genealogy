# start(1)

## NAME

sg start — from a family's files to the pages, by questions in Swedish or English

## SYNOPSIS

    sg start [DATA_DIR] [--lang sv|en]

## DESCRIPTION

For someone who has never seen `family.toml`. It asks, and Enter takes the
suggestion within brackets; `q` stops, and nothing is written before the
answers are confirmed.

1. **Folder.** *DATA_DIR*, else last time's: the configured family's, or
   `min-familj/` or `my-family/` beside the code. Else it asks. Never inside
   the code's own folder. An empty `input/` is made and shown in the file
   manager, and it waits for files.
2. **Files.** What intake(1) makes of each file, to agree with or to look
   again after changing the files.
3. **Whose DNA.** For a kit whose file names no one: a person in the tree,
   found by part of a name or birth year, or a name typed in. A donor the
   file does name is found in the tree by name, and asked about only when
   none or several there have it.
4. **Whom the tree starts from.** First suggestion: someone with DNA here.
5. **Save, build, look.** Writes the settings, says which views the files
   give, runs pipeline(1) without the program's own tests, and opens the
   pages with serve(1). When a step failed, or a new file isn't
   recognised, it offers report(1).

Run again, it asks nothing when the files are the same: Enter opens the
pages. With new files it asks again, last time's answers suggested.

## OPTIONS

`--lang sv|en`
:   The language of the questions. Default: the computer's, Swedish or
    else English. The pages themselves are in English.

## FILES

- `family.toml`, `notes/accessions.toml` in the data folder: written with a
  checksum in the first line. Once edited by hand they are the user's, and
  `sg start` leaves both alone; intake(1) then shows what a new file adds.
- `cache/intake/`: readable copies, as intake(1) makes them.
- `sg/start.toml`: every text it says, in both languages.

It asks nothing about raw DNA kits, shared-match exports or siblings:
those are set up by hand (`examples/family.example.toml`).

## SEE ALSO

intake(1), check(1), pipeline(1), serve(1), report(1),
docs/design/distribution.md (section 3).
