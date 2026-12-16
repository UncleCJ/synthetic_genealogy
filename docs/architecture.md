# Architecture

How the modules fit together. The ideas behind them: [concepts.md](concepts.md).
Each step in run order, with an anonymised run: [pipeline.md](pipeline.md).
Flags and files of each tool run by hand: [man/intro.1.md](man/intro.1.md).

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
(`pipeline.py`, `serve.py`, `backup.py`, `research_log.py`,
`baseline.py`) and `cli.py`, the `sg` command: `sg volumes home …` runs
`sg/records/volumes.py`, one name per man page (`sg` lists them). `uv
sync` installs the package editable into `.venv`, so the command and the
imports work from any folder. The pipeline runs its steps as modules
(`python3 -m sg.genetics.copy_model`) from the repository root. Module docstrings carry the
details and the caveats; the code is readable sketches, unvalidated unless
a check says so.

## Setup and shared helpers (`sg/common`)

- `config.py`: loads `family.toml` (or `FAMILY_CONFIG`) and resolves file
  names into the data folder's layers, and the shared store's shelf and
  reference files (`shelf`, `reference`).
- `kits.py`: builds kit dicts (subject, sex, platform, date, segments, keys)
  from the segment lists in `family.toml`, including one-to-many files
  (`partial`) and earlier accessions.
- `family_filter.py`: recognises the family's own kits in match lists and
  paintings, by whole name or kit.
- `textfix.py`: repairs Swedish letters damaged by vendor exports
  (mojibake, HTML entities).
- `stepdeps.py`: what a pipeline step read (files, listings, databases,
  its modules), traced with an audit hook, so pipeline.py skips a step whose
  inputs are unchanged.
- `status.py`: how a step says it warned (`warn`), does not apply (`skip`)
  or failed (`fail`, with what to do), and how the pipeline reads that into
  the step's status (ok, warned, skipped, failed).
- `web.py`: the one web client every fetching module uses: a User-Agent
  naming the project and its version, pacing per host (`PACE`), socket
  and whole-download timeouts, retries with back-off for lost
  connections, 408, 429 and 5xx; `get`, `get_json`, `sparql`. Caching
  stays with each caller. It counts requests, retries, bytes and waiting
  per host, and says them as `web: ` lines on stderr when the process
  exits; the pipeline reads them into BUILD.json.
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
- `ftdna_io.py`: FamilyTreeDNA Family Finder match lists and chromosome
  browser exports, or the same tables pasted from the web pages.
- `myheritage_io.py`: MyHeritage segment lists, bulk and the
  selective one-to-many captures, triangulated rows kept apart.
- `dnapainter_io.py`: DNA Painter profile backups as segment-origin
  assertions.
- `gedmatch_io.py`: saved GEDmatch one-to-one pages, used to check the
  phasing.
- `icw_io.py`: shared-match evidence (AutoCluster CSVs, Gephi files, FTDNA
  in-common-with lists) as one table of shared-match links.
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
  the side (mother's list, containment, phased siblings, relatives at a
  known path, matches the tree places), then the grandparent from the copy model or the painting
  (`[placement] method`). Rules: [genetics.md](genetics.md#placement).
- `revelations.py`: runs the placement over every export and writes the
  placed tables and the report.
- `sibling_consistency.py`: segments siblings share with a match must sit
  on the same copy; corrects short blocks.
- `icw_phasing.py`: shared-match votes against the segment placement;
  couple-level matches by side.
- `match_graph.py`: one merged shared-match graph from several runs, with
  support as reported / observable.
- `copy_model.py`: per donor (or phased sibling set), a belief along each
  copy about which ancestor it came from, to great-grandparent depth, from
  lineage assertions; leave-one-out verdicts; placement through it
  (`place`), compared with the painting in `copy_model_placement.md`
  ([genetics.md](genetics.md#the-copy-model)).
- `deep_labels.py`: the copy model's great-grandparent labels read back
  from its stored tables, by band, with the assertions naming each;
  `--chrom` one chromosome, `--png` a deep painting, `--confirm` the name
  joins worth confirming by hand.
- `grandparent_copies.py`: recursive deduction for one grandparent: her two
  copies split along the siblings' copy from her, the copy and sister
  tests (`--real <code> [--use-p] [--joint]`), and `--others`, whom to ask
  next ([genetics.md](genetics.md#recursive-deduction)). Checked on the
  simulator; real data too thin so far.
- `traits.py`: trait painting: at the SNPs in `traits.tsv`, the allele on
  each grandparent's copy, from the raw kits and the phasing's grandparent
  segments (traits(1)). Depends on `sg/vphase`, kept outside it.
- `prospects.py`: close matches the tree doesn't explain yet.
- `relationship_check.py`: expected versus observed cM for confirmed
  relatives, and the band a name join is weighed against (`path_steps`,
  `contradicted`; `documented_anchors` drops what it contradicts;
  identities may sit `down` generations below a tree person),
  and WATO-style odds per relationship from simulated distributions
  (`simulate.relationship_cm`, cached in `data/cache/`).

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
  `gazetteer/cache/geonames/` (git-ignored; Finland, Sweden, Denmark), searched near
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
  family in `cache/geocode_private.json` (`GEOCODE_OFFLINE=1`: the cache
  alone).
- `store_query.py`: quick read-only questions to the store (`find <name>`,
  `person <name|id>` with parents, spouses, children and kits, `sql`).

## Views and exports (`sg/views`)

Pages made of lenses on one focus ([lenses.md](lenses.md)).

- `dnapainter_export.py`: the computed painting back as DNA Painter
  backups and PNGs, each block with its support; codes written in each
  donor's own frame (`lineage.translate`), colours keyed to the ancestor.
- `match_view.py`: a match-centred chromosome browser and research report,
  with or without a research entry: for a confirmed identity, each donor's
  relationship, expected and observed cM, odds and whether the placement
  fits the path; without one, the indications (odds, placement, shared
  matches, namesakes in the tree, entries naming the match); then the
  ancestors involved as an Ahnentafel list with their unique record
  references (volume codes where Riksarkivet confirmed them; sources
  matching `[reports] hide_references` left out). `--md` writes the facts as compact Markdown; a kept report
  (`--report NAME`, `data/notes/reports/NAME.md`) adds a summary for an
  outside reader, written once, and regenerates with `--all-reports`.
- `locus_view.py`: everyone in the family who shares DNA at one locus,
  with a pile-up check.
- `edges.py`: where things change along a chromosome, as terse text:
  siblings' crossovers, the copy model's changes (ancestral breakpoints
  among them), and clusters of segment ends with what explains
  them; `--summary` ranks the unexplained ones genome-wide.
- `familyview.py`: the family page: one person in focus, pedigree four
  generations up with lineage codes and empty parent slots, close family,
  counts (events, citations, matches on path), how the focus is related to
  the proband, household lifelines on one time scale, descendants with
  lifelines below, and what is kept beside MyHeritage per person (errata
  notes and fixes, citations added in the store); reads the store and
  errata.toml.
- `genomeview.py`: the genome page, donor focus (`genome.html`): the
  donor's match list (every platform; the tree's link to each match, by
  hand or by name; placement; the copy model's verdicts) with filters in
  the column heads; the listed or selected matches' segments under the
  copies they come through, and as a list; the copies painted with the
  copy model's blocks for the proband and full siblings, faded from prior
  to sure, with counts per code against the expected share.
- `geoview.py`: the filterable map of events and records
  (`geography.html`); with the archives view (`archives.html`, written by
  `archivesview.py` from `volumes.py`'s rows) one pair of linked views whose state lives in the address
  bar. The geography step also writes the work list (`worklistview.py`,
  `worklist.html`): the errata, age checks, unresolved places, empty
  parent slots, stay gaps, loose ends and research-log entries as tasks,
  by what to do next or by generation.
- `review.py`: review queues (`output/review/*.tsv`, a tool's claims
  worth checking by eye) and the judgements kept on them
  (`notes/reviews.tsv`); serve.py's `/review/` page.
- `viewkit.py`: what every view page shares: the nav row (ending in a
  source link to the page's writer), the data embedding (`embed` packs a view's data into its page, gzipped; the
  page unpacks it on load), the templates (`template(page)`: `pages/<page>.html`
  with `pages/<page>.js` as its main script), and the JS for dates, names,
  search folding, offline-copy links and the links between views
  (`pages/shared/`; `links.js` builds each view's address from a focus
  and lets the nav bar carry it). Imports no page
  writer.
- `maplayers.py`: old maps and aerial photos from `data/input/maps`, cut to
  their frames and placed (`data/cache/maps`), drawn under the geography
  view's events with a layer switcher; and the 17th-century maps of the
  gazetteer's farms from the archive shelf: thumbnails per place for the
  popups, and a layer for each map with matched points
  (`gazetteer/oldmaps.toml`, an affine fit).
- `mapmatch.py`: the deterministic half of matching an old map: today's
  features from OpenStreetMap (cached in the shared store), named points
  (`tora:`, `osm:node/`, `osm:way/`, `cross:`), candidates around a place,
  and the check of a fit (misses, scale, turn, today's features drawn back
  onto the scan). Used by `maplayers.py`.
- `places_rules.py`: the place-recognition rules as a page
  (`places_rules.html`): every normalisation with live examples, then the
  family's hand rules and which rule resolved each place string in the tree.
  `sg places_rules trace <regex>` prints how matching place strings and
  citations are read by both parsers (volumes and gazetteer), for
  troubleshooting.
- `homeview.py`: the home page (`index.html`): a search over the tree's
  people and the cited parishes, each opening in the views that can show
  it through links.js's `linkTo`; the views with a line on each; a link to
  serve.py's list of outputs (`outputs.html`).
- `showcase.py`: pseudonymised copies of the views and the README's
  screenshots, with a check for names and ids.

## Running it and the private side

- `cli.py`: the `sg` command, a table from tool name to module (or
  script, for `register_ocr/`), each run as `python3 -m` would.
- `pipeline.py`: runs the chain in order (smoke tests first) and logs each
  step to `data/output/pipeline_log.md`, one file per run in
  `data/output/logs/`.
- `serve.py`: a list of `data/output` (`outputs.html`, plus the research
  notes, read-only), served on 127.0.0.1 with the home page at `/`
  ([data.md](data.md)).
- `backup.py`: `status` / `mark` for the hand-kept files, `snapshot` for a
  data export, a dated zip of the contributor's build ([privacy-workflow.md](privacy-workflow.md)).
- `public.py`: the public build's rule over the views' data: open
  people, placeholders (siblings, the proband's chain), later years
  dropped (the archives by each field's kind, `archivesview.FIELDS`),
  and `verify`; pure functions, applied by site.py.
- `taint.py`: tainted words (the families' names and kits) in lines added
  to the repository; run before committing and by the pre-push hook.
- `commits.py`: commit messages against the project's form (subject,
  width, the `Work:` and `Changelog:` trailers, tainted words), and the
  changelog by ISO week from the `Changelog:` trailers; run by the
  commit-msg hook.
- `site.py`: a build of the views for an audience (me, contributor,
  public) as a folder, and the rules that decide what each may see
  (licence, living, DNA) declared together; `backup snapshot` zips its
  contributor build ([data.md](data.md#audiences-and-the-shared-store)).
- `research_log.py`: checks research entries, writes the index, creates
  and looks up entries ([schema](../research/README.md)).
- `hooks/pre-push`: refuses to push private commits and tainted lines.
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
- `experiments/`: research sketches on the simulator, kept to rerun and
  learn from, not pipeline steps (genetics.md, "Sparse regimes").
- `baseline.py`: freezes the output tables and diffs a later run against
  them, so a refactor that should change nothing can show that it doesn't.
- `tests/`: unit tests on synthetic data only, so they run without private
  files (and in CI).
