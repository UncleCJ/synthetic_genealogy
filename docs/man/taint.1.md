# taint(1)

## NAME

sg taint — private names and kit ids in lines about to reach the public repository

## SYNOPSIS

    sg taint [BASE [TIP]]
    sg taint --all

## DESCRIPTION

Reads the **tainted words** of every family sharing the store (the data
folders in the shelf's `families.txt`, or the loaded family alone): the
whole names and kits in family.toml's `[match_filter]` (`family_names`,
`close_family`, `family_kits`), each person's `display` name and `ftdna`
kit, and the lines of each family's `notes/taint.txt`. It then looks for
them in the lines added since *BASE* (default `origin/main`): to *TIP*, or
else in the working tree, untracked files included. A hit prints
`path:line: tainted: word` and exits 1.

Matching ignores case, GEDCOM slashes and spacing, and goes by whole words
of at least four letters, so a common surname alone (Andersson) or a given
name alone passes and a person's name does not. Add bare given names to
`notes/taint.txt` only where a context makes them identifying.

## OPTIONS

`--all` — every tracked file instead of a diff: an audit of what is public.

## FILES

`<data folder>/notes/taint.txt`: one name or word per line, `#` comments.
`!Name` marks a name public on purpose (the author's in LICENSE).

## SEE ALSO

docs/privacy-workflow.md ("Taint"), `hooks/pre-push`, backup(1).
