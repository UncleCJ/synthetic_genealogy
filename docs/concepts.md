# Concepts

The ideas the code is built on, the words used for them, and the decisions
taken along the way. How the genetics and the records work:
[genetics.md](genetics.md), [records.md](records.md). How the code is laid out:
[architecture.md](architecture.md). What comes next: [roadmap.md](roadmap.md); what came in:
[CHANGELOG.md](../CHANGELOG.md).

## How we work

The Unix way, kept small:

- **Small tools.** Each does one thing, with few dependencies on libraries
  or on each other.
- **Shared concepts.** The tools are loosely coupled but share a small set
  of well-aligned concepts (segment, person, match, lineage path,
  assertion). The coherence comes from these, not from modules calling
  each other. Change a concept deliberately, and everywhere at once.
- **Readable code.** A function reads as an outline of named steps, each
  a small helper saying what it answers. `ruff check` (ruff.toml) guards
  unused names and function size; its limits only go down. `vulture`
  (pyproject.toml) finds functions nothing calls.
- **Type hints say what a function takes and gives.** Parameters take what
  the body needs (`Iterable` for one pass, `Sequence` to index or pass
  again, `Mapping` to read); returns say exactly what comes back
  (`tuple[int, int] | None`). A shape that recurs gets a name (`Config`,
  `Kit`, `Kinship`); TypedDict for dicts with fixed keys, `Literal` for a
  closed set of strings, a TypeVar or `@overload` where a type passes
  through. Python 3.11 spelling while CI tests it (`TypeVar`, `TypeAlias`).
  `sg/common` and `sg/vphase` are typed and check clean (`ty check
  sg/common`, `ty check sg/vphase --extra-search-path sg`); the rest gets
  hints when next touched.
- **Plain over clever.** Plain text and simple files by default. The store
  is used only where joins need it, always with a CSV view beside it.
- **Honest docs.** Describe what exists. Intentions belong in the roadmap
  (what is open, never what was done), what came in to the changelog (by
  day, later changes under the same item), findings in the research log, a
  design doc or the commit message. Wordy or aspirational
  text is trimmed when its section is next touched. A tool run by hand
  has a man page (docs/man/), changed with its flags and files.
- **Mindful scope.** Hard, costly problems are written up and left for
  later. Normally, take the straightforward, simple step.
- **Conceptual cracks.** When a shared concept stops fitting, note it at
  once, briefly. Noting it is enough; fixing it can wait.
- **Conceptual integrity.** One meaning per term (after Brooks; and after
  Simon, attention is the scarce resource, not storage). Vague public
  genealogy terms ("match", "parish", "profile") are pinned down in the
  glossary like our own. Renamed or retired terms are recorded under
  [Retired terms](#retired-terms), never silently reused. A term from
  outside (a chat, another tool) is mapped onto ours before it is adopted.
- **Against bloat.** Before adding anything, ask whether we can do without
  it.
- **The golden path.** The direction and its waypoints open the
  [roadmap](roadmap.md#the-golden-path); a task that brings no waypoint
  closer is parked.

## Principles

### 1. Three kinds of state

Everything the project touches is one of three kinds, and each kind is
handled differently:

| Kind | Examples | Edited? | Kept where |
| --- | --- | --- | --- |
| **Received** | vendor segment lists and match lists, GEDCOM files, raw genotype files, AutoCluster runs, DNA Painter backups | never | `data/input/`, and the private cloud archive folders they came from |
| **Kept by hand** | `family.toml`, errata, place map, research entries, the store's edit files (`tree_edits.json`, `tree_notes.md`) | by a person (or a session on their behalf) | `data/notes/`, `data/store/`, `family.toml`; backed up to a private cloud folder |
| **Rebuilt** | placements, paintings, reports, views, logs, `tree.sqlite`, web-service caches | only by code | `data/output/`, `data/cache/`, `data/store/tree.sqlite`; not backed up |

The master data is never edited. A wrong date in the family tree is not
fixed in the tree's GEDCOM but in an erratum beside it, keyed so that it
survives the next accession. Every run checks each correction against the
current data and reports it as applied, retired (the master now agrees),
in conflict (the master changed differently) or orphaned (its target is
gone). The folders and how to browse them: [data.md](data.md). Backups and
the public/private split: [privacy-workflow.md](privacy-workflow.md).

### 2. Assertions with provenance

Each statement records what was claimed, by whom, from which source, with
what confidence and when. The tree, chromosome paintings and placements are
views derived from those statements and recomputed when they change; a
contested assertion keeps its rivals beside it rather than overwriting them.

This is the core idea of the [Underlay](https://underlay.mit.edu) from
MIT's Knowledge Futures Group: contested or contradictory statements are
stored together with their context and chains of provenance, and
evaluation is left to separate layers. Their own
[short intro](https://notes.knowledgefutures.org/pub/underlay-short-intro)
uses a genealogical example. Wikibase offers the same shape in practice
(statements with qualifiers, references and ranks), and could link private
families to public anchors on Wikidata.

Today the genetic assertions (documented relatives, tree links, DNA
Painter paintings, shared-match votes) share one record (`assertions.py`)
and one store table; errata, store edits and research entries still have
their own formats ([roadmap](roadmap.md) §1).

Each assertion also has an **epistemic kind**, a different axis from the
kind of state: *asserted* (from a source or a person), *derived*
(calculated without judgement: an age at marriage, an expected cM) or
*inferred* (a judgement: a copy-model belief, "these two records are one
man"). Proposed (2026-11-12), not code yet: rebuilt output never re-enters
as evidence for itself; derived values carry their inputs and are
recalculated; inferred ones carry their method (module, version,
parameters), so an improved model supersedes its old beliefs while history
keeps them. The copy model's beliefs, which placement then reads, are a
view judged leave-one-out, not evidence. Two further intentions: *valid
time* and *recorded time* apart, to ask what the model believed on a past
date; and a small versioned schema per assertion type (a predicate
registry), checked against today's record before anything is added.

### 3. Every domain checks the others

Genealogy draws on many domains of evidence: DNA, family trees, church and
civil records, places and their geography, names, history. Each is partial,
and each is usually kept apart, by its own vendor or archive in its own
format. The project resolves them against one another, so that a domain
added is a check on all the others, not a second half. A wrong link in the
tree puts a segment on the wrong grandparent; a misread farm name shows up
as a jump on the map or a gap in the volumes; a match joined to the wrong
person disagrees with the painting; a year no volume covers names the page
that would settle it. Today the domains meet through tree links, places
and volume citations; the geography of matches (roadmap) would join DNA to
places directly.

The source is the record itself, cited by volume and page, not an index of
it. A reading of a page, by a person or by a program, is an assertion like
any other, with its method beside it.

### 4. Paths, not people

DNA travels along paths through a pedigree, so the code addresses paths.
A **lineage code** spells a path from the proband: `F` father, `M` mother,
so `MFF` is the mother's father's father. **Ahnentafel numbers** address
the same direct line (father 2n, mother 2n+1). Under pedigree collapse one
person holds several codes and numbers, which is genetically right: each
path carries its own share of DNA. Collateral relatives are addressed by
the ancestral couple plus a downward path ("9 ↓ 2nd child ↓ 1st child").
With several donors, each has its own view of one shared graph.

### 5. Intervals

Chromosome segments and life events are both intervals on a line, with
fuzzy ends. "This segment lies within a great-grandmother's paternal copy"
and "the move falls between two household examinations" are the same kind
of constraint, so one interval vocabulary should serve both.
`intervals.py` has overlap, union, bins, bp↔cM through a genetic map and
fuzzy year spans; stays, record stays and the gaps between volumes are
runs of year spans on it (`runs`, `year_count`). Bracketing a move between
two parishes' volume years still has its own small logic, and Allen's
interval algebra with fuzzy endpoints is not code yet.

### 6. Evidence and hypotheses

Competing assertions, confidence and conflict detection apply to documents and
DNA alike. A hypothesis is an explicit object ("the man named in the
records was her biological father") that evidence supports or contradicts,
with the reasoning kept. The research log (`research_log.py`,
[schema](../research/README.md)) holds questions, hypotheses, segments of
interest and findings as dated entries that cite computed output rather
than repeat it.

### 7. Consent and privacy

Borrowed raw data, matches' segment lists and living relatives in a shared
graph all need consent that can be withdrawn. Under GDPR, genetic data is a
special category. The code is public; every family-specific file lives on a
private line of history and in a private cloud folder, never on the public
line ([privacy-workflow.md](privacy-workflow.md)). Public screenshots are
pseudonymised (`showcase.py`). Health findings and any forensic use are out
of scope unless each person consents explicitly. Storing consent itself as
an assertion, so that withdrawal is clean, is an intention, not code yet.

## Glossary

- **Proband:** the person the lineage codes and Ahnentafel numbers start
  from (`proband` in `family.toml`).
- **Donor:** a person whose DNA data we hold (a raw kit, a match list), as
  in data donor. Matches are the people a donor's data is compared with.
- **Kit:** one person's test at one vendor; a donor can have several.
- **Accession:** a received file, recorded with its accession date,
  source and scope; to accession is to receive one. Segment lists and
  match lists are accessioned per donor, vendor and date, and compared
  with earlier accessions. Proposed (2026-11-12), not code yet: the tree is
  received as successive GEDCOM accessions, the latest superseding the
  earlier; every assertion carries its accession's id, so a whole
  accession can be retracted or re-weighted at once.
- **Segment list, match list:** what a vendor calls an export, named by its
  content: one donor's segments with their matches, or one donor's matches
  with their totals. A one-to-many file is a segment list over a panel.
- **Match entry:** what match lists say about one match of one donor, in
  the superset of the vendors' fields (`kits.ENTRY`: the match, shared
  DNA, the person, contact, their tree), the newest list winning per
  field. A match may have an entry, segments, or both.
- **Scope and panel:** an accession's scope is what was looked up: a full
  list covers one donor and every match above the vendor's minimum; a
  one-to-many file covers one donor and a panel, a fixed set of matches
  meant to be looked up for every donor. Absence is observed only inside a
  scope (whether it counts: Decisions, placement). Proposed: a panel's
  completeness computed from the accessions, not declared.
- **Meiosis and crossover:** each person carries two copies of every
  chromosome, one from each parent. Making an egg or sperm, a parent's two
  copies pair up and swap stretches at a few points, the crossovers, and
  one mixed copy goes on. So a zygote becomes a person carrying, from each
  parent, a mosaic of that parent's two copies. One centimorgan (cM) is the
  length with a 1% chance of a crossover per meiosis. A shared segment is
  a stretch that came down one path between crossovers.
- **End and breakpoint:** an end is where an observed segment starts or
  stops; a breakpoint is the inferred position of a crossover.
- **Inheritance vector:** for n siblings, which grandparental copy each
  carries relative to sibling 1, giving 4^(n−1) states (16 for three). A
  Lander–Green HMM decodes it along each chromosome with Viterbi.
- **Crossover attribution:** if both relative bits on one side flip,
  sibling 1 recombined; if one bit flips, sibling 2 or 3 did.
- **Side A/B, copy 0/1:** unanchored labels. Siblings alone cannot tell
  paternal from maternal, or grandfather from grandmother, which leaves 8
  labellings per chromosome. Known relatives resolve them ("anchoring").
- **Donor parent:** sorts matches by side directly. In raw-data phasing it
  makes that side near-certain and the other follows by elimination.
- **`via` node:** the deepest direct ancestor shared DNA must have passed
  through. For a couple MRCA (2k, 2k+1), it is k.
- **Shared copies:** a label from one sibling's match applies to every
  sibling carrying that copy at that position.
- **Ancestral breakpoint:** adjacent incompatible labels on one copy
  imply a crossover in their deepest common node's meiosis.
- **Residual ends:** segment ends the donor's own painting does not
  explain. Ends shared by matches from different branches suggest a
  crossover on the donor's own copy; ends unique to one match's family
  belong to that branch, and when several of its matches share them they
  pin one ancestor's meiosis.
- **Descent and lineage assertions:** a descent assertion is about people (match
  m descends from the ancestor on path P, or from a couple), with no
  interval; a lineage assertion is about a chromosome (over an interval, one
  of the subject's copies came down path P, the copy named when known).
  A lineage assertion is derived from a descent assertion and the match's segments,
  or painted by hand. Both share one record (`assertions.py`), whose
  `group` makes one match count once.
- **Placement:** assigning a match segment to a grandparent copy (or, for
  matches descending from a grandparent couple, only to a side). The
  placement likelihood uses absence too: a real segment appears in exactly
  the siblings carrying that copy. It is combined with deep labels and a cM
  prior, and reported as nested subtree mass.
- **Support:** for a painted block, the match segments placed on it and how
  many tree-linked ones agree (✓) or disagree (✗) with its grandparent; for
  a shared-match link, reported / observable runs; for an assertion, the
  copy model's posterior, judged without it, that its copy is under its
  code.
- **Verdict:** on an assertion, judged leave-one-out against the prior (a
  coin toss between the codes on its copy): it **agrees**, **dissents**
  (the model places the segment under another code) or is **unclear**.
- **Shared-match link:** two matches who both share DNA with one donor, as
  an in-common-with list or an AutoCluster run reports it; the graph's
  nodes are matches.
- **Successor:** a tree person deleted upstream and entered again under a
  new MyHeritage id; `notes/successors.tsv` says which old id is now
  which (found by name, dates and shared relatives, status auto, yes or
  no), so errata, store edits and identities keyed by the old id follow.
- **Confirmed identity:** a match joined to a tree person by hand
  (`[[identity]]` in `data/notes/assertions.toml`). A join by name counts
  the same when the surname is distinctive (the tree's placement is trusted;
  only the join is in doubt), and stays weak for patronymic names (-son,
  -dotter), which repeat (2026-11-11).
- **Relation evidence:** how well a parent link (child to one parent) is
  backed by records, a ladder per link rather than per person: *seen* (a
  record read by a person states it; `[[relation]]` in
  `data/notes/assertions.toml`), *conflict* (a record read says otherwise),
  *machine* (the citation check read both rows on one image), *cited* (a
  record cited, not read), *tree* (nothing). Only the hand-read levels are
  kept; the rest is computed each run (`relations.py`). Grow the tree above
  a link once it is seen (2026-11-29).
- **Review queue and judgement** (2026-11-29): a tool's claims worth
  checking by eye, one a row in `output/review/<queue>.tsv` (the citation
  check's name lines first); a person judges each right, wrong or unsure on
  serve.py's review page, kept in `data/notes/reviews.tsv` with the claim
  as judged. The judged claims are a labelled set: a group's precision
  ("row found") is measured, not guessed. Not a *verdict*.
- **Verified path:** a confirmed identity plus `down`, for a match whose
  line below a tree person is not in the tree (2026-11-11).
- **Match identity:** MyHeritage IDs (`D-<donor kit>-D-<match kit>`) are a
  strong cross-donor key; FTDNA gives names only.
- **Identical twins:** one genome, two persons. A twin's child is
  genetically a half-sibling of the co-twin's children.
- **Parent slots:** every person has two biological parent slots, which
  always exist, filled or not. Evidence (segments, clusters, expected cM)
  can outline an unnamed ancestor in a slot before the tree has one; a tree
  link is an identity assertion binding the slot to a person, weighty but
  reversible. Documented and biological parentage, where they differ, are
  rival assertions (the contested paternity, roadmap §3). Today only groups
  exist: "siblings of X" links to one, possibly unnamed, couple, which
  pools its members' evidence. A slot is addressed by its lineage path from
  the child, and becomes a node only when evidence lands on it; pedigree
  collapse is an identity assertion joining two slots. Proposed 2026-11-12.
- **Union and sibling kind:** a union is a GEDCOM family, a couple and
  their children; a partner may be unrecorded, which is someone unnamed,
  not someone else. Sibling kind is derived from unions, never stored: full
  (one union, or the same couple twice), half (unions with different
  recorded partners), *at least half* (different unions, a partner
  unrecorded: DNA can settle it), step (only through a parent's union, no
  shared DNA). `gedcom_io` (`sibship`, and an unrecorded partner standing
  in once per union for kinship) and the family page apply the same rule.
- **Pile-up flag:** the top 5% of 1 Mb bins by match coverage per donor. A
  cM/Mb below about 0.35 flags segments spanning a centromere.
- **Triage by information value:** ask about the matches whose answer most
  changes the model.
- **Other tree and keeper:** another person's tree that holds some of ours
  (a MyHeritage site by its URL token, a WikiTree manager's profiles); its
  keeper is the genealogist behind it, placed by the youngest people it
  holds. A pointer to a person, not evidence (docs/records.md).
- **Stay:** one person at one place for a period, aggregated from repeated
  residence entries and household-examination citations.
- **Life path:** a person's dated points (tree events, stays, record
  citations) in year order, birth first and burial last within a year;
  undated points are left out, and a record citation (dated only by its
  volume's span) that overlaps a better-dated point at the same place
  stands back for it (`lifepath.py`, 2026-11-23).
- **Step:** a move on a life path, to a place other than where the person
  was last placed; a parish-level point after a farm in that parish is the
  same place written less precisely; a burial is no step. Its distance is
  approximate when an end is only a parish point.
- **Step label:** what the family says about a step, from where the
  person's relatives were (tree families only, each relative's place held
  from their point until their next step): back (to a place lived in
  before; born: the birthplace), parents (a parent there), ageing (back to
  a parent of 60 or more, or widowed, the person grown), kin (a relative
  on that farm), near (only in that parish), together (a relative taking
  the same step within a year), following (one who went there before).
  Overlapping spans, not dates (`lifepath.labels`, 2026-11-23).
- **Loose end:** where a life path stops with no death or burial
  recorded, for someone presumed dead; a lead, not an error. It names the
  last place and year and, unless the person emigrated or moved out, the
  parish's next household volume. Not a segment **end**.
- **Volume and reference code:** an archive volume as Riksarkivet writes it
  (series/volume, `A II a/3`) within an archive identified by its reference
  code (`SE/VALA/00204`). The series follow the archive schema
  ([records.md](records.md)). A volume's **span** is the years it covers,
  its **coverage** the congregations it covers.
- **Congregation (församling):** the unit the church books were kept by,
  dated; distinct from the socken (territory), the archive (kyrkoarkiv) and
  the town (stad).
- **Jordnatur:** a farm's tenure (krono, skatte, frälse): a dated attribute
  of the farm, not part of its name.
- **Focus, lens, page, overlay** (2026-11-14, [lenses.md](lenses.md)): a
  lens draws one shape (tree, timeline, map, segments, documents) over one
  focus (a person, a group, a comparison set, a match, a locus, a place, a
  volume); a page is lenses sharing a focus; an overlay draws a value from
  another domain on a lens's marks, keyed by person or lineage code.
- **Selection and mark** (2026-11-23): a focus picked by rule, of people,
  steps or loose ends (`sel=`); a mark is the same rule drawn as a
  highlight with the rest faded (`mark=`). Not a partial export (Retired
  terms).
- **Context link and plain link:** a link from one page to another either
  carries the current focus along (one person's stays in a parish) or
  drops it (the parish). The context link comes first; the plain one sits
  beside it, shown on demand (2026-11-13).
- **Erratum:** a correction kept beside the master data, with was/now, a
  source and a key that survives new accessions.

## Retired terms

- **family lens** → **family page** (2026-11-14): it holds several lenses.
- **conflicts** (a verdict) → **dissents** (2026-11-14); errata, shared-match
  votes and grandparent calls still say conflict.
- **two halves** (DNA and records) → **domains** of evidence that check
  each other (2026-11-14): DNA, trees, records, places, history.
- **claim** → **assertion** (2026-11-12). Code still says `claim` for an
  assertion's content (the `claim` field) and in the copy model's
  per-claim verdicts; that is a field and an identifier, not a second term.
- **virtual ancestor** → an unnamed ancestor in a **parent slot**.
- **snapshot** (of an export) → **accession** (2026-11-12); the backup's
  dated zip is a **data export** (code: `sg backup snapshot`).
- **export** (a received file) → **segment list**, **match list**
  (code: `segment_exports`); export stays the vendor's word for its
  download.
- **selection** (of matches), **partial export** → a segment list over a
  **panel** (code: `partial`, `same_selection`, groups marked
  "(selection)"; renamed when that code is next touched). **Selection**
  now means a focus picked by rule.
- **edge** → **shared-match link** for the graph, **end** or **breakpoint**
  along a chromosome (code: `edges.py`, `match_graph`); **ancestral
  crossover edge** → **ancestral breakpoint**. Older prose in genetics.md
  and pipeline.md is renamed when next touched.

## Decisions

- A probabilistic HMM rather than rule-based visual phasing: it weighs
  near-coincident crossovers instead of failing on them.
- Sides stay A/B until anchored.
- Placement names a segment's grandparent from the donor's copy model
  where there is one (a belief, placed when at least 0.9 sure), with the
  painting's reading kept beside it as the check (2026-11-10). The side
  comes from the mother's match list, and where that is silent from which
  phased siblings share the segment (2026-11-11, 10 cM and up); the
  mother's absence too counts from 10 cM, for matches first seen by her
  list's date (2026-11-13). Without
  a donor mother or phased siblings, a donor's relatives at a known path
  name the side (and grandparent) of the segments they share with the
  match. Absence counts only for close relatives (a parent, a
  grandparent) with a full list, or inside a complete panel; never for
  distant ones (2026-11-12; today only
  the mother's absence is read).
- Grandparent labels are anchored by documented relatives and tree links
  (weighted votes, judged leave-one-out); DNA Painter paintings are a
  held-out check unless `[phasing] anchors` lists them. Conflicting tree
  links are listed for review.
- Store assertions with provenance, never edits to the master data.
- Retraction is per assertion, never a cascade (proposed 2026-11-12, not
  code yet). A new accession retracts each assertion of the last one it no
  longer makes, a person's citations each on their own; a person gone
  from the tree is often merged, and the identity module joins the ids.
  Entities in the world (archives, volumes) are not retracted, only left
  uncited. Rebuilt state follows by rebuilding. Queries read live
  assertions by default (live: not retracted), without joins to check
  their subject is live; retracted ones stay readable for history. Hand-kept assertions naming
  a retracted subject are listed for review. Deletion is only erasure on
  withdrawn consent (section 7).
- A new accession is compared with the last by meaning (proposed
  2026-11-12, not code yet): assertions keyed by canonical content, never
  by position or internal ids, so tidied text or a new order with the same
  reading changes nothing. Order counts only where GEDCOM gives it meaning
  (children's birth order, a person's families, the first name).
- Personal research stays private and is backed up outside git: the
  private line of history never leaves the computer, and hand-kept files
  go to a private cloud folder.
- The project works with autosomal DNA. X is a later, separate model; Y and
  mtDNA (haplogroups, mutation rates) are out of scope.
- Inference uses autosomal segments of at least 7 cM. The loader keeps
  everything, with flags. X needs its own sex-aware model.
- GRCh37 coordinates throughout. Analysis converts to cM through a real
  genetic map, which equalises recombination across chromosomes. No extra
  per-chromosome standardisation. The map is HapMap II on GRCh37
  (sex-averaged), downloaded into `data/input/maps/` and named by
  `[genetic_map]` in `family.toml`. It is the map MyHeritage's cM values
  follow (vendor cM / map cM: median 1.001 over about 50,000 segments);
  FTDNA's are close (median 1.02). Sex-specific maps are a later choice.
- Family-specific settings (people, kits, segment lists, anchors) come from
  `family.toml`, which stays private; `examples/family.example.toml` shows
  the format. Code holds no names.
- Data sources: GEDmatch, FTDNA and MyHeritage exports, plus raw data
  borrowed with recorded consent. MyHeritage has crippled its bulk segment
  export, so new MyHeritage data arrives as selective chromosome-browser
  captures of chosen matches, segment lists over a panel; `myheritage_io`
  reads that format and `kits` marks them partial.
- Public documents use generic examples only.
- Views are static pages that carry their own data, gzipped into the
  page (2026-11-13). They work opened as files wherever they can; a view
  that cannot (Geography, whose map tiles need a served page) says so and
  links to `serve.py`, which is a static file server with conveniences, not
  a backend. The deployment contexts and their assumptions are listed in
  [data.md](data.md#viewing-the-results-without-claude); changing them (a
  shared data file, a backend, views melded into one page) is a decision
  of its own, not a refactor (roadmap, section 1).
- Visual vocabulary, the same in every view (2026-11-13): time runs to
  the right (within a life or a family) or down (a list); a span (a life,
  a marriage, a stay) is a bar whose length means something, an instant a
  tick; an uncertain or missing end fades instead of stopping; derived
  facts are drawn lighter than sourced ones; bubbles mean weight or
  cluster, never time. Each picture answers one question and picks its
  axis for it (generation, years, or path length from the proband), as
  UML picks a diagram type: ancestors form a regular doubling graph,
  descendants an irregular one, and mixing them gives an hourglass that
  reads well only near its centre.
- Positioning: the integrating layer. Phase-aware, copy-specific inference
  is the gap no current tool fills.
- Match-space clustering (Jaccard on intervals, binned occupancy, UMAP or
  MDS, Leiden or spectral clustering on overlap graphs) is an exploratory
  view, not the primary method. It runs only after side or copy assignment
  and pile-up masking, because unphased overlap mixes both parents at every
  locus and pile-ups dominate it. Gaussian smoothing over bins is for
  display only, since segment ends carry the inferential signal.
- Jordnatur is a dated attribute of a farm, not part of its name. Written
  beside a name ("Possarp Skatte") it goes into the place's `jordnatur`
  list, since it can change. As a compound ("Ödeshögs Skattegård") it names
  a farm of its own; one farm under different compounds in different years
  is joined by hand with a note.
- The gazetteer's parish is the congregation, identified by its Wikidata
  item for that era. Archive, socken and town are separate entities; when
  the evidence doesn't pick a congregation, a record stays at its archive.
  Dated names and mergers are attributes of one entity, never part of a
  key; old keys become aliases. *Adopted 2026-11-10, not implemented yet:*
  it reverses the earlier folding of Gränna's lands- and stadsförsamling
  into one parish, which the gazetteer still does (roadmap: places).

## Related tools

This project reads several of these tools' outputs and leans on public
archives; it does not replace them.

| Tool | What it does | Here |
| --- | --- | --- |
| [Genetic Affairs](https://dna-explained.com/2022/02/21/autokinship-at-gedmatch-by-genetic-affairs) | AutoCluster, AutoSegment, AutoTree, AutoKinship | AutoCluster runs are read |
| [DNA Painter](https://dnapainter.com) | Manual chromosome mapping, WATO | backups are read, and the painting is written back |
| [GEDmatch](https://www.gedmatch.com) | One-to-one and one-to-many comparisons | one-to-one pages validate the phasing |
| [Borland Genetics](https://borlandgenetics.blogspot.com/2024/09/explore-advanced-chromosome-mapping.html) | Ancestor DNA reconstruction from relatives' raw data | a different route to grandparent copies |
| [BanyanDNA](https://www.yourdnaguide.com/ydgblog/wato-plus-vs-banyandna) / WATO | Ranks pedigree hypotheses from shared cM | relationship hypotheses without segment positions |
| [Gramps](https://gramps-project.org) | Open-source genealogy program | opens the store's GEDCOM export |
| [Underlay](https://underlay.mit.edu) | A distributed graph of assertions with provenance | the model for how assertions are stored |

Archives and open data: [Riksarkivet](https://riksarkivet.se), [Wikidata](https://www.wikidata.org), [OpenStreetMap](https://www.openstreetmap.org).
