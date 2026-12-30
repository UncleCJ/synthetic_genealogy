# Glossary

Every term in full, with the code that holds it and when it was settled.

## Terms

- **Proband:** the person the lineage codes and Ahnentafel numbers start
  from (`proband` in `family.toml`): since 2026-12-14 a family's default
  **frame**, not a constant of the system. Latin *probandus*, the one to
  be examined; in medical genetics the index case, in German genealogy
  the Ahnentafel's number 1 (Kekulé von Stradonitz, 1898).
- **Frame** (2026-12-14): a root person in the one graph, from which
  lineage codes and Ahnentafel numbers are read. Every donor has one; a
  code passes to another frame only through shared ancestors
  (decisions.md). Today codes are computed from the proband.
- **Declared endogamy** (2026-12-16): a branch the researcher says the
  tree is short of, named by lineage code in an `[[endogamy]]` entry. Its
  families marry each other across generations, so a match there is
  related by the path we hold and by others we do not, and shares more cM
  than that one path predicts. Declaring it stops the cM test rejecting a
  name join for sharing too much through that branch, and nothing else:
  the floor still applies, since unknown paths only ever add DNA. It
  describes the state of the tree, not of the families — a branch stops
  being endogamous for us once the missing paths are recorded. The
  warning that comes with it: the same unrecorded paths make the branch's
  lineage codes unreliable too, so a declared branch buys coverage and
  spends accuracy — which is why its joins are also weighed down by the
  share of their cM the named path accounts for (decisions.md).
- **Donor:** a person whose DNA data we hold (a raw kit, a match list), as
  in data donor. Matches are the people a donor's data is compared with.
- **Kit:** one person's test at one vendor; a donor can have several.
- **Taint** (2026-12-14): a word that marks private data: a family's
  names and kit ids (family.toml's match_filter, `display`, `ftdna`, and
  `notes/taint.txt`). A line that carries one must not be committed
  (`sg taint`). Not the sense of tainted input in security analysis,
  though close to it.
- **Custodian** (2026-12-14): the person who holds a donor's data and its
  consent and administers the kit (a vendor's "kit manager"), often not
  the donor; a family's researcher may be custodian of a cousin's kit.
  Consent is given to, and withdrawn through, the custodian.
- **Accession:** a received file, recorded with its accession date,
  source and scope; to accession is to receive one. Segment lists and
  match lists are accessioned per donor, vendor and date, and compared
  with earlier accessions. The **accession register** is the family's
  `notes/accessions.toml` (segment_exports, icw, gedmatch_pair), kept
  apart from family.toml's settings. The tree is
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
  scope (whether it counts: [decisions.md](decisions.md), placement).
- **Rule pack** (2026-12-16): a TOML file of knowledge about sources,
  read by `sg/common/rules.py` (rules(5)): a kind (only `format` so far)
  and its rules, each with examples. Packs are layered: those shipped in
  `rules/`, then the family's own in its data folder's `rules/`; a later
  pack replaces one with the same id. A pack is used only while its
  **self-test** passes: every example of every pack in use still
  identifies as its own rule.
- **Format, signature, column map** (2026-12-16): a format is a pack rule
  for one kind of file from one source (a platform's segment list, a
  GEDCOM). Its signature tells it apart: the fields it requires among the
  file's headers, or patterns in a text file's head. Its column map says
  which headers each **field** goes by; a field is our name for a column
  (chrom, start), a **header** the file's own, in any spelling or
  language, compared without case or extra spaces.
- **Intake** (2026-12-17): working out what the files in `input/` are,
  by content and the formats' signatures, and drafting the accession
  register and family.toml from them (intake(1)). It drafts; the user
  confirms whose kit is whose.
- **Readable copy** (2026-12-17): a received file as its reader takes it
  (UTF-8, comma-separated, out of its zip), written by intake to
  `cache/intake/`; the original in `input/` is never changed.
- **Masked value** (2026-12-22): a value's form without its content,
  letters as `a` and digits as `9` (intake(1)). The distribution design's
  "shape"; in intake a *shape* is what sort of file it is.
- **Fingerprint** (2026-12-22): a short hash naming a problem in a report,
  the same for everyone who has it (report(1)). Not the pipeline's
  fingerprint of a step's inputs, which tells whether they changed.
- **Unlock map** (2026-12-22): which views and pipeline steps a family's
  files make possible, and which kind of file would add the most
  (check(1)); read from the pipeline's own requirements (`NEEDS`).
- **Meiosis and crossover:** each person carries two copies of every
  chromosome, one from each parent. Making an egg or sperm, a parent's two
  copies pair up and swap stretches at a few points, the crossovers, and
  one mixed copy goes on. So a zygote becomes a person carrying, from each
  parent, a mosaic of that parent's two copies. One centimorgan (cM) is the
  length with a 1% chance of a crossover per meiosis. A shared segment is
  a stretch that came down one path between crossovers.
- **End and breakpoint:** an end is where an observed segment starts or
  stops; a breakpoint is the inferred position of a crossover.
- **Spot:** a place where ends of different lines cluster within
  tolerance, read as one break; a segment running past it vetoes it, and a
  cluster running one way only (all starts, or all stops) is where the
  chip's SNPs run out, not a crossover (`grandparent_copies.edges`).
- **Stretch group:** the matches and donors whose segments cover one
  stretch of one copy, each with a weight, and the pairs that abut at its
  spots, which say the two are *not* on one ancestor's segment there
  (`stretch_groups.py`, [design](design/stretch-groups.md)). Not a
  **cluster**, which in this project is always an in-common-with cluster,
  and not a triangulation group: we see each match against a donor, not
  the matches against each other.
- **Cluster footprint** (2026-12-30): where one cluster's members sit on
  one donor's copy: the stretches two or more of them hold in common, each
  with its **depth**, how many are on its deepest place. Run on one copy at
  a time, named by a lineage code, since abutment across two copies is no
  evidence at all (`footprints.py`,
  [design](design/cluster-footprint.md)). It is the **stretch group**'s own
  grouping with the match as the line, and not a triangulation group for
  the same reason: the members match the donor there, not each other. It
  names no ancestor — the cluster is a putative ancestor we have no name
  for, and the footprint is the part of them we can see.
- **Cluster index** (2026-12-30): one row per cluster of one run — its
  size, how many members are placed, the lineage code holding most of
  their placed cM with its **share**, and its deepest stretch — which is
  where browsing by cluster starts (`footprints.index`, cluster_view(1));
  cut to one code, it is what an ancestor's page carries. A cluster
  belongs to its run: Genetic Affairs cuts each donor's list afresh, so
  the same people appear under several numberings and two runs' clusters
  are never pooled.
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
  -dotter), which repeat (2026-11-11), the more so when the vendor's
  shorter name matched only part of the tree's (2026-12-27).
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
  rival assertions (the contested paternity, roadmap waypoint 5). Today only groups
  exist: "siblings of X" links to one, possibly unnamed, couple, which
  pools its members' evidence. A slot is addressed by its lineage path from
  the child, and becomes a node only when evidence lands on it; pedigree
  collapse is an identity assertion joining two slots.
- **Union and sibling kind:** a union is a GEDCOM family, a couple and
  their children; a partner may be unrecorded, which is someone unnamed,
  not someone else. Sibling kind is derived from unions, never stored: full
  (one union, or the same couple twice), half (unions with different
  recorded partners), *at least half* (different unions, a partner
  unrecorded: DNA can settle it), step (only through a parent's union, no
  shared DNA). `gedcom_io` (`sibship`, and an unrecorded partner standing
  in once per union for kinship) and the family page apply the same rule.
- **Kinship class** (2026-12-30): how a tree person stands to the root of
  a frame, today the proband (`lineage.kinship`). Everyone has exactly
  one, the first that fits: *self*, **ancestor**, **relative**, **spouse
  of relative**, **connected**, **unlinked**. It is read from the tree's
  links as they stand, so it is no better than they are (relation
  evidence). The code has five classes so far: it returns `unlinked` for
  connected too. A class, not a number: the *kinship coefficient* is
  computed over tree paths (`gedcom_io.kinship`, Malécot) or estimated
  from genotypes (`vphase.check.kinship`, KING-robust phi).
- **Branch** (of a person): the part of the proband's pedigree their
  kinship runs through, at grandparent level or shallower. An ancestor's is
  the start of their own codes; a relative's is the deepest ancestor all
  their paths pass (the **`via` node**), so a first cousin through a
  grandparent couple is F, not FF or FM; siblings and descendants, with no
  such ancestor, get `sib`. A spouse of a relative takes the branch of
  whoever they are the partner of. Not a git branch (**branch output**).
- **Blood relation:** a path through biological parent links only, to a
  shared ancestor or straight up or down; adoptive and foster links do not
  count. Ancestors and relatives are blood; the other classes are
  **non-blood**. Non-blood says the tree holds no such path, not that
  there is none.
- **Ancestor:** a tree person reached from the root by parent links alone,
  so one with a lineage code of their own, or several under pedigree
  collapse. Always the direct line, never "someone long ago". One the tree
  does not hold but evidence outlines is always called an *unnamed*
  ancestor (**parent slots**), and has no class.
- **Relative:** a blood relation who is not an ancestor: a **descendant**
  of the root, or a **collateral**, who shares an ancestor with the root
  without being above or below them (sibling, aunt, cousin). The codes
  beside a relative are those of the shared ancestors, not their own.
- **Spouse of relative:** a non-blood partner, in a recorded union, of the
  root, an ancestor or a relative; marriage is not required. A partner who
  is also blood keeps the blood class. A spouse has no lineage code, so no
  DNA of the root's is placed on them; their children with a relative
  carry their DNA all the same.
- **Connected:** joined to the root by family links, but neither blood nor
  a relative's spouse: a spouse's parents, a half-sibling's other family,
  an adopted child.
- **Unlinked:** no family link to the root at all, by blood, marriage or
  adoption: an island in the tree file, left out at import
  (`gedcom_io.linked`).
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
- **Look** (2026-12-26): one source asked about one person on one day, and
  what it said, `none` included — "nothing there" is a result with
  provenance, not a blank (`notes/deaths.toml`, deaths(1)). A look names
  its **scope**, what it searched by (name and birth year), so that its
  absence means something: absence is observed only inside a scope, as for
  an accession's panel. A look at a source that keeps growing goes stale
  and is made again; at a closed source it is made once. Not a **loose
  end**: that is where a life path stops, the question; a look is one
  attempt at answering it, and one person's question takes several.
- **Volume and reference code:** an archive volume as Riksarkivet writes it
  (series/volume, `A II a/3`) within an archive identified by its reference
  code (`SE/VALA/00204`). The series follow the archive schema
  ([records.md](records.md)). A volume's **span** is the years it covers,
  its **coverage** the congregations it covers.
- **Congregation (församling):** the unit the church books were kept by,
  dated; distinct from the socken (territory), the archive (kyrkoarkiv) and
  the town (stad).
- **Record creator (arkivbildare)** (2026-12-14): the office whose archive
  holds a record: the parish (kyrkoarkiv), and beside it a parish's court
  (häradsrätt) and fögderi (häradsskrivare, kronofogde), reached through
  its **härad** ([archive-sources.md](archive-sources.md)).
- **Jordnatur:** a farm's tenure (krono, skatte, frälse): a dated attribute
  of the farm, not part of its name.
- **Focus, lens, page, overlay** (2026-11-14, [views.md](views.md)): a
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
- **Commons** (2026-12-14): the public layer of assertions shared
  between families: signed by their authors, weighed by each reader,
  scoped by each reader's rule; no editor, no walls. Never DNA or who
  matches whom (roadmap, direction; decisions.md).
- **Shared store** (2026-12-14): the folder outside any family that holds
  reference data (gazetteer caches, genetic map, historic maps, archive
  pages) and licensed pages, set by `[shared] dir`; families point to it.
  Today's seed of the commons, on one machine.
- **Audience** (2026-12-14): who a build of the views is for: `me` (the
  maintainer, everything), `contributor` (a snapshot: no licensed pages
  or their text), `public` (also no living people and no DNA). The rules
  are licence, living and DNA (site(1)).
- **Erratum:** a correction kept beside the master data, with was/now, a
  source and a key that survives new accessions.
- **Kind of work** (2026-12-15): what a session is for, one of feature,
  explore, sources, research or tend (docs/working.md, section 2). It
  decides where the session works, what it may write and when it is done,
  and goes in each commit as the trailer `Work:`. Not "kind" alone, which
  is taken (kind of state, epistemic kind), nor "build" (a build of the
  views for an audience).
- **Branch output** (2026-12-15, design/branch-outputs.md): the rebuilt
  output of one branch's code, in `output/<branch>/` with a `BUILD.json`
  saying what it is and what to look at.
- **Wednesday close** (2026-12-15): the weekly session in the main
  checkout that lands finished branches, writes the week's changelog from
  the `Changelog:` trailers, reviews the week's additions and tags main
  `week/YYYY-Www` (docs/working.md, section 3).
- **Golden path** (2026-12-15, Spotify's sense; Netflix's paved road):
  for each common task, one supported and documented way, kept smooth.
  Before adding a second way, say why, or retire one (docs/working.md,
  section 1).
- **Gnome** (2026-12-15): a tend session, one area of the code per run,
  for tidiness, simplicity, performance and alignment with what was
  decided, with outputs proven unchanged
  (docs/working.md, section 5).
- **Step status** (2026-12-16): how a pipeline step ended: ok, warned,
  skipped (with the reason) or failed (with the error). The distribution
  design's "stage status"; a pipeline step is not a *step* on a life path.
- **Build record** (2026-12-16): `BUILD.json` beside a pipeline run's
  output (a branch output's, once those are built): which code made it
  (commit, branch, dirty, pushed), on what system, and each step's status
  (pipeline(1)).
- **Source link** (2026-12-16): a link from a page or a message to the
  doc or code behind it, at the version that made it: pinned to the
  commit when GitHub has it, else to main, "may differ"
  (`version.source_url`).

## Retired terms

- **unlinked** (someone joined to us only by marriage or adoption) →
  **connected** (2026-12-30); unlinked now means no family link at all.
  Code still says `unlinked` for both (`lineage.kinship`), renamed when
  next touched.
- **golden path** (2026-11 to 2026-12-15) as the roadmap's direction and
  ordered waypoints → **direction and waypoints**; golden path now has
  Spotify's sense.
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
