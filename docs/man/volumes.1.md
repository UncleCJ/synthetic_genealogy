# VOLUMES(1)

## NAME

sg volumes — the record volumes the tree's citations point at, and who is on the pages

## SYNOPSIS

    sg volumes [--wikidata] [--no-riksarkivet]
    sg volumes [--wikidata] [--no-riksarkivet] farm <farm name regex>
    sg volumes [--no-riksarkivet] home [<name regex>]

## DESCRIPTION

Reduces every citation in the tree to one row with a tier: `ra-full`
(Riksarkivet citation, or an Arkiv Digital reference with its volume),
`ra-link` (a viewer URL only), `mh-record` (MyHeritage household
examination), `mh-index` (other MyHeritage collections), `tree` (other
trees and sites), `plac-only` (a place and no citation). Rows are keyed by
volume (parish, series, volume); each cited person is classed against the
proband (ancestor, relative with branch, spouse of a relative, unlinked).
Parishes and farms are resolved through the gazetteer; a cited parish it
doesn't hold is filled from the national parish list
(`gazetteer/parish_names.tsv`), so the page knows the parishes of any
family's tree, not only the ones this gazetteer grew from. Errata are
applied last. How references and volumes are read: `docs/records.md`,
"References and volumes".

With no command it writes the files below and prints counts: rows per
tier, volumes and parishes, farms placed, errata applied, and Riksarkivet
links in image series with no full citation to name their volume.

**farm** *regex* prints one farm (case-insensitive match) across volumes:
per volume and page, who is on it and how they are related. Writes nothing.

**home** [*regex*] says where to look for each ancestor in their
parents' household at birth (with a regex: everyone whose label
matches, ancestor or not, and also those already placed). Per person: the
household books' birth parish when it differs from the tree's; `found:`
the household rows (own or a parent's) covering the birth year; else
`births` (the C volumes of the year) and `home` (the A I volume of the
year, or the first after it within 15 years), each with its viewer link,
and per farm to look at (birth place, the books' birth column, the
parents' nearest farms) the page others are cited at in that volume, or
the farm's page in neighbouring volumes. Ends with counts. Writes
nothing. How it reasons: `docs/records.md`, "The parental household at
birth".

## OPTIONS

`--wikidata` — also resolve parishes cited only by name on Wikidata
(slow; places.py).

`--no-riksarkivet` — skip Riksarkivet volume lookups. Without it, volumes
are looked up at Riksarkivet over the network, cached.

Parishes cited only as places can be named in `family.toml`:
`[volumes] parishes = ["..."]`.

## FILES

Reads the GEDCOM and `errata.toml` named by `family.toml`, the gazetteer
(`gazetteer/parishes.toml`, `places.toml`, `data/plac_map.toml`), the
national parish list (`gazetteer/parish_names.tsv`), and the web caches
(data.md, The shared store).

Writes to `data/output/`: `volume_refs.csv` (its fields: volume_refs(5)), `archives.html` (the Archives
view), `errata_report.md`, `archive_resolution.tsv` (per parish
name: the archive found for its named volumes and how, or why none, with
the citations it covers).

Without options, also `data/cache/volumes_run.pickle`: the rows, which
residences and geography read instead of rebuilding them while pipeline(1)'s
record of the volumes step is current (`volumes.shared_run`).

## ENVIRONMENT

`FAMILY_CONFIG` — another family's `family.toml` (and so its data folder).

## EXAMPLES

    sg volumes --no-riksarkivet
    sg volumes farm "Exempelby|Exempeltorp"
    sg volumes home
    sg volumes home "Anna Exempeldotter"

## BUGS

Not handled: Sveriges dödbok; a volume suffix as in
"Exempel_AIIa3-296" (kept as written).

## SEE ALSO

places(1), gazetteer(1), residences(1), errata(5), volume_refs(5), `docs/records.md`,
`homes.py` (the farm and home reports), `archivesview.py` (the page),
`docs/pipeline.md`
