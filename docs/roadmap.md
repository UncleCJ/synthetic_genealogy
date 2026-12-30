# Roadmap

What is open, by waypoint: if an item is here, it is open. What landed is
in the [changelog](../CHANGELOG.md).

## Direction and waypoints

A direction, not a finish line. The evidence keeps accumulating: DNA is
carried by the living and by every new generation, and the archives hold a
wealth of records waiting to be read. The project turns what the family
still carries into meaning: who our ancestors were, where they lived, how
we are related, each claim with its evidence and its doubt.

What draws us to genealogy is also what keeps the work going: curiosity
about the people, a puzzle solved, a relative found. So each step should
aim to result in something we can see and enjoy.

The **commons**, where the direction leads beyond one family: a public
layer of assertions shared between families, after the Underlay. Each
assertion is signed by its author and nobody edits another's; trust is
each reader's own (the evaluation layer), and so is scope: a family's tree
is a view, a rule over the graph and its own private assertions (the
maintainer's: descendants of a couple, their spouses, the spouses'
ancestors on request, never those ancestors' other descendants), not a
site with walls and an editor. Persons in different trees are joined by
`same_as` assertions that can be retracted, never merged; nothing assumes
one tree holds everyone. Shared first is what is already neutral between
families: archive pages and their readings, places, then people long dead.
Pulling another's commons is an accession, so it can be retracted or re-
weighted whole. Why: a vendor's family site bundles storage, authority and
scope, and so needs an owner who pays, an editor who polices and walls
that relatives in-law cannot see; Geni's one merged profile per person
makes edit wars. DNA and who matches whom stay out (decisions.md).

Waypoints, in order:

1. One codebase on shared concepts (now).
2. A lens in place: one person or one match, seen and used (next).
3. A second family runs it unchanged.
4. A genealogist who isn't us follows one documented route, from a GEDCOM
   and a few kits to the lenses.
5. The big questions answered with it, the contested paternity first.

The test for any task: does it bring the next waypoint closer? If not, it
is parked, not dropped. Confusion and fragmentation are what the
direction avoids; the ways of working ([working.md](working.md)) keep them
off.

## Now: waypoint 1, one codebase

Every module reads received or hand-kept state and writes only rebuilt
state; evidence is assertions of one shape, phasing a belief, not a step
(concepts.md).

- Errata, store edits and research entries read as assertions
  ([#2](https://github.com/UncleCJ/synthetic_genealogy/issues/2)); a new
  tree accession compared by meaning, its dropped claims retracted
  ([design/assertions.md](design/assertions.md)); store person ids never
  reused; a citation's raw text kept, its reading an inferred assertion.
- `intervals.IntervalSet` in use (it has no caller yet); per-copy sets
  once the copy model's beliefs settle.
- FTDNA ICW lists in the shared-match graph (FTDNA keys are names).
- A pipeline driven by the data available: steps declare needs and skip
  with the reason (partly built; unchecked for a family without a
  painting); `--without <person>`; a fixed-point loop instead of two runs.
- The records tools (`volumes`, `gazetteer build`, `geocode places`,
  `residences`) as pipeline steps; then one parish rule instead of two
  (`volumes.normalise`, `Gazetteer.parish_rule`).
- Refactoring, behaviour unchanged: the fold JS, loader, nav CSS and the
  HTML of `match_view`, `locus_view` and `places_rules` into
  `sg/views/pages/`; `serve.py`'s output descriptions from the writing
  step; the showcase check through identity; `research/README.md` to
  `docs/research-log.md`.
- A synthetic family in the repo for `sg baseline` to run on (`vphase
  synth` kits, a tree, `family.toml`; `tests/test_first_run.py` starts it).
- Errors and speed seen: `ty check sg` in CI for wrong calls and missing
  imports; Wikidata's error answers kept out of the cache; `locus_view`
  warning of an AutoCluster run it can't read; a match report without a tree
  still listing research entries; a table page sending the whole table as
  JSON, tens of MB.
- The 7 cM decision, which no code applies: measured
  (`experiments/short_segments.py`), the cut belongs at placement, not in
  the evidence — reword or apply it. Man pages, none written: `baseline`,
  `edges`, `gedcom_audit`, `showcase`.
- Orphans, to use or drop: `register_ocr/extract.py`, `find.py`; uncalled
  `mh_match_id`, `mh_match_in`, `key_strength`, `from_ahnentafel`,
  `one_per_group`, `set_person` (and their lines in vulture's ignore list).
- Ways of working: one output per branch, one server listing them, an
  `.envrc` per worktree ([design/branch-outputs.md](design/branch-outputs.md)).
- vphase ([UncleCJ/vphase](https://github.com/UncleCJ/vphase)): the 15
  tree-linked relatives who disagree with the others' painting, to review;
  which painting is right where only the mother's kit would tell; weak
  sides on chromosomes with few claims; GitHub Pages from its docs/.

## Next: waypoint 2, a lens in place

What exists: [views.md](views.md); the designs:
[design/views.md](design/views.md). In order:

1. The missing Family → Genome links per person with linked matches.
2. Back and forward as undo in Geography and Archives.
3. Place precision as dot or ring; marriages drawn once.
4. The work list: events without a source, dates against a cited record.
5. The link builder in `viewkit.py`; the pages' own links onto `linkTo`.
6. How the views get their data, decided with the rule parser as its
   first test: a shared people table loaded by every page.
7. One rule parser (Python, its JS twin, `sg store_query select`) and
   steps and loose ends as rebuilt tables.
8. The genome lens's ancestor focus as templates, with a link from the family
   page; then match and locus focus — the ancestor's own report, the grouping and the match report's table built, the lens not ([design/genome-lens.md](design/genome-lens.md), [design/stretch-groups.md](design/stretch-groups.md), [design/people.md](design/people.md)).

Also for this waypoint:

- The archive shelf as an optional pipeline step: new references found,
  downloaded and read within a time budget; `register_ocr/` becomes
  `sg/shelf/` first ([design/shelf-step.md](design/shelf-step.md)).
- The pages conceptually aligned: what is only listed in `outputs.html`
  (DNA Painter exports, reports, tables) gets a page, a place in one or
  stays listed ([design/distribution.md](design/distribution.md), "One home
  model"). Research notes stay generic Markdown pages, given the menu and
  links both ways with the people, matches and places they name.
- Browsing by cluster, not by match: built as cluster_view(1), the index and the cluster page, with the index also cut to one ancestor on their own page; what is left is naming the ancestor behind a footprint ([design/cluster-footprint.md](design/cluster-footprint.md)).
- Focus selection's rest: named selections, selections on other pages,
  descent rules, steps summed per parish pair, loose ends in Archives and
  the work list.
- Geography: time as a control, a place card, its focus and facets
  against the lens model, an archives panel, the family branch as a
  drill-down.
- Old maps: Generalstabskartan, häradsekonomiska and laga skifte maps by
  control points; historical orthophotos through serve.py; more farms'
  old maps placed; the chosen layers in the address (maplayers(1)).
- The family page: the person as a life narrative, references tied to
  the claims they support, the union web at a date, relation evidence
  for marriages, the context of a life, the tree on a time axis, match
  counts on the pedigree as an overlay leading into the match list.
- Archives that are not parishes: census, court, tax and military
  creators kept apart from the parish list, their volumes found at
  Riksarkivet (`sg gazetteer creators` began the table); the general
  series scheme in `riksarkivet.series_name` (archive-sources.md).
- Where to look and what points here: a match or cluster → parishes and
  volumes, a parish → its matches
  ([design/match-geography.md](design/match-geography.md)); then a
  stricter test before any pipeline step.
- The ancestor a match points at (`deep_labels --rank`, genetics.md): the
  answer is the third letter, the branch reported as what placement
  already knew (decisions.md). A second family puts its use below
  placement's threshold, where the copy model abstains for want of a
  sibling model, and reads level 2 as well as level 3. Open: the margin,
  held out; whether the deep level earns its keep; then a view or step.
- Linking: Genome → Geography (a match's footprint), the shelf viewer →
  the people citing a page; every mark linking to its page.
- Shared by the views: references in one order, fading, errata as the
  master tree's to-do list, hand edits from the command line, a place
  search that lists people, architecture pictures for packaging.
- Deaths (deaths(1)): the work list as a kind in `worklistview.py`, so a
  person due a lookup is a loose end like any other; sources outside
  Sweden for the emigrant branches (SSDI, Find a Grave, the local
  obituary), which wait on places abroad having a hierarchy at all.
- Lineage colours: the open parts of the scheme in `lineage.py`.

## Waypoint 3: a second family runs it unchanged

- Kits described per person by lineage path, without child and mother roles
  or `kits.py`'s mother slot, so a grandparent's kit phases; the genome
  page choosing donors by their path from the proband.
- Sides from the copy model where it is sure but no tree link names one,
  and a confirmed identity: what the second family's held-out tests lack.
- Frames instead of one proband in the remaining places that take the
  proband as given (decisions.md, Frames).
- Declared endogamy: a branch-wide discount read from all its matches,
  steadier than the per-match one.
- Tree joins that try a compound surname's last word, reporting what
  that would newly join first.
- The sibling complement held to grandparent-level relatives, or
  asserting the disjunction.
- Data: run the readers on the remaining archived exports; chip overlap
  for the raw kits; a rerunnable manifest of the cloud archive.

## Waypoint 4: a genealogist follows one route

- Distribution ([design/distribution.md](design/distribution.md), open
  questions at its end): a zip per release, a data folder that survives
  upgrades; the report's rest (unmatched citations and places as masked
  values, opt-in examples), a start by double-click signed so that the
  systems don't warn; a first tagged release once two people, one of them
  on Windows, have come through start(1) unaided; the files a family lacks
  (raw kits, shared matches) asked for there. The unlock map left: what
  enriches a step without being needed (a parent's match list, source
  citations, network, OCR), which `NEEDS` does not say. Intake left: an
  xlsx's other sheets, PDFs read, saved pages answered with the export to
  get instead, one person's kits on two platforms drafted as one subject
  without start(1)'s questions, a kit with a match list alone kept in the
  register (start(1) asks each time whose it is, if its name doesn't say).
  Report left: JSON (a DNA Painter backup) named as such, not taken for a
  table. Surprises left: questions whose answers write a local rule pack,
  the assistant prompt, segment rows found in pasted text.
- Reading images off macOS (tentative, explore first): `ocr` and `vision`
  wrap on-device Apple Vision, so Windows and Linux get neither; the
  handwriting step runs on a downloaded model and should port as it stands.
  Does one portable engine cover what the stages need (text from a notice,
  boxes and tables from a page), or do they stay optional there?
- Swedish in the views ([views.md](views.md), "Language"), what is still
  English: the genome page's column help and drawing key, Geography's rule
  syntax and its errors, sentences the Python side writes into the data
  (the work list's tasks, why a segment has no side), and the pages
  outside the menu (outputs, review, match report, locus, place rules).
  The language answered in start(1) is not carried over to the pages.
- Help where the question arises, in the reader's language: a "?" beside a
  number, rule or column opens a short explanation, with a source link to
  the doc ([design/distribution.md](design/distribution.md), section 13).
  In order: (1) anchors that are the same in every language, on glossary
  terms too, and checked; (2) the glossary in Swedish, whose words
  `texts.toml` then uses, then what a user reads (README's way in, start(1),
  download guides), developers' docs staying English; (3) the "?" links,
  the genome page's column help first, English where no translation is.
  Settle first: which terms, one file per language or both in one, and
  how a translation fallen behind is noticed.
- Rule packs (rules(5)): citation readers as packs; formats for what
  `icw_io` reads; GEDCOM 7 told apart; FTDNA's match-list fields renamed
  to the entry fields; one platform name for packs and the register
  ("FamilyTreeDNA" against "FTDNA", which intake maps).
- The web client's per-source opt-in (`[network]`).
- Parts others could use, ranked: vphase (built for PyPI, to upload), the citation reader,
  the parish table and matcher, the segment readers, the app, `gedcom_audit`
  ([design/distribution.md](design/distribution.md), section 14); and `sg`
  for a newcomer: `--help` without `family.toml`, a wheel that says what it lacks.
- A family's export for its contributor; snapshot deltas; the public
  build on GitHub Pages kept current ([design/views.md](design/views.md)).

## Waypoint 5: the big questions

The contested paternity, first: a great-grandmother's father denied
paternity while acknowledging her older sisters.

1. Phase a sibling set of her descendants to grandparent level, anchored
   by known cousins; then her children's generation, to separate her two
   copies.
2. The sister test: the acknowledged sisters' descendants matching on
   both her copies (full sisters) or one (maternal half-sisters).
3. The match from the named man's family checked against its predicted
   copy and cousins.
4. A likelihood ratio for full versus half sisters, simulated jointly on
   the actual pedigree (Ped-sim, then msprime's fixed pedigree), and a
   hypothesis page weighing DNA and letters, and how many donors make it
   decisive.

The models, in order (the binding constraint is the observation model):

1. Vendor calibration from the donors' own pairs: the false-break rate,
   an end model and a per-donor artefact mask; nested FTDNA rows.
2. The deep-crossover test (two-way end clusters beyond the
   grandparents).
3. Per-segment nulls from the donor's own genome.
4. Interval emissions and a per-export observation model in the copy
   model.
5. Independence groups per cluster, so a match several sources name
   counts once; path reliability per letter.
6. The parish ranking scored by distribution distance
   ([design/match-geography.md](design/match-geography.md)).

Also: the copy model's recursive deduction for every grandparent and at
depth 4; deeper labels from confirmed deep identities; placement in two
halves; sparse regimes (genetics.md); sharpeners (the HMM for any n ≥ 2
siblings, an "at least half" sibling kind, relationship odds calibrated with
population IBD); pile-up masking in placement; the X chromosome model;
simulation on the actual pedigree to calibrate the judgement calls;
confidence in the DNA Painter round trip and GEDmatch validation from the
copy model's beliefs; `sg.vphase.labels.label()` replaced once the painting
is no longer the reference. Recruit donors on each line the paternity needs. And one question under all of them: whether a tree person, a placed match and an ancestor outlined only by evidence are one kind in three states, which would make the family and genome pages lenses over people ([design/people.md](design/people.md)).

## Parked

No waypoint is served yet; each comes back when one is.

- Places (records.md): congregations as entities
  ([design/congregations.md](design/congregations.md)); kommuner as a
  level of their own (draft: `claude/town-parts-wip`, in the old-branches bundle);
  historical counties and dioceses at a date, TORA for farms; places
  abroad and a country facet; the archives view without the hierarchy;
  a public reference layer (record types, dated units); the gazetteer
  proposals, person-level errata in `gedcom_io`, the gap volumes.
- Finnish church books and Finland's archives (archive-sources.md).
- Register OCR and the shelf's reading: volume structure as public facts,
  the volume layout made public, death books, the citation check, the
  review page, page tables, long-s errors, a virtual archive shelf, the
  guessed image for a page checked (uppslag versus pages). Write to
  Riksarkivet before anything beyond the citations.
- Other perspectives: farm history, coverage, the one-name study, who
  could test, who else researches, occupations, family statistics.
- Model ideas: consent as an assertion; parent slots as nodes; Allen's
  algebra with fuzzy ends; a panel's completeness from the accessions;
  sex-specific maps; a per-copy match-space view.
- Agents as scoped tasks: a bounded hypothesis whose findings come back
  as agent-sourced assertions into a review queue.
- From the 2026-11-23 review: value of information, the dyadic
  coordinate, code length as a unit, an inheritance-vector or ARG model.
- Hypotheses as computed objects; ideas from the 2020 gist not carried
  forward; a triage and group interface; an existing tool as host;
  Gramps or Wikibase as the store of record
  ([design/assertions.md](design/assertions.md)).
