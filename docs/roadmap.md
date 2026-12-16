# Roadmap

What comes next, roughly in order: open items only, what was done is in
the [changelog](../CHANGELOG.md). Terms are explained in
[concepts.md](concepts.md); the current modules in
[architecture.md](architecture.md).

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

## 1. One coherent codebase

The unifying idea is already written down: the three kinds of state
(received, kept by hand, rebuilt). Every module should read received or
hand-kept state and write only rebuilt state. The guiding concept for the
genetics is **phasing as belief, not a step**: each donor has a copy
model, a fuzzy belief per stretch of each copy about which ancestor it came
from. It starts near blank, works with a single donor, and is sharpened by
whatever evidence exists. Evidence is assertions of one shape (subject,
assertion, interval, source, asserted_by, weight, date); tree links and DNA
Painter paintings have equal standing, weight follows evidence quality, and
one match counts once however many sources name it. Lineage paths are kept
at full depth, not truncated to two letters.

**Round 1: foundations** (the [changelog](../CHANGELOG.md), 2026-11-10).
Still open from it:

- reading errata, store edits and research entries as assertions
  ([#2](https://github.com/UncleCJ/synthetic_genealogy/issues/2)); a new
  tree accession compared with the last by meaning ([design/assertions.md](design/assertions.md)), with what the tree no longer
  says retracted rather than deleted, and the store's own person ids,
  never reused, with GEDCOM xrefs and vendor ids as keys of stated
  strength (`identity.py`); a citation's raw text kept as received and
  the reference reader's reading of it as an inferred assertion carrying
  the reader's version;
- interval sets: `intervals.IntervalSet` per chromosome (union,
  intersection, difference, bp and cM measure, longest stretch) exists,
  with no caller yet; the sibling-shared checks use `jaccard`; sets on one
  copy wait for the copy model's beliefs, and whether they are stored or
  recomputed is open;
- dropping the child/mother roles and the mother slot in `kits.py`
  (placement is built on them);
- FTDNA ICW lists in the shared-match graph (FTDNA keys are names);
- confidence in the DNA Painter round trip, and GEDmatch validation for any
  donor pair, from the copy model's beliefs.

**Round 2: the new core** ([genetics.md](genetics.md))

1. The copy model. Recursive deduction for one grandparent works on the
   simulator; on real data it waits for donors through her mother. Open:
   - deeper labels need confirmed identities on deep paths (`deep_labels.py
     --confirm` lists the joins worth confirming), or a footprint prior
     (section 8);
   - recursive deduction for every grandparent and at depth 4;
   - placement in two halves (side, then grandparent); `revelations` as
     runner, `match_placement` as library;
   - replacing `sg.vphase.labels.label()` once the painting is no longer
     needed as a reference;
   - sparse regimes (single donor, no parent or siblings; findings in
     genetics.md): `copy_model.match_branches`, a per-match branch
     posterior by joint path probability, for match reports and prospects
     only, never as assertions; absence from close relatives with a
     complete export as lineage assertions (the gap rule); a sparse
     scenario in the simulator, with `EVIDENCE` calibrated per regime;
     still to test: a half-sibling as phasing partner, an unknown
     half-sibling's side from sex-specific maps, coverage per added
     anchor, findings on genotype-level virtual kits, pedigree collapse;
   - absence from a mother's one-to-many file: later counted inside a
     complete panel, computed from the accessions (glossary.md, Scope and
     panel); MyHeritage gives no match dates.
2. A pipeline driven by the data available: steps declare needs and
   outputs and skip rather than fail; `--without <person>` runs for
   validation; an explicit fixed-point loop instead of running twice.
   Later at the level of assertions: a new one marks what was computed
   from it stale, what lacks inputs waits rather than fails, and the
   result does not depend on the order evidence arrived in. Today a
   family without a painting runs 15 of 22 steps with `--keep-going`; the
   rest lack data and should skip. Since 2026-12-16 steps declare their
   needs as parts of family.toml (raw kits, segment exports, a GEDCOM) and
   skip with the reason; whether that covers a family without a painting
   is unchecked. Step skipping (pipeline(1),
   `stepdeps`) does not see reads outside Python, uncached web answers,
   or a file only tested with exists().
   The shelf refresh after an export: TrOCR reads every line of a cited
   page, at about 25 s a page. Tried and dropped (2026-12-01): Vision
   alone (618 rows against TrOCR's 2 304), TrOCR on the name and birth
   columns only (1 600), skipping the printed header band (farm names are
   written there: 849 → 490 farm reads), fp16 on the Apple GPU (fails),
   larger batches (no gain).
3. Sharpeners: the HMM for any n ≥ 2 siblings with an optional parent; a
   twin-cousin or half-sibling kit; an "at least half" sibling kind
   (glossary.md) settled by shared cM and fully identical regions; sibling consistency as "same copy"
   links instead of a painting editor; a relatedness check for kits whose
   sharing doesn't fit their stated relationship; relationship odds
   calibrated against the Shared cM Project, with population IBD for
   distant relationships.

**Order for the genetics** (from a review of the models, 2026-11-23,
kept as a private doc): the binding constraint is the
observation model (what a vendor reports, given the true sharing), not
the inference model.

1. Vendor calibration from the donors' own pairs. A parent–child pair
   shares one copy end to end, so every interior break it reports is an
   artefact. A first look (one pair per vendor, four exports): MyHeritage
   reports one or two false breaks per parent–child genome, most of them
   mid-arm, where the centromere rule doesn't reach; FTDNA none. On a
   sibling pair both cover, totals agree within 0.2% but the segment
   structure differs; FTDNA's cM run 2–3.5% higher. Wanted, over every
   pair and both vendors: the false-break rate, an asymmetric end model
   and a per-donor artefact mask. With it, nested rows in the readers:
   FTDNA lists a close relative's fully identical region as a row inside
   the half-identical one, and `edges.py` takes every row as a segment,
   so it counts them twice and votes their ends as crossovers.
2. The deep-crossover test (two-way end clusters as crossovers beyond
   the grandparents), on candidates masked by 1, kill criteria as set.
3. Simulation-based inference for the contested paternity (sections 3
   and 9), in parallel: the sister test works at depths 1–3 and needs no
   deep crossovers, so it is the hedge if 2 fails.
4. Per-segment nulls from the donor's own genome: how common the donor's
   haplotype is over a segment, observable without the match's genome.
   Kill test: do the copy model's leave-one-out dissents and the
   painting's misses gather where the haplotype is common?
5. Interval emissions and a per-export observation model in the copy
   model (`END_CROSSOVER` is a fixed 0.5 today), measured by 1.
6. Independence groups per cluster, and path reliability per letter. Today
   the `group` column is recorded but unused (`one_per_group` is a sketch),
   so a match that several sources name counts once per source.
7. The parish ranking scored by distribution distance (section 8).

Open: whether the archive holds an FTDNA 2020 export at the 1 cM floor
(then the Build 36 lift-over matters); whether the mid-arm breaks are
dropouts, imputation holes or regional (a mask per donor, chip or
region); whether nested rows occur for distant matches too; how much
end-cluster evidence survives the mask (enough candidates for 2?).

**Round 3: the rest**

4. Pile-up masking in placement; the X chromosome model; the records
    tools (`volumes`, `gazetteer build`, `geocode places`, `residences`) as
    pipeline steps (places a build adds have no coordinates until
    `sg geocode places` runs, so their events sit on the parish point); a
    shared view helper for the HTML views; output descriptions in `serve.py`
    supplied by the writing step; the showcase check through the identity
    module.

    The views and their focus: section 2.

**Refactoring**, each step on its own and behaviour unchanged:

- Still in Python rather than `sg/views/pages/`: the generated fold JS,
  the loader, the nav CSS, and the HTML that `match_view`, `locus_view`
  and `places_rules` build in code.
- One parish rule instead of two (section 7), once the gazetteer is a
  pipeline step.
- `research/README.md` to `docs/research-log.md`, and the fallback in
  `research_log.py` dropped.

**vphase** (`sg/vphase`, published as
[UncleCJ/vphase](https://github.com/UncleCJ/vphase); architecture.md says
how to refresh it). Open: held out on the maintainer's data, 15 of the 78
tree-linked relatives mostly disagree with the others' painting, nearly
all deep name joins (a list to review); without the mother's kit, which
painting is right on chromosomes 1, 8, 15, 19 and 20; weak sides on
chromosomes with few claims, side swaps inside a chromosome that only her
kit shows, sorting matches without her list, the father's kit in her
place. Later, GitHub Pages from its docs/ (the demo report as a live
page).

**Ways of working** ([working.md](working.md), decisions.md 2026-12-15).
Message form and the changelog from trailers are built (`sg commits`, the
commit-msg hook). Open:

- one output per branch, one server listing them, atomic cache writes,
  an `.envrc` per worktree
  ([design/branch-outputs.md](design/branch-outputs.md)); `BUILD.json`
  is written beside the pipeline's output (pipeline(1)), without the
  kind of work, which the pipeline does not know;
- the docs cleanup ([design/docs-cleanup.md](design/docs-cleanup.md)):
  status out of every doc but this one, records.md and pipeline.md to how
  it works now, views in one place, decisions.md and this roadmap
  rewritten (by waypoint), the changelog by week, the two skills
  (`/close-week`, `/tend [area]` with `baseline.py` as the gnome's proof)
  and doclint, the line budgets that make pruning happen when writing;
- the first close: the week's changelog from `sg commits changelog`, and
  `week/YYYY-Www` tags on main (a proposed list of past weeks is kept
  outside the repository, for CJ to create).

## 2. Views: focus, lenses, links

What exists: [views.md](views.md). The designs and the detail of each
item: [design/views.md](design/views.md). Open:

- Focus selection, the rest: the rule parser's Python twin and `sg
  store_query select`; named selections; selections on other pages;
  descent rules; steps summed per parish pair; loose ends in Archives and
  the work list.
- Linking: the pages' own links move to `linkTo`; every mark links to its
  page; the missing links (Family → Genome, Genome → Geography, the shelf
  viewer → the people citing a page).
- Geography: one row one event; place precision drawn; time as a control;
  a place card; a country facet; its focus and facets against the lens
  model; an archives panel; map layers by control points; more old maps
  placed; the family branch as a drill-down.
- The family page: the person as a life narrative, references tied to
  claims, comparison focus, rival parent slots, the union web at a date;
  context of a life; relation evidence; spreading the mesh.
- The genome lens beyond the donor focus
  ([design/genome-lens.md](design/genome-lens.md)): ancestor focus as
  templates, match and locus focus, matches scored against the templates.
- Other perspectives: farm history, coverage, the one-name study, who
  could test, who else researches, occupations, family statistics.
- Shared by the views: back and forward as undo; references in one
  order; fading; errata as the master tree's to-do list; hand edits from
  the command line; a family's export for its contributor; snapshot
  deltas; the public build on GitHub Pages; architecture pictures for
  packaging; a place search that lists people; how the views get their
  data; frames instead of one proband; lineage colours.

### Next, by effort

Easy, a session each:

1. The missing Family → Genome links per person with linked matches.
2. Back and forward as undo in Geography and Archives.
3. Place precision as dot or ring; marriages drawn once.
4. The work list (`worklist.html`), open: events without a source, dates
   against a cited record (the work list entry under "Other
   perspectives").

Architecture, before the lenses multiply:

1. The link builder in `viewkit.py`.
2. How the views get their data, decided with the rule parser as its
   first test: a shared people table (ids, names, years, parents,
   partners, codes, places) loaded by every page, page data beside it.
3. One rule parser (Python, its JS twin, `sg store_query select`) and
   the derived kinds (steps, loose ends) as rebuilt tables, tested on
   synthetic data.
4. The records tools as pipeline steps (section 1, item 4), so the views
   are rebuilt with the store.

For genealogists:

1. Farm history, then the place card.
2. Coverage and who could test: the next search and the next kit.
3. The one-name study.
4. Where to look (section 8) as a column in the work list.

## 3. The contested paternity

The first use case. A great-grandmother's father denied paternity while
acknowledging her older sisters; records survive, descendants of all the
sisters can test, and one match descends from the named man's family.

1. Phase a sibling set of her descendants to grandparent level, and anchor
   each chromosome's side and copy labels with known cousins.
2. Phase one generation up: her children, represented by their donor
   descendants, separate her two original copies.
3. The sister test: acknowledged sisters' descendants matching on both of
   her copies means full sisters; on one copy only, maternal half-sisters.
4. Check the match from the named man's family against a prediction: its
   segments must fall on her paternal copy, in exactly the cousins who
   carry that copy there.
5. Write it up: a likelihood ratio for full versus half sisters from the
   second-cousin amounts (siblings' totals are not independent), a
   hypothesis page weighing DNA and letters, and a calibration of how many
   donors make it decisive (Ped-sim or msprime on the actual pedigree).

## 4. Data

Run the readers on the remaining archived exports; check chip overlap for
the raw kits; recruit donors on each line the use case needs; a rerunnable
manifest of the cloud archive (type, date, size, which reader).

## 5. Model gaps

Sex-specific genetic maps; endogamy; an exploratory per-copy match-space
view (Jaccard on cM intervals, pile-ups masked). The interval engine, the
X chromosome, pile-up masking and the vendor observation model are in
section 1. Also open:

- Consent stored as an assertion, given and withdrawn through the
  custodian (glossary.md), so withdrawal is clean.
- Parent slots that become nodes only when evidence lands on them
  (glossary.md).
- Allen's interval algebra with fuzzy ends, beside the bracketing of moves.
- A panel's completeness computed from the accessions, not declared.
- **Suspected endogamy, declared and compensated for** (since
  2026-12-16): reading one family's rejects by hand separated them
  cleanly, which is the reading the earlier item asked for. Three causes,
  not one: a true impostor at 14x its band (a name landing on a namesake
  because the real person is not in the tree); two mild undershoots, now
  resolved by the minimum floor; and six matches 1.1x to 2.8x over, all
  maternal, all through one Lapland cluster whose surnames recur inside
  each other's MRCA couples. The magnitude separates the first from the
  rest on its own. The six are a tree that is right but short: each is
  related by the known path and by two or three it does not hold, and
  summing kinship over the known paths does not rescue them. Wanted: an
  `[[endogamy]]` entry naming an ancestor or code prefix, which declines
  to weigh overshoot through it rather than widening the band by an
  invented factor; a single entry at `M` would cover all six here. Note
  it can only ever add tolerance, so a flagged branch stops rejecting
  anything, a wrong join there included. Worth more than suppression: the
  overshoot factors are a measurement of how much relatedness a branch is
  missing, which is a finding about those families, not noise.
  12-16: built (CHANGELOG, glossary), and it works, but the trial run
  made the real cost visible and it is worse than "adds tolerance":
  dissents went 2 -> 31 and every one is on the declared branch. The
  unrecorded paths that inflate the cM also make the `via` code wrong,
  since a match related several ways has no single one, and the flag
  suppresses the test that was noticing. Still open, and now the more
  pressing half: **weigh an endogamous join below a plain name join**
  (the anchor weights are already there: hand 10, confirmed 3, name join
  1), so such a claim informs the copy model without dominating what it
  reads from the segments. Then measure the overshoot factors per branch
  rather than only suppressing them.
  12-16, later: both done at once, since the overshoot factor IS the
  weight (`share_through`, decisions.md). Dissents 31 -> 16. Still open,
  and smaller: the discount is per match, from the match's own overshoot;
  a branch-wide factor read from all its matches together would be
  steadier for the matches that barely overshoot, and is the measurement
  worth keeping as a finding about those families.
- **Tree joins miss compound surnames** (since 2026-12-15): the match to
  tree join tries `{given} {surname}` and `{first} {surname}` only, so a
  tree surname holding maiden and married names together never matches
  the one word a vendor shows. A confirmed `[[identity]]` covers one
  person at a time, by hand. Let the join try the last word too, and
  report what that would newly join before trusting it.
- **The sibling complement assumes a grandparent** (since 2026-12-15):
  where one sibling lacks a segment another shares with a documented
  relative, the rule puts the first on the other grandparent. For a
  relative a generation deeper on a half line, "not that ancestor" leaves
  two codes rather than one — the other grandparent, or that
  grandparent's other parent — so the claim is a coin flip stated as an
  assertion. Either hold the rule to grandparent-level relatives or let
  it assert the disjunction.

## 6. The second case

Linnea's unknown father, with the same tools and its own config
(`FAMILY_CONFIG`). Open:

- **Raw kits beyond a sibling set** (since 2026-11-14): this family has
  raw kits for the proband and a maternal grandparent, while `[raw_kits]`
  only describes children plus their mother, so the raw kits sit unused
  and phasing fails. Adapt the scheme to describe raw kits per person by
  their lineage path from the proband (as `[[placement.relatives]]`
  already does). The first use is to split the proband's maternal copy
  into MM and MF by where she does or does not share with the
  grandparent.
  The genome page breaks the same way: it treats every subject with
  copy-model blocks as a donor whose codes run from the proband, so a
  grandparent donor (who *is* MM) and a person with only passive matches
  (seen in others' lists, no segments of their own) are painted as if
  they were the proband. Wanted: donors chosen by their path from the
  proband (codes shifted, or the donor left out with the reason), and a
  page that says what is missing when nothing applies.
- **Sides from tree-linked matches** (since 2026-11-14): placement gives
  a segment its parent side only from a mother's match list or from a
  relative sharing it (`[[placement.relatives]]`). Tree links reach the
  copy model, which then picks the grandparent on a known side, but they
  never set the side themselves. In a family without a mother export,
  every kit the relatives don't cover stays unsided, and those they do
  cover come out on their path alone (here, MM only on FTDNA). Let a
  segment shared with a tree-linked match, or the copy model where it is
  sure, give the side.
  12-15: the first half is done — a tree-placed match now sides its own
  segments (`sides_from_tree`), which took the third family, two sisters
  with no parent kit, from nothing sided to 4,425 cM. Still open: the copy
  model giving a side where it is sure but no tree link names one, and
  the reach of this rule, which is only as wide as the tree joins are.
- **Distribution: others run it on their own computers** (designed
  2026-12-16, [design/distribution.md](design/distribution.md)): a zip per
  release, a data folder that survives upgrades, a launcher (check, build,
  view, report), intake that recognises what a user drops in, rule packs
  for knowledge about sources, and reports that improve every install.
  Eleven feature sessions, in the design's order (its section 11); the
  network part rests on one web client in `sg/common` (pacing, User-Agent,
  retries) that every fetching module uses. Next: item 2, rule packs.
  Its open questions are at the end of the design; the report (item 6)
  waits on questions 1 and 3 (email or issue form, how long reports are
  kept), the launcher (item 7) on question 5 (languages).
  Built 2026-12-16: item 1, step statuses (ok, warned, skipped,
  failed, `sg/common/status.py`) and the build record `BUILD.json`
  (pipeline(1)); error messages that say what to do are adopted as steps
  are next touched. Item 10, source links: the helper
  (`version.source_url`), each view's nav row linking the code that wrote
  it, `sg` giving the man page after `--help` or an error, and a public
  build refused unless its code is on GitHub. Left: "how is this
  computed?" links beside numbers and rules, links in rule packs and the
  report, and moving the hard-coded GitHub URLs onto the helper (a tend
  area). The web client (`sg/common/web.py`), built as a feature
  rather than as the gnome's first area: every module that fetched now
  goes through it. Left: the per-source opt-in (`[network]`, the design's
  section 8).

## 7. Places as dated assertions

What exists is in [records.md](records.md). Open:

- On the shelf: find the cited person on the page (name with its
  spelling variants, birth year), keep the matched line with the
  reference, read the migration cells on the person's row, and mark a
  reference whose page does not show the person.
- Places with validity dates, and county or härad at an event's date.
- **Parishes, congregations and towns as separate entities** (decision in
  decisions.md, design in [design/congregations.md](design/congregations.md)): harvest all Wikidata items per cited
  archive code, with dates, dated codes and successions (archives with more
  than one item are the Gränna-like cases); tag cached volumes by the
  congregation their notes name; split Gränna and review the odd keys
  (town names, regiment and castle congregations, the dated key); a
  resolver that returns candidates narrowed by date, volume and farm, else
  the archive; then the downstream tools, maps and tests. Cross-check with
  Skatteverket's "Sveriges församlingar genom tiderna".
- Two parish rules remain: `volumes.normalise` (`PLAC_SUFFIX`) and
  `Gazetteer.parish_rule` (`PARISH_SUFFIX`); join them once the gazetteer
  is built as a pipeline step. They still assume the family's citations
  name every parish ("Östra Eneby" against the key "Norrköpings Östra
  Eneby"; "till Maria Församling" read as a parish).
- Wikidata's counties are today's; missing historical aliases on Wikidata;
  county and diocese at an event's date; TORA for farms; Norra Ryr is not
  in the parish list.
- Kommuner (noted 2026-11-12): the "town" level mixes stad, kommun (1971-,
  earlier landskommun and köping) and post town. On two families about 900
  events name a parish that is also a kommun (read as the parish, right only
  before 1971) and about 600 a kommun that is no parish; labels go wrong
  where a name is several ("Ringv. 14 C, Tranås" given Skåne). Plan: each a
  level of its own, each församling's kommun from Wikidata, a postcode as a
  clue to its kommun (GeoNames) rather than dropped; after the Gränna
  split. Drafted on the branch `claude/town-parts-wip` and set aside: a
  town after a parish without a comma ("Lundby Göteborg"), a bare town
  over a namesake farm ("Malmö").
- The archives view without the place hierarchy.
- Places abroad: a country facet in the geography view; foreign parishes
  (Danish sogn) as places of their own.
- **Finnish church books** (asked 2026-12-13): a contributor's tree cites
  them ("Salla, Rippikirja, 1858-1867", Kastettujen, Kuolleiden), with
  HisKi and Atimoja beside them (some 50 and 900 citation rows), and
  none is read: the archives know only Swedish parishes and Riksarkivet.
  Open: Finnish volumes as a source of their own (the National Archives
  of Finland, Digihakemisto's image ids, Katakri/HisKi transcripts as an
  index rather than pages), its series names mapped onto ours, and
  whether its images may be fetched and read as Riksarkivet's are.
  Checked 2026-12-14 (archive-sources.md): the National Archives'
  images are now Astia (`astia.narc.fi/uusiastia/`); Finna's API
  answers scripts with a Cloudflare challenge; HisKi was fragile.
  Beyond the church books, Finland's archives at large (court, tax and
  land records; the provincial archives), as archive-sources.md maps
  Sweden's.
- **Archives that are not parishes:** citations of other record creators
  (a census by Statistiska centralbyrån, a town court and magistrate,
  tax rolls; county offices, district courts, the military) are read as
  a parish named after the archive, or have no volume at all. Open: the
  creator kept apart from the parish list, with its own kind (census,
  court, tax, military) and its place as an attribute; its volumes found
  at Riksarkivet where it holds them (most of these archives are there,
  but not always in the image service, and recent ones are behind the
  login); the vendor's image number as the pointer meanwhile.
  archive-sources.md maps the series, and (2026-12-14) the providers
  beyond RA. The parish→archive table is begun (2026-12-14, `sg
  gazetteer creators`): of 310 parishes, 208 have a härad, 195 court
  and 125 tax archives, by name. Open there: town parishes (no härad;
  the rådhusrätt and magistrat instead), parishes whose Wikidata item
  names no härad, courts named by domsaga only, regiments (Grill), and
  "Västra och Östra Hisings" still counting for Västra härad.
  `--volumes` lists the imaged series; none is fetched to the shelf yet
  (estate inventories first). Census returns (SCB, archive-sources.md):
  a list per county, parish → volume → image range for each census,
  filled from tiled header crops; one parish found by hand so far
  (volumes.tsv). SCB's reference codes run deeper than three parts,
  which `archive_of` and `_caption_codes` assume. Next: the
  general archive scheme in
  `riksarkivet.py`'s `series_name` (A minutes, D registers, E letters
  received, G accounts), which opens RA's court, tax and SCB volumes.
- Riksarkivet: check the guessed image for a page (uppslag versus pages);
  volumes without a page span.
- Register OCR without cloud AI (`register_ocr`; shelf(1), rows(1),
  table(1)). Next: cache each volume's structure (image→page, farm index,
  form) as public facts, person hits and crops privately; it replaces the
  guessed image. Riksarkivet's terms leave bulk use a question of capacity
  and goodwill, not rights (records.md): write to RA before anything
  beyond the citations (pre-1916 church books only, one paced proxy,
  results back as CC0 PAGE or ALTO XML, bulk transfer instead of
  crawling); their own HTR list (2025-10-22) covers court, police and
  commission archives, no parish archives. Until then, fetch per citation.
  The hand-kept volume layout (`data/cache/iiif/volumes.tsv`, private for
  now: image → pages → years, rote or farm): make it public (structure
  only), read it in `volumes` instead of guessing, and pace image reading
  (each read costs tokens). Lessons from it: pastorates bind several
  parishes' series in one volume; MyHeritage's household "Sida" differs
  from Riksarkivet's page labels (the viewer's own labels match); farm
  order within a rote holds between rounds; tiled header strips find a
  year or farm cheaply.
  Death and burial books (a sketch on 11 cached pages): TrOCR on the name
  column cut along the form's rules and split at ink valleys read the
  right name on 9 of 12 known entries, the age beside it on 6; free-form
  ledgers fail; matching must take name and age together (a namesake on
  the same page scored higher once). Next: match against every tree death
  in the parish and year (`htr.py` and `cells.py` read; the scoring stays
  private).
  Rows, next: the front-matter registers of the insane in the
  församlingsböcker; flagged remarks checked by eye and cited.
- A virtual archive shelf: per parish archive, its series and volumes as
  a browsable shelf (years, image count, open or login-only, digitised or
  not), each volume opening on its known structure and the tree's
  citations into it; the archives view grows into it. Today: shelf(1)
  and serve(1)'s volume viewer, linked ⌂ from Archives and Family. Open:
  a shelf view per parish archive; fill on any miss; `structure.tsv` into
  the repo.
- The citation check (rows(1)), open: 10 citations still past the last
  label (volumes labelled 1.1-1.25 pages an image, partly by opening; two
  past even at half); a same-named child taking the closest line
  (unsure); the matched line kept with the reference; name groups too wide
  (Maja Stina for Kerstin); a partial name with the birth year still
  passing. On the maintainer's tree 2 282 of 3 753 rows are found. The
  unfound (about 1 450) almost all have TrOCR text without the person's
  names, and a neighbour image explains under 1 %. The found share falls
  with age (some 25 % before 1800, 40 % in 1800-1840, 65 % after 1860), is
  lower in A I than A II a, and lower for Riksarkivet image links (46 %)
  than MyHeritage pages (61 %: MyHeritage's converted links often name
  another image). Leads: a name split over boxes (joining a cell's boxes
  mostly found other people); the household's son or father taking the
  line; an image holding no household rows (a form or header page); a
  missing birth date leaving only the name to score. Volumes where most
  citations fail are worth a look by eye first.
- The review page (serve(1) `/review/`), open: nothing judged yet; a
  measured precision for "row found" (some 100 judged); tuning rows.py
  against the judged set; a "right" judgement feeding relation evidence
  (close to *seen*); further queues.
- Page tables (table(1)), open: the births and places used for record
  linkage (who lived on a page, with what birth, born where); a rerun
  after the TrOCR pass of 2026-11-29 (some 1 230 images); row numbers and
  page references out of the name cell; a template per printed edition
  rather than per volume (few pages make a poor one); then A I
  (hand-ruled spreads, households in blocks). Births parse on 8 638 of
  21 718 rows, birthplaces as parishes on 2 042 of 4 734 places. Tried
  2026-11-29 and kept out of rows.py: the citation check reading the
  birth in the table row found 2-8 more rows, mostly other people's; the
  readings (names, TrOCR's digits) are the limit, not placing lines in
  rows.
- A public reference layer beside the gazetteer: a source ontology of
  record types (births and baptisms, marriages, burials, household
  examinations, moving records, estate inventories), each with its era,
  typical fields and archive URL pattern (burial records are a blind spot
  so far); kommuner and historical counties as dated entities with dated
  "part of" relations, linked to Wikidata and OSM, disambiguated by date
  and context, never by name alone. One shape for every level (level,
  years, dated names, part-of and became links); a name returns
  candidates, never one unit; farms get dated part-of links only where a
  change has been met. Kept as plain text in the repository and built
  into a store of its own, which private data refers to and never the
  reverse; spelling variants learned from a family's tree go public only
  through the gazetteer's reviewed proposals.
- Review the gazetteer proposals; apply person-level errata in `gedcom_io`;
  collate stays and open the gap volumes `residences.py` lists.
- Reading errors: the long s (ſ) read as f, as p, or beyond recognition
  (-hult names suffer most). Candidate checks, unvalidated: f→s before
  s/h/t giving an existing name in the parish; an edit-distance search
  against TORA or OSM names in the parish; a parish lookup that falls back
  to `ortho()` on a unique hit. Old f for v (Kalf-, Hof-) stays a hand
  rename, since a general rule would break names like Rolf.

## 8. Geography of matches

Next to explore. Joining DNA to places directly: every lineage path
has a **footprint** (the dated places of the ancestors on and above it,
from stays, events and volume citations), so any DNA assertion that names a
path inherits one: a placed match, a cluster, a prospect whose tree-linked
shared matches carry deep codes, a stretch of a copy. "Side F, branch FMFF"
becomes "these three parishes, about 1780–1820, and these volumes to open".
A shared ancestor can sit at or above the node a shared match points to, so
a footprint includes the ancestors above.

Three questions it should answer:

- **Where to look** (match or cluster → parishes): weight each path its
  evidence supports by shared-match support, one match counting once; take
  a time window from the expected generation depth (cM → relationship →
  birth decades); rank parishes, and farms where precise, within it; end in
  the volumes `volumes.py` and `residences.py` say cover them.
- **What points here** (parish → DNA): its ancestors, their lineage paths
  and copies, and the matches and clusters pointing there; places with many
  matches but few cited volumes show where knowledge is thin.
- **Consistency:** a match whose segments say one branch while its shared
  matches point to another branch's parishes is worth opening; cross-side
  shared-match links should sit where two branches' footprints overlap
  (pedigree collapse, local endogamy), or they point at misplacements.

First experiments, a throwaway script over the store (2026-11-12, findings
in the research log): branch footprints differ strongly (Jensen–Shannon
distance near 1 between most great-grandparents), so geography can
discriminate. Parishes ranked from tree-linked shared matches alone hit
the hidden match's ancestral parishes in the top 3 for 71% when no shared
match sits on the same path, against 30% for all ancestors without DNA;
but only 20 matches could be tested, the hit was lenient (any parish of
the couple), and grandparent-level placement ranked nearly as well.
Cross-side links showed no footprint overlap. Before a pipeline step: a
stricter test (one parish, paths of 4+ letters, against the grandparent
ranking, scored by a distance between place distributions such as
Wasserstein) and more than 20 testable matches in the shared-match graph.
Footprint factorisation (NMF over matches) is worth a one-day look only;
reading its components as ancestors is not earned.

Built properly it needs: geographic assertions as assertions (a hand-kept
one, such as a match's own ancestral parish, is weak evidence for placement in turn), footprints as place × fuzzy time
intervals, footprints computed from the store, full-depth lineage paths,
and views (a matches layer in the geography view, a parish-hints column in
prospects, links from `match_view`).

Caveats: parishes as the unit, farms only where precise, at the event's
date (section 7); little resolution if every branch lived in the same few
parishes (experiment 1 says when); soft time windows; matches' own trees
are mostly unavailable. Match-level maps stay private, since matches are
living people.

## 9. Simulation on the actual pedigree

Ped-sim (read by `simulate.from_pedsim`) or msprime's
fixed-pedigree mode on the pedigree from the tree store: many simulated genetic outcomes of one known pedigree, with
crossovers placed by a genetic map. It would calibrate today's judgement
calls (the 7 cM floor, the short-block rule, the mother-window rule, the
anchor weights), give the sister test its power and the cM distributions
for a full- versus half-sister likelihood ratio (simulated jointly, since
siblings' totals are not independent), and feed the synthetic test
scenarios. Vendor detection (thresholds, false segments, phasing errors)
must be simulated on top, or the results flatter the method; the vendor
calibration (section 1, order for the genetics) measures it. The
paternity's simulation-based inference starts now, in parallel with the
deep-crossover test (Ped-sim is read; msprime's fixed pedigree next); the
rest after the store becomes the hub. A short tutorial for the maintainer comes
before any design.

## 10. Agents as scoped tasks

A task is a bounded hypothesis: which parent slots, how many generations,
which sources, what counts as done. Findings come back as assertions
marked agent-sourced, with citations and confidence, into a review queue;
nothing counts until the researcher accepts it, and rejections keep their reason. Same
read and write path as everything else. Delivery stays open: reports,
served pages, batch runs and notebooks are renderers over the same
queries. Segments stay typed rows with a shared provenance id, and
aggregates (totals, clusters, triangulation) stay derived.

## 11. Parked

Hypotheses as computed objects (likelihood ratios beside documents; after
simulation); structuring records from images (handwritten-text recognition
of household examinations into proposed stays); ideas from the 2020 gist
not carried forward (match metrics such as SNP density, age as a
constraint, patronymics, causality, ancestry composition, cultural
heritage).

From the review of 2026-11-23: value of information (ranking the next
kit or record by its effect on a likelihood not yet calibrated; after
the paternity's inference); the dyadic coordinate (a rendering of the
copy posteriors, once they are worth looking at); code length as a
reporting unit only; an inheritance-vector or family ARG model, except
for fusing raw genotypes from other branches and reconstructing
ancestors, until relatives' genotypes arrive.

## 12. Earlier ideas, not started

Verify the unverified export formats with real samples; a triage and group
interface; an existing tool as a host for the inference engine instead of a
new application; Gramps or Wikibase as the store of record.

A provisional Wikibase mapping: [design/assertions.md](design/assertions.md).

