# INTRO(1)

## NAME

intro — the tools run by hand, one page each

## DESCRIPTION

Every page here is for a command a person runs, as `sg TOOL` (`uv run sg
TOOL` outside the activated `.venv`; `sg` alone lists the tools). After
`--help` or an error, `sg` gives the tool's page as a GitHub URL at the
version that ran (`sg/common/version.py`). The pipeline's own steps
(painter … research) are described in `docs/pipeline.md`; the modules by
layer in `docs/architecture.md`.

| Page | Tool | What for |
|---|---|---|
| **Running and browsing** |||
| pipeline(1) | `sg pipeline` | the genetic chain, step by step, with a log |
| serve(1) | `sg serve` | browse `data/output` and the notes in a browser |
| backup(1) | `sg backup` | hand-kept private files: status and snapshots |
| site(1) | `sg site` | a build of the views for an audience, as a folder |
| taint(1) | `sg taint` | private names and kits in unpushed lines |
| branches(1) | `sg branches` | every branch and worktree: pushed, landed, open, uncommitted |
| commits(1) | `sg commits` | commit messages checked; the changelog from their trailers |
| doclint(1) | `sg doclint` | the docs kept to their shape: status, dates, budgets, links |
| start(1) | `sg start` | from a family's files to the pages, by questions in Swedish or English |
| intake(1) | `sg intake` | what is in input/; drafts of the accession register and family.toml |
| check(1) | `sg check` | the unlock map: what a family's files let it see, and the next file worth getting |
| report(1) | `sg report` | what went wrong and which files weren't recognised, as a text to email |
| rules(5) | `rules/*.toml`, `<data>/rules/` | rule packs: file formats and their column maps |
| **Research and views** |||
| research_log(1) | `sg research_log` | research entries: new, index, look up by position |
| match_view(1) | `sg match_view` | one match or a group, with kept reports |
| locus_view(1) | `sg locus_view` | everything at one chromosome position |
| ancestor_view(1) | `sg ancestor_view` | one ancestor: who shares their genome, and where |
| cluster_view(1) | `sg cluster_view` | the clusters: the index, and one cluster's page |
| gedcom_io(1) | `sg gedcom_io` | the tree read as a pedigree: people, lineage codes, relationships |
| **Editing the tree** (start at tree-edits(7)) |||
| tree_store(1) | `sg tree_store` | the store: imports, rebuilds, additions |
| store_query(1) | `sg store_query` | read-only questions to the store |
| errata(5) | `data/notes/errata.toml` | corrections and remarks on the master tree |
| **Three-sibling phasing** (`sg/vphase`) |||
| vphase(1) | `sg vphase` | demo, check kits' relationships, phase and name grandparents, standalone |
| vphase-files(5) | `sg/vphase/docs/man/vphase-files.5.md` | the tables the phasing reads and returns: raw kits, segments, relatives, claims |
| traits(1) | `sg traits` | which grandparent passed each trait allele down |
| **Records and places** |||
| places(1) | `sg places` | archive codes to Wikidata parishes |
| riksarkivet(1) | `sg riksarkivet` | one archive volume: years, pages, links |
| volumes(1) | `sg volumes` | citations to volumes, pages and farms |
| volume_refs(5) | `data/output/volume_refs.csv` | the archive references, one row each |
| other_trees(1) | `sg other_trees` | other people's trees holding ours: MyHeritage sites, WikiTree managers |
| gazetteer(1) | `sg gazetteer` | the public place list: build, show |
| geocode(1) | `sg geocode` | coordinates for gazetteer places |
| maplayers(1) | `sg maplayers` | old maps and aerial photos as layers in the geography view |
| residences(1) | `sg residences` | stays, gaps and moves from citations |
| deaths(1) | `sg deaths` | who may have died, the sources that would say so, and what we looked at |
| textfix(1) | `sg textfix` | repair damaged å/ä/ö: text, stdin or clipboard |
| fetch(1) | `sg fetch` | archive page images, cached (proof of concept) |
| shelf(1) | `sg shelf` | local shelf of cited volumes: covers, cited and index pages, read by Vision (lines, print) and TrOCR (handwriting) |
| rows(1) | `sg rows` | the cited people's rows on the shelf: moves and remarks (lyte, frejd, notes) |
| table(1) | `sg table` | printed register pages (A II a) on the shelf as tables, row by row |
| sweep(1) | `sg sweep` | a place's pages in whole volumes, from registers and page heads, read locally |

Sections as in Unix: (1) commands, (5) file formats, (7) overviews.

## ENVIRONMENT

`FAMILY_CONFIG` — another family's `family.toml`; most tools honour it.

## SEE ALSO

tree-edits(7), `docs/pipeline.md`, `docs/data.md`
