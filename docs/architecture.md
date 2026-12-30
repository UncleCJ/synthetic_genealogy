# Architecture

How the modules fit together, by layer; each tool's flags and files: [man/intro.1.md](man/intro.1.md).

```
  received (data/input/)            kept by hand (data/notes/, family.toml)
  exports, GEDCOM, raw kits,        errata, place map, anchors, identities,
  AutoCluster, DNA Painter          research entries, store edits
            \                          /
             v                        v
         readers  (ftdna_io, myheritage_io, gedcom_io, icw_io, ...)
            |                                   |
            v                                   v
   genetic chain                          records chain
   anchors -> phasing -> placement        places -> gazetteer -> volumes
   -> consistency -> shared matches       -> residences / stays
   -> exports, graph, prospects
            \                                   /
             v                                 v
        rebuilt (data/output/, data/cache/)  <---->  tree store (tree.sqlite)
        reports, tables, paintings, views
                         |
                         v
          sg serve (browse locally) · sg backup snapshot (read elsewhere)
```

The genetics steps pass their tables through the store (`outputs.py`):
each step writes its tables there (and a CSV in `data/output/` as the
readable view), the next reads them from there, and the store's `artifact`
table says which step wrote what and when
(`python3 -m sg.common.outputs`). Lineage
and descent assertions from every source sit in one `assertion` table. The
tables are kept as reading their CSV gives them, so the move changed no
result. Hand-kept state stays in files and is never only in the store. The
tree, places and DNA tables of `tree_store` are imported from the GEDCOM,
the gazetteer and the pipeline's tables; the records tools don't go
through the store yet.

The library is the package `sg/`, one subpackage per section below:
`sg/common`, `sg/readers`, `sg/genetics` (with `simulate`), `sg/records`,
`sg/store`, `sg/views`, and `sg/vphase`; modules import each other as
`from sg.records import volumes`. Beside the subpackages sit the runners
(`start.py`, `pipeline.py`, `check.py`, `report.py`, `serve.py`, `backup.py`, `research_log.py`,
`baseline.py`) and `cli.py`, the `sg` command: `sg volumes home …` runs
`sg/records/volumes.py` (`sg` lists them). `uv sync` installs the package
editable into `.venv`, so the command and the imports work from any folder.
The pipeline runs its steps as modules (`python3 -m sg.genetics.copy_model`)
from the repository root. Module docstrings carry the details and caveats;
the code is meant to be read, and trusted only where a check says so.

## Setup and shared helpers (`sg/common`)

- `config.py`: loads `family.toml` (or `FAMILY_CONFIG`) and resolves file
  names into the data folder's layers, and the shared store's shelf and
  reference files (`shelf`, `reference`).
- `rules.py`: rule packs (rules(5)): loader, schemas, layers, self-test;
  the readers' column maps, and `identify`: which format a file is.
- `kits.py`: builds kit dicts (subject, sex, platform, date, segments, keys)
  from the segment lists in `family.toml`, including one-to-many files
  (`partial`) and earlier accessions.
- `family_filter.py`: recognises the family's own kits in match lists and
  paintings, by whole name or kit.
- `textfix.py`: repairs Swedish letters damaged by exports (mojibake, HTML entities).
- `stepdeps.py`: what a pipeline step read (files, listings, databases,
  its modules), traced with an audit hook, so pipeline.py skips a step whose
  inputs are unchanged.
- `atomic.py`: `write` replaces a file whole (temporary file, then rename).
- `status.py`: how a step says it warned (`warn`), does not apply (`skip`) or
  failed (`fail`, with what to do), how far it has come (`progress`, `Clock`),
  and how the pipeline reads that into the step's status.
- `web.py`: the one web client every fetching module uses: a User-Agent naming
  the project and its version, pacing per host (`PACE`), socket and
  whole-download timeouts, retries with back-off for lost connections, 408, 429
  and 5xx; `get`, `get_json`, `sparql`; with `SG_OFFLINE=1` it asks nothing and
  counts what was left. Public answers are kept by `webcache.py`, one copy in
  the shared store. It counts requests, retries, bytes and waiting per host, and
  says them as `web: ` lines on stderr when the process exits; the pipeline
  reads them into BUILD.json.
- `version.py`: which code made a build (commit, branch, tag, dirty,
  pushed), for `BUILD.json`, and `source_url`: a GitHub link to a file, a
  heading, a code symbol (its line found with `ast`) or a man page,
  pinned to the commit when GitHub has it, else to main. A
  target that does not resolve raises, so a wrong link fails its build.
- `intervals.py`: one interval vocabulary for segments and life events: overlap, union,
  Jaccard and bins on bp, and interval sets per chromosome; a genetic map for bp↔cM
  (`sg.vphase.intervals.GeneticMap`, read from a HapMap, Bherer or PLINK file,
  flat 1 cM/Mb without one; `load(cfg)` here adds `[genetic_map]`); fuzzy year spans from
  GEDCOM dates; runs that keep the items behind them (stays, volume years).
- `identity.py`: the keys rows are joined on (one name key, MyHeritage
  kit ids, the tree's MH ids) and how strong each is; `successors.tsv`,
  which old MH id is now which, followed by errata, store edits and identities.
- `lineage.py`: lineage codes and Ahnentafel numbers, common prefixes, the
  grandparent-couple split, the one colour scheme every view uses
  (a hue sector per code; `css_vars` for the pages), and `kinship`: everyone
  classed against the proband (ancestor, relative with branch, spouse of a
  relative, unlinked).
- `assertions.py`: lineage and descent assertions from every source in one
  shape, with an independence group (recorded; the model does not use it yet).
- `outputs.py`: the pipeline's tables through the store: `write` (store
  table plus CSV view), `read`, and which step wrote what.

## Readers (`sg/readers`)

- `references.py`: archive references in free text, one shape from named
  readers (Riksarkivet citations, also led by the code; Arkiv Digital;
  MyHeritage book labels; image links). `volumes` reads them in source
  citations, notes, addresses and event values.
- `intake.py`: `input/` identified by content; drafts register and family.toml.
  `surprises.py` describes what no format identifies, values masked.
- `ftdna_io.py`: FamilyTreeDNA Family Finder match lists and chromosome
  browser exports, and older pastes of the same tables.
- `myheritage_io.py`: MyHeritage segment lists, bulk and the
  selective one-to-many captures, triangulated rows kept apart.
- `dnapainter_io.py`: DNA Painter backups as segment-origin assertions.
- `gedmatch_io.py`: saved GEDmatch one-to-one pages, to check the phasing.
- `icw_io.py`: shared-match evidence (AutoCluster CSVs, Gephi files, and
  lists filtered to one match) as one table of links, and how dense.
- `gedcom_io.py`: a GEDCOM 5.5.1 tree (Gramps or raw MyHeritage) with
  lineage codes, kinship over all paths (identical twins included) and
  confirmed identity links. People with no family link to the proband
  (hypothesis islands) are left out unless `[gedcom] keep_unlinked`.
- `gedcom_audit.py`: diff two tree exports, and find people deleted and
  entered again under a new id (`successors`); look for redundancy in one,
  children perhaps under the wrong union (by dates and ages), possible
  duplicate people, scored (`duplicates`), and dates that cannot all be
  right (`incoherent`); `audit --report` writes them as a checklist;
  `cross`, a match's tree against ours (the same ancestor in both, the
  closest per line, with the relationship it implies; parishes and
  surnames both hold).

## Genetics (`sg/genetics`)

- `documented_anchors.py`: documented relatives and tree links as weighted
  lineage assertions.
- `phasing_labels.py`: the project's run of `sg/vphase`: kits, map,
  shared-segment evidence and anchors in, phasing tables out.
- `match_placement.py`: places children's and the mother's match segments:
  the side (mother's list, containment, phased siblings, relatives at a known
  path, matches the tree places), then the grandparent from the copy model or
  the painting (`[placement] method`; [rules](genetics.md#placement)).
- `revelations.py`: the placement over every export; tables and report.
- `sibling_consistency.py`: segments siblings share sit on one copy.
- `icw_phasing.py`: shared-match votes against the placement, couples by side.
- `match_graph.py`: one merged shared-match graph from several runs, support
  as reported / observable.
- `copy_model.py`: per donor (or phased sibling set), a belief along each
  copy about which ancestor it came from, to great-grandparent depth, from
  lineage assertions; leave-one-out verdicts; placement through it (`place`),
  against `copy_model_placement.md` ([genetics.md](genetics.md#the-copy-model)).
- `deep_labels.py`: the copy model's great-grandparent labels read back from
  its stored tables, by band, the assertions naming each; `--chrom` one chromosome,
  `--png` a deep painting, `--confirm` joins to confirm by hand.
- `grandparent_copies.py`: recursive deduction for one grandparent: her two
  copies split along the siblings' copy from her, the copy and sister tests
  (`--real <code> [--use-p] [--joint]`), `--others` (whom to ask next), and
  the end reasoning `stretch_groups` reuses: spots, their one-way reading and
  `EDGE_FLIP` ([genetics.md](genetics.md#recursive-deduction)). Simulator only.
- `stretch_groups.py`: who shares one stretch of one copy: spots, the stretches
  between them, membership with a weight, the abutting pairs that say two lines
  are apart ([design](design/stretch-groups.md)).
- `footprints.py`: that grouping with the match as the line: the stretches a set
  of matches share per donor, and `index`, a row per cluster, saturated runs refused ([design](design/cluster-footprint.md)).
- `traits.py`: trait painting: at the SNPs in `traits.tsv`, the allele on each
  grandparent's copy, from the raw kits and the phasing's grandparent segments
  (traits(1)). Depends on `sg/vphase`, kept outside it.
- `prospects.py`: close matches the tree doesn't explain yet.
- `relationship_check.py`: expected versus observed cM for confirmed
  relatives, and the band a name join is weighed against (`path_steps`,
  `contradicted`; `documented_anchors` drops what it contradicts; identities
  may sit `down` generations below a tree person), and WATO-style odds per
  relationship from simulated distributions (`simulate.relationship_cm`,
  shipped beside it).

## Three-sibling phasing (`sg/vphase`)

Self-contained, so it can be split out as its own package: it imports
only numpy, pandas, matplotlib and its own modules (relatively), a rule
`tests/test_vphase.py` checks. The rest of `sg` may import it, never the
reverse; inputs come as DataFrames or paths, the map as anything with
`.cm(chrom, positions)`, colours and names as arguments.

- `model.py`: raw genotype files, and the inheritance-vector HMM over three
  siblings, with a parent (if given) in the emissions and sibling-shared segments as
  soft evidence.
- `anchors.py`: relatives of known lineage (`relatives.csv`) and segment
  lists (`segments.csv`) as lineage claims; `documented_anchors` uses its
  rules.
- `dnapainter.py`: DNA Painter backups as lineage claims (`dnapainter_io`
  adds the close-family filter).
- `labels.py`: names the anonymous sides and grandparents from the parent
  and lineage claims, judged leave-one-out.
- `plot.py`: the grandparent painting.
- `lineage.py`, `intervals.py`: lineage codes and segment overlap, imported
  back by `sg.common.lineage` and `sg.common.intervals`.
- `synth.py`: synthetic families with the truth kept (kits, relatives,
  segments); `check.py`: relationships from genotypes (KING-robust kinship,
  IBS0) before a run.
- `place.py`: match sorting, side from the mother's segments, grandparent
  from the painting (a slim form of `match_placement`); `report.py`: one
  self-contained HTML page; `dnapainter.py` also writes backups.
- `readers.py`: vendors' segment exports and GEDmatch one-to-one pages as
  `segments.csv` rows; `gedcom.py`: a GEDCOM tree and linked matches as
  `relatives.csv` (same lineages as `lineage.kinship` on the maintainer's tree);
  `validate.py`: held-out relatives and GEDmatch agreement
  (`gedmatch_io` imports it back).
- `cli.py`: the standalone command, [vphase(1)](../sg/vphase/docs/man/vphase.1.md).
- For the split-out repository, inside the folder: README.md (the method,
  moved from genetics.md), CLAUDE.md, LICENSE, pyproject.toml (the folder
  is the package `vphase`), ruff.toml, .gitignore, hooks/pre-push,
  .github/workflows (inert here), notebooks/ (jupytext `.py`, run in the
  tests), docs/ (man pages, and the showcase that `docs/showcase.py` builds
  from the synthetic family: a painting for the README and the demo's
  report; relative links, so docs/ can be served as GitHub Pages). Published as [UncleCJ/vphase](https://github.com/UncleCJ/vphase);
  changes are made here, then the public repository is refreshed from
  pushed main (the split is deterministic, so it fast-forwards):

  ```bash
  git push git@github.com:UncleCJ/vphase.git \
      "$(git subtree split --prefix=sg/vphase origin/main)":refs/heads/main
  ```
  Tests in `sg/vphase/tests`, found through `tests/test_vphase.py`.

Its tables: [vphase-files(5)](../sg/vphase/docs/man/vphase-files.5.md).

## Places and records (`sg/records`)

- `places.py`: resolves the GEDCOM's place evidence to Wikidata parishes
  (by archive code, volume label, then name).
- `gazetteer.py`: the public gazetteer of parishes and farms
  ([gazetteer/README.md](../gazetteer/README.md)), its build and variant
  proposals, and the one resolver of whole place strings
  (`plac_parts`, `explain_plac`) that the store, the map and
  `places_rules` share, and the one country list (`country`: a string
  outside Sweden skips the Swedish rules and is geocoded by the store,
  at the country itself when nothing finer is found). A family whose parishes are not in it yet needs
  `sg gazetteer build --wikidata` once, or its places get no coordinates.
- `archive_match.py`: a named volume's parish -> its parish archive, from
  the parish list, namesakes told apart by the citation's county letter or
  the person's other parishes (`volumes.attach_volumes` asks it last).
- `parish_names.py`: every Swedish parish name from Wikidata
  (`gazetteer/parish_names.tsv`), indexed by the forms place strings use
  (suffix and genitive dropped, a town's congregation without its town,
  "Ö." for Östra, lost å/ä/ö), narrowed by a written county; towns and
  modern kommuner told apart from parishes. `volumes.normalise` reads
  parishes through it when the family's citations don't name them.
  Finland's parishes are its municipalities, current and former, with
  their old names (`gazetteer/parish_names_fi.tsv`, `build-fi`;
  `finnish().find`), read by `geocode.locality` for Finnish strings.
- `geonames.py`: villages, houses, and the hills and lakes villages are
  named after, from a GeoNames country dump fetched by hand into
  the web caches' `geonames/` (Finland, Sweden, Denmark), searched near
  a place already found (`geocode.nearby`).
- `place_hierarchy.py`: a place string shown with its whole hierarchy
  (detail, parish, town or kommun, landskap, län, a country other than
  Sweden), the levels it leaves out filled from what the tree's other
  strings say (two thirds of the votes), county letters, the parish list
  and län that lie in one landskap. Used by the geography view.
- `geocode.py`: coordinates for the gazetteer's places, at whatever
  precision the sources allow.
- `riksarkivet.py`: volume facts by reference code through Riksarkivet's
  open OAI-PMH service, read from each archive's whole inventory (one
  request): years, content note, page span, image series and count, the
  volume's catalogue (NAD) page; codes damaged in copying resolved
  against the inventory; free Riksarkivet links for citations, with the
  image a page is likely on when only the page is known.
- `volumes.py`: the research as it sits in the record volumes: parish
  books, pages, farms. Page strips run over the volume's own page span
  where Riksarkivet gives it; else over its images (the count from the
  shelf's manifest) when a citation's image is known, so a cited page
  sits at its image; else to the highest cited page.
- `other_trees.py`: other people's trees that hold ours, as pointers to
  genealogists: MyHeritage sites by the cited URL's site token, WikiTree
  profiles (walked from the proband's, then searched) and their managers.
- `homes.py`: from volumes' rows, one farm across volumes and the
  parental household at birth (`sg volumes farm|home`).
- `residences.py`: residence histories against the volumes, with the gap
  years and the volumes that would close them.
- `stays.py`: repeated residence entries aggregated into stays.
- `lifepath.py`: a person's life path from the located points, its steps
  (moves with distance, labelled by where relatives were: back home, to a
  parent, to kin, with or after a relative) and its loose end (no death recorded; the
  household volumes that would continue it).
- `deaths.py`: who may have died, and each look for a record (deaths(1)).
- `errata.py`: corrections kept beside the master tree, checked each run.
- `relations.py`: the evidence for each parent link (seen, conflict,
  machine, cited, tree) from `[[relation]]` and the citation check; shown
  as fading pedigree lines in the family page and as `link` tasks in the
  work list; `python3 -m sg.records.relations [--gen N] [code|id ...]`
  prints the levels per generation and the links named.

## Store (`sg/store`)

- `tree_store.py`: SQLite store for the tree and the genetics with equal
  standing; GEDCOM in and out; edits with origin, a readable log, and
  rebuild by replaying the edits.
- `place_store.py`: imports the gazetteer into the store and links events
  to places; towns and regions outside it are looked up online, cached per
  family in `cache/geocode_private.json` (`SG_OFFLINE=1`: only it).
- `store_query.py`: quick read-only questions to the store (`find <name>`,
  `person <name|id>` with parents, spouses, children and kits, `sql`).

## Views and exports (`sg/views`)

Pages made of lenses on one focus; what each page shows is in
[views.md](views.md).

- `familyview.py`: the family page (`family.html`), from the store and
  errata.toml; its, the genome's and the map's rows are named in `page_rows.py`.
- `geoview.py`: the map of events and records (`geography.html`).
- `archivesview.py`: the archives page (`archives.html`), from
  `volumes.py`'s rows.
- `worklistview.py`: the work list (`worklist.html`), written by the
  geography step.
- `genomeview.py`: the genome page, donor focus (`genome.html`).
- `match_view.py`: the match report, a chromosome browser and research
  report in one file (match_view(1)).
- `locus_view.py`: everyone sharing DNA at one locus (locus_view(1)).
- `ancestor_view.py`: one ancestor's page -- what the donors carry, who is placed there, the stretches those matches share, the clusters that land there (ancestor_view(1)).
- `cluster_view.py`: the cluster index, and one cluster's page -- its members, their footprint per copy, the pairs that part company (cluster_view(1)).
- `homeview.py`: the home page (`index.html`): search, and the views.
- `places_rules.py`: the place-recognition rules as a page (`places_rules.html`); `sg places_rules trace` troubleshoots.
- `review.py`: review queues and the judgements kept on them (serve(1), `/review/`).
- `viewkit.py`: what every page shares: nav row, data embedding,
  templates (`pages/<page>.html` and `.js`), and `pages/shared/` (dates,
  names, search folding, `links.js`; `texts.js`, `slakt.js` and
  `pages/texts.toml` for the language). Imports no page writer.
- `maplayers.py`, `mapmatch.py`: old maps and aerial photos placed under
  the geography view, and the deterministic half of matching an old map
  (maplayers(1)).
- `dnapainter_export.py`: the computed painting back as DNA Painter
  backups and PNGs.
- `edges.py`: where things change along a chromosome, as terse text.
- `showcase.py`: pseudonymised copies of the views and the README's
  screenshots, with a check for names and ids.

## Running it and the private side

- `cli.py`: the `sg` command, a table from tool name to module (or
  script, for `register_ocr/`), each run as `python3 -m` would.
- `pipeline.py`: runs the chain in order (smoke tests first) and logs each
  step, one file per run; `NEEDS` is what each step needs of family.toml.
- `start.py`: questions over intake, then the build; `check.py`: the unlock map (`NEEDS`, the holdings, the last BUILD.json).
- `serve.py`: `data/output` listed (`outputs.html`) with the research
  notes, read-only, on 127.0.0.1, home page at `/` ([data.md](data.md)).
- `backup.py`: `status` / `mark` for the hand-kept files, `snapshot` for a
  data export, a dated zip of the contributor's build ([privacy-workflow.md](privacy-workflow.md)).
- `public.py`: the public build's rule over the views' data: open
  people, placeholders (siblings, the proband's chain), later years
  dropped (the archives by each field's kind, `archivesview.FIELDS`),
  and `verify`; pure functions, applied by site.py.
- `taint.py`: tainted words (the families' names and kits) in lines added
  to the repository; run before committing and by the pre-push hook.
- `commits.py`: commit messages against the project's form (subject,
  width, trailers, tainted words; run by the commit-msg hook), and the
  changelog by ISO week from the `Changelog:` trailers.
- `branches.py`: every branch and worktree: pushed, landed, open, uncommitted. `doclint.py`: the docs kept to their shape.
- `site.py`: a build of the views for an audience (me, contributor,
  public) as a folder, and the rules that decide what each may see
  (licence, living, DNA) declared together; `backup snapshot` zips its
  contributor build ([data.md](data.md#audiences-and-the-shared-store)).
- `research_log.py`: checks research entries, writes the index, creates
  and looks up entries ([schema](../research/README.md)).
- `hooks/pre-push`: refuses private files, tainted lines and docs that fail doclint.
- `hooks/commit-msg`: checks each message's form (`sg commits check`).
- `simulate.py` (`sg/genetics`): drops DNA through a known pedigree and applies vendor-style
  detection (threshold, noisy ends, false segments), keeping the truth; the
  scenarios the tests and later the models are checked against. Reads
  Ped-sim's output too (`from_pedsim`), for sex-specific maps and
  interference.
- `register_ocr/`: the archive shelf and its readers, run by hand after
  an export, not pipeline steps: `shelf.py` fetches the cited volumes and
  reads them in two passes (Apple Vision for lines and print, TrOCR for
  handwriting), `rows.py` and `table.py` read the people's rows from the
  text (shelf(1), rows(1), table(1), sweep(1)); its README has the setup.
- `experiments/`: simulator runs and view mockups to rerun and learn
  from, not pipeline steps (genetics.md "Sparse regimes", design/views.md).
- `baseline.py`: freezes the output tables and diffs a later run against
  them, so a refactor that should change nothing can show that it doesn't.
- `tests/`: unit tests on synthetic data only, so they run without private
  files (and in CI).
