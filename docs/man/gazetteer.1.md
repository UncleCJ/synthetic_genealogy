# GAZETTEER(1)

## NAME

sg gazetteer — the curated places file: seed it from the tree, look entries up

## SYNOPSIS

    sg gazetteer [build] [--wikidata]
    sg gazetteer creators [--offline]
    sg gazetteer creators --volumes [--offline] [<parish> ...]
    sg gazetteer show <regex>

## DESCRIPTION

The gazetteer holds the parishes, villages, farms and crofts the research
touches, as stable entities with spelling variants, apart from the tree.
MyHeritage stays master: its place strings are never edited, only resolved
to gazetteer entries on every run. How: `docs/records.md`, "Reading place
strings" and "Parishes, congregations and towns".

**build** (the default) reads the tree's rows (as volumes(1) does), adds
parishes and places of record, and fills empty fields. It never overwrites
or deletes. It repeats up to three passes until the files stop changing,
then saves both TOML files and writes the to-do list: looser matches
offered as variants, unresolved strings, unknown parishes. Accept a
proposal by adding the variant to the entry. Modern addresses are not
added to the public file. Set `checked = true` on an entry once looked at.

**creators** fills, for each parish, its record creators beside the
parish archive: `harad` (Wikidata: the parish's own härad or skeppslag,
or that of the socken it replaced), then `court` and `tax`, lists of
Riksarkivet reference codes of the archives whose caption names that
härad and a häradsrätt (joint courts included) or a fögderi (häradsskrivare,
kronofogde). Candidates found by name, not the full list: courts named
only by domsaga and fögderier named after another härad are missed. A
parish in two härader is reported and left for a person. Fill-only, like
build, and it needs no family data. `docs/archive-sources.md` says what
these archives hold.

**creators --volumes** lists, per härad (or only the parishes named),
each court and tax archive and its series that have images at
Riksarkivet: series code and title, imaged volumes of all, and the years
the imaged ones span ("`F II` Bouppteckningar och arvskiften: 46/105
imaged, 1690–1860"). Markdown on standard output; it writes nothing but
the caches. Inventories are cached in `riksarkivet_inventory.json`,
series titles in `riksarkivet.json`.

**show** *regex* prints the places whose id or variants match, and the
parishes whose name matches, with their fields.

Place ids are `Parish/Name`; rename by adding the old name as a variant.
One odd string is fixed in `data/plac_map.toml` (raw string to place id).

## OPTIONS

`--wikidata` — online: also ask Riksarkivet for a new parish's archive
code, then Wikidata for its item and coordinates (places.py; cached).
Without it no requests are made.

`--offline` — creators: from the cache only, no requests.

## FILES

Reads and writes `gazetteer/parishes.toml` and `gazetteer/places.toml`
(public). Reads `data/plac_map.toml` (private) and the GEDCOM from
`family.toml`. Writes `data/output/gazetteer_todo.md`. Answers cached in
the web caches (public; data.md, The shared store).

## ENVIRONMENT

`FAMILY_CONFIG` — another family's `family.toml` (the tree and the private
files; the public gazetteer is shared).

## EXAMPLES

    sg gazetteer build
    sg gazetteer build --wikidata
    sg gazetteer creators
    sg gazetteer creators --volumes Exempelby
    sg gazetteer show Exempelby

## SEE ALSO

geocode(1), places(1), volumes(1), `docs/records.md`, `docs/archive-sources.md`, `docs/pipeline.md`
