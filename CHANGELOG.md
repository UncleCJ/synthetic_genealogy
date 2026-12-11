# Changelog

What the project gained, newest first, by the day each part came in. Later
changes to a part are noted under it (as `MM-DD:`) rather than listed again.
The commit log has the detail, the numbers and the why (`git log -i --grep
NAME`); what comes next is in [docs/roadmap.md](docs/roadmap.md).

## 2026-12-11

- **concepts.md, light enough to load always:** principles in brief and one
  line per core term (133 lines, was 499). Every term in full and the
  retired ones moved to `docs/glossary.md`, the decisions to
  `docs/decisions.md`, Related tools to the README. "How we work" went to
  the general ground rules (dotfiles), its repo-specific part to
  CLAUDE.md. The backup copies the two new files to the mailbox.

## 2026-12-09

- **The `sg` command** (`sg/cli.py`): every tool run by hand as `sg TOOL`,
  one name per man page (`sg` alone lists them). The runners (`pipeline`,
  `serve`, `backup`, `baseline`, `research_log`) moved into `sg/`, and the
  22 launchers left the top level; `uv sync` installs the package editable,
  so the command works from any folder.
- **This changelog**: what was done moved here out of the roadmap, which
  now keeps what is open.

## 2026-12-02

- **A uv project**: `pyproject.toml`, `uv.lock` and a direnv `.envrc`
  instead of requirements files. Checks in CI beside the tests: ruff
  (from 11-23), vulture for dead code, ty on the typed packages
  (`sg/common`, `sg/vphase`).
- **Fork-friendly**: CONTRIBUTING.md, issue forms, no pull requests for
  now.

## 2026-12-01

- **vphase** (`sg/vphase`): three-sibling phasing as a self-contained
  package with its own command, vphase(1) (`demo`, `synth`, `check`,
  `segments`, `relatives`, `run`): anchors from two file contracts
  (vphase-files(5)) and DNA Painter backups as claims, synthetic families
  with the truth, a relationship check from genotypes, match sorting, a
  self-contained report, slim vendor readers, GEDCOM to `relatives.csv`,
  held-out validation. Published the same day as
  [UncleCJ/vphase](https://github.com/UncleCJ/vphase) by `git subtree
  split`; `run --map` takes a genetic map. 12-02: stands as its own project
  (a README for people, a showcase, type hints); the mother is optional,
  the claims choosing each chromosome's side (on the maintainer's family
  89% like the painting made with her).

## 2026-11-29

- **Relation evidence** (`relations.py`): each parent link has a level
  (seen or conflict by hand, machine, cited, tree); the pedigree's parent
  lines fade with it, and the work list's `link` tasks cover the direct
  line.
- **Page tables**, table(1): printed register pages (A II a) on the shelf
  as tables, a row per name line, columns placed per volume. The same day:
  births parsed from the birth column, and birthplaces read as parishes
  (`Gazetteer.written_parish`).
- **Review page** (`sg serve`, `/review/`): tools write review queues,
  judged right, wrong or unsure by hand into `notes/reviews.tsv`; the first
  queue is the citation check's name lines.

## 2026-11-28

- **Citation check**, rows(1): does the shelf's page agree with the
  citation? One verdict a citation in `citations_read.tsv` (the person's
  line read, the farm only, unsure, not read), shown under each reference
  in the Family view; guessed images for pages no label names, pages
  counted by sides in volumes labelled one page an image. 11-29: a second
  look around half a labelled page; name matching blind to spelling, with
  name forms, abbreviations and patronymics.

## 2026-11-26

- **Other trees**, other_trees(1): one row per other tree holding our
  people (MyHeritage sites, WikiTree managers, the DNA match keeping a
  site), and on the family page the trees holding the person in focus.

## 2026-11-23

- **Package layout**: the library in `sg/`, a subpackage per layer
  (common, readers, genetics, records, store, views), with launchers at
  the top level for the tools run by hand (replaced 12-09 by `sg`). The
  view pages' HTML and JS moved out of Python strings into
  `sg/views/pages/`, their shared parts into `viewkit.py`; `volumes.py`
  split (`lineage.kinship`, `archivesview.py`, `homes.py`); long functions
  read as outlines, held there by ruff's size limits.
- **Focus selection** in Geography: people by rule, `sel=` (only them) and
  `mark=` (them in colour, the rest faded), from `pages/shared/rules.js`:
  born, died, married, lived or any event at a place or in a year span,
  lineage code, relationship, surname, name; `!` negates, `a|b` either.
- **Life path, steps and loose ends** (`lifepath.py`): the dated points of
  a life in order, steps between them with distance and years, and loose
  ends where a path stops without a death, ranked by a later household
  volume citing the person or their household. Step labels say where the
  family was (back, born, parents, ageing parent, kin, near, together,
  following).
- **Context of a life** on the family page: the moves from the life path,
  relatives' moves and weddings, grandparents living at the birth and left
  at each death, remarks and household roles read from the rows.
- **Rows**, rows(1): the cited people's rows on the shelf, read from the
  line files without images: moves, remarks (lyte, frejd, flagged words)
  and the clerk's titles (son, piga, undantag …).
- **The nav bar carries the focus** (`pages/shared/links.js`): a person on
  Family opens Geography on their path, Archives on their references,
  Genome on their code.
- **Work list** (`worklist.html`): loose ends, errata by their state
  against the current export, age checks, unresolved places, empty parent
  slots and stay gaps, person by person.
- **One archive shelf for two families**: the shelf tools take the family
  from `FAMILY_CONFIG`.

## 2026-11-18

- **`shelf rush`**: one image now from a viewer URL (manifest, full image,
  Vision), stored as the regular passes store them.

## 2026-11-17

- **Map layers**, maplayers(1): dated old maps and aerial photos under
  Geography's events.
- **Sweep**, sweep(1): a place's pages in whole volumes, found from farm
  registers and page heads and read locally.
- **Ruled forms** (`register_ocr/cells.py`): one reader that cuts a
  register form into cells, columns named by the printed headers.
- **Riksarkivet's terms** (Public Domain Mark, CC0, the 110-year line, rate
  limits) written into records.md and the OCR README.

## 2026-11-16

- **textfix**, textfix(1): repairs damaged å/ä/ö from arguments, stdin or
  the clipboard.
- **Record series beyond the parish books** (docs/archive-sources.md): tax,
  courts, property, soldiers, and how to reach them.
- **`volumes home`**: where to find a person in their parents' household at
  birth.

## 2026-11-15

- **Archive shelf**, shelf(1): cited Riksarkivet volumes kept locally
  (manifests, covers, cited and index pages, thumbnails), read by Apple
  Vision and Riksarkivet's TrOCR handwriting model; `sg serve` pages
  through them, and Archives and Family link ⌂ to held images. 11-16:
  front matter scouted small and classed offline. 11-17: the page number
  written on each image beside Riksarkivet's label; citations by page
  number alone. 12-01: refreshes faster (no retries on client errors,
  greedy TrOCR). 12-02: two passes, Vision for lines and print, TrOCR for
  handwriting. 12-03: one Vision build, cached by source hash.

## 2026-11-14

- **Man pages** for every tool run by hand, in `docs/man/`, indexed by
  intro(1); tree edits from the command line (`tree_store` subcommands,
  tree-edits(7)).
- **Lenses and pages** (docs/lenses.md): focus, lens, page, overlay; the
  genome lens designed on paper.
- **Genome page** (`genome.html`), donor focus: the copy model's blocks per
  copy, faded by certainty, with dissents and counts. 11-15: the donor's
  match list leads, filters in the column heads, match entries, folded
  chromosomes.
- **Register OCR**: a proof of concept on page headers, farm index and
  names (`register_ocr/`, moved out of `experiments/` 12-02).
- **Readers**: FTDNA tables pasted from its web pages read like the
  exports.

## 2026-11-13

- **Family page** (`family.html`): one person in focus, pedigree, close
  family, unions, life events and references, the person's errata applied;
  how the focus is related, household lifelines. 11-14: the pedigree grows
  upward, descendants below, folding like the family rows. 11-16: notes and
  added sources. 11-17: one reference row per volume and page; hints from
  the archive shelf.
- **Lineage colours**: one hue scheme for every view, a sector of the wheel
  per code. 11-14: shares by generation, lightness by depth.
- **Spelling-folded searches** in Family and Archives.
- **Views carry their data gzipped**; plain files work, Geography asks for a
  server.
- **The golden path**: the roadmap's direction and waypoints.

## 2026-11-12

- **Donor** (data donor) replaces tester throughout; accession, panel,
  linked match, crossover and breakpoint in the glossary.
- **docs/genetics.md and docs/records.md**: how the genetics and the
  records work.
- **Interval sets** (`intervals.IntervalSet`) per chromosome; stays and
  volume years as runs on the interval type.
- **Riksarkivet**: archive inventories, page spans, catalogue links, free
  image links. **Places abroad**: one country list, no Swedish rules
  outside Sweden.

## 2026-11-11

- **Archives page** (`archives.html`) beside Geography; the People view
  dropped.
- **One reference reader**: Riksarkivet, Arkiv Digital and MyHeritage
  labels, image links. 11-26: MyHeritage's English labels; copies of one
  citation marked (`same_as`).
- **Parishes from the full list** (Wikidata), with short and old forms of
  parishes and regions.
- **Recursive deduction**: a grandparent's own copies split
  (`grandparent_copies`), on the simulator, then on real data.
- **Deep labels**: great-grandparent coverage, claims and dissents, and a
  deep painting; the name-joined matches worth confirming first.
- **`store_query`**, store_query(1): quick read-only questions to the
  tree store.
- **`edges`**: where things change along a chromosome, as terse text.
- **How we work** in concepts.md.

## 2026-11-10

- **Foundations**: an interval type with a genetic map, a pedigree
  simulator (`simulate.py`), identity and lineage helpers, an output
  baseline (`baseline.py`), a reproducible pipeline.
- **Assertions in one shape**, hand-kept ones in
  `notes/assertions.toml`; tree-link lineage kept at full depth.
- **The store as hub**: the genetics steps pass their tables through
  `tree.sqlite`.
- **Copy model**: a fuzzy belief per stretch of each copy about its
  ancestor, from one donor's lineage claims; segment ends as crossover
  votes, phased siblings, calibration; placement reads it by default, the
  painting is the check. 11-11: distinctive surnames count as confirmed
  joins.
- **Phasing anchored by documented relatives and tree links**, on the
  HapMap II GRCh37 map; DNA Painter paintings become a held-out check.
- **Place recognition rules** as a browsable page (`places_rules.html`).
- **Docs**: a project-page README, `docs/` (concepts, architecture,
  roadmap, pipeline, data, privacy workflow), `examples/`, MIT licence,
  the MyHeritage download cheat sheet.

## 2026-11-09

- **Pipeline**, pipeline(1): the chain in order with a step log, smoke
  tests first. 11-11: `--keep-going`, a tree step. 12-01: a step runs only
  when what it read last time changed (`stepdeps`); a full run 36 → 8 min.
- **Records tools**: places to Wikidata parishes through Riksarkivet's
  archive codes, record volumes, the gazetteer, errata, residence
  histories aggregated into stays.
- **Tree store**, tree_store(1): the family tree and the genetics in one
  SQLite store, GEDCOM in and out, edits with provenance. 11-16: citations
  and edits survive people re-entered upstream.
- **Geography page** (`geography.html`): geocoded places and life paths on a
  map. Refined through 11-15 (person first, facets, branches); 11-27: "find
  on map" through OpenStreetMap.
- **Match report** (match_view(1)) and **locus view** (locus_view(1)).
  11-11: verified paths, relationship odds, kept reports.
- **Placement checks**: shared matches (ICW) against the placement;
  sibling consistency with short outvoted blocks corrected; GEDmatch
  one-to-one validation; DNA Painter export of the computed painting.
- **Prospects**: close matches not in the tree, with side and branch hints.
  11-26: no AutoCluster run needed.
- **Confirmed identities** and expected against observed cM, kinship over
  all paths.
- **GEDCOM audit**: diffs and redundancy between tree exports. 11-14: a
  match's tree against ours; children perhaps under the wrong union.
  11-16: successors for re-entered people.
- **Data folder by kind** (input, notes, output, cache, store); **`serve`**
  to browse outputs; **`backup`** status and snapshots. 11-10: `--lan`,
  backups per `FAMILY_CONFIG`.
- **Showcase**: pseudonymised screenshots of the views for the README.

## 2026-11-08

- **Visual phasing** of three siblings, labelled by a parent's kit and DNA
  Painter assertions.
- **Placement** of FTDNA and MyHeritage matches on grandparents, reading
  one-to-many exports as partial lists. Refined through 11-13: the mother's
  AutoCluster window as a match list, absence counted from 10 cM by
  first-seen date, sides from siblings or relatives at a known path.
- **GEDCOM reader**: lineage codes, descendants, relationships, matches by
  name.
- **Research log**, research_log(1): questions, hypotheses, segments and
  findings as entries.
- **Public and private changesets**: one `PRIVATE:` commit on the public
  history, a pre-push guard, parallel sessions with jj.

## 2021-05-29

- **First experiments**: segment data in pandas, a chromosome-browser
  heatmap, and the Synthetic Genealogy gist as the README.
