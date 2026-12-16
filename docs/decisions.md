# Decisions

What was chosen and why, with the date where it was settled; proposals not
yet in code say so. The principles and core terms are in
[concepts.md](concepts.md), every term in full in [glossary.md](glossary.md).
Read the entries for an area (phasing and placement, accessions and
retraction, scope of the genetics, privacy, views, places) before changing
it, and before going against an earlier choice.

## Decisions

- A probabilistic HMM rather than rule-based visual phasing: it weighs
  near-coincident crossovers instead of failing on them.
- A name join whose shared cM the tree path contradicts is **dropped**,
  not flagged (2026-12-15). The test is a band, not a point, and its two
  ends are read differently (2026-12-16). The ceiling is the simulated
  99th percentile: sharing far more than a path allows is the signature
  the test exists to catch. The floor is the simulated **minimum**, not a
  percentile, because sharing less is ordinary luck and how much less is
  meaningful varies by path — first cousins never fell below 408 cM
  against a median of 839, second cousins once removed reached 7 against
  117, so one percentile would assert a confidence the simulation does
  not have wherever the low tail is long. A minimum is strict where the
  distribution is tight and permissive where it is not, and is nobody's
  invented number.
  The cM a path predicts is what ONE person shares, so the band is asked
  about the donor who shares most, never a family's sum. On one family it
  rejects 7 joins of 19. One is a true impostor at 14 times its band; the
  rest share 1.1 to 2.8 times more than the path predicts and sit in one
  endogamous region, where the tree is likelier to be missing paths than
  the join to be wrong — but a lineage code the DNA contradicts is not
  evidence whichever is true, and the copy model cannot weigh a claim it
  has no reason to doubt. They are kept in `assertions_rejected.csv` to
  be read back, not thrown away. A confirmed `[[identity]]` is a
  researcher's assertion and is reported but never dropped.
- A branch declared endogamous (`[[endogamy]]`, 2026-12-16) suppresses
  the **ceiling only**, never the floor: unrecorded paths add shared DNA
  and never remove it, so a join sharing too little is not excused by
  them. This is what keeps a declared branch able to reject anything at
  all. Spared joins are still written to `assertions_rejected.csv`, with
  `kept_because` naming the branch, because a flag that silently passes
  what it excuses cannot be audited.
- A join through a declared endogamous branch is weighed down by a
  **measured** factor rather than a chosen one (2026-12-16): the
  simulated median for its path over the observed total, which is the
  share of the shared DNA that path can account for. Chosen constants
  were rejected here because any value would have been picked by looking
  at the matches it was wanted to keep. The discount applies to a
  confirmed `[[identity]]` as well: endogamy undermines the lineage code,
  not the identification, and those are separate claims.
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
  withdrawn consent ([concepts.md](concepts.md), principle 7).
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
- Data by kind, each kind with one home (2026-12-14; in code step by
  step, data.md says how far). **Reference** (the gazetteer, the genetic
  map, historic maps, archive pages older than 110 years) and
  **licensed** data (pages behind Riksarkivet's login, fetched with one
  person's cookie) live in the **shared store**, outside any family's
  folder: families point to it, never copy it. A family's folder holds
  only its own: accessions, hand-kept notes, store edits (all private,
  DNA the strictest) and what is rebuilt from them. Why: the shelf was
  copied between families (5 GB, a quarter of it twice) and the genetic
  map sat among one family's downloads, next to its scanned maps.
- The repository holds nothing private (2026-12-14): beside it, each
  family's data folder (`Data/<family>/`, with its `family.toml`) and the
  shared store (`Data/Shared/`), under one project folder; the repository
  finds a family through `FAMILY_CONFIG` or a git-ignored `family.toml`
  link, and reads the paths in it from the file's own folder. The
  `PRIVATE:` commit that carried the data on top of `main` is retired.
  The data folder is not versioned; its hand-kept files go to a private
  cloud folder as plain text, at most daily
  ([privacy-workflow.md](privacy-workflow.md)). Why: data and code in one
  history needed a guard on every rebase and push, and the shared store
  had no clean place beside either.
- Taint (2026-12-14): names and kit ids from a family's data are
  tainted, kept out of everything committed by a check (`sg taint`) rather
  than by care alone; examples are generic. The words come from the data
  folders, so the check itself names no one and runs on any family.
- Open by default for the public audience (2026-12-14): whatever the
  rules let through is meant to be public, people included, not only
  places, maps and demos.
- The public build's rule (2026-12-14, replacing "dead more than 100
  years"): nothing dated within the last 110 years is published, the
  archive licence's span, so one cutoff serves both. A person is **open**
  when born before the cutoff (undated people get a birth estimated from
  relatives, about 25 years a generation; still unknown is never open).
  Two kinds of people stay in as **placeholders**, without name, dates,
  events or tree id: the siblings of an open person (a family keeps its
  size), and the chain from the proband up to the open ancestors (the
  lineage code still says "grandfather"). Everyone else is left out. An
  open person's data younger than the cutoff goes ("died after 1916").
  The DNA columns, other people's trees and free text that cannot be
  checked mechanically stay out. The rule is a filter in site.py over the
  data the views already build, and a verifier refuses a build with a
  late date, a late-born name or a tainted word. Anonymising the chain
  keeps the living's names and dates off the page, not the relationship:
  the site is the maintainer's. Living people are never opened by hand.
  12-15: a citation is dated by its event and its volume's span, not by
  any year on it (an archive's span in a source name dropped half of
  them); each archives field declares its public kind beside the view's
  columns (archivesview.FIELDS: date, label, source, private, open), and
  a field without one stops the build, so the rule never guesses what a
  column holds (it blanked the shelf image, taken for a local path).
- Research notes and tree notes are public material too (2026-12-14):
  the maintainer opened them under the same rule. Free text cannot be
  filtered mechanically, so each note is judged before it goes in (by
  whoever builds, the agent included): one about open people only, with
  nothing younger than the cutoff and no DNA, goes in; one that names a
  living person or carries match data stays out or is cut to what may
  show. The archive's shelf is not copied to the public build: images
  link to Riksarkivet, which serves them openly.
- Views stay static, with no backend: one build of the same pages for
  each **audience** (the maintainer, a contributor with a snapshot, the
  public), which differ by what the build lets in and by where the
  folder is served (serve.py, a zip, GitHub Pages) (2026-12-14). Three
  rules decide what an audience may see, declared together in one
  place, each row tagged where it is made and filtered by the build
  rather than scrubbed afterwards: **licence** (a page within 110 years
  of its volume's last year, and the text read from it, stays with its
  fetcher: Riksarkivet's terms), **living** (born within 100 years and
  no death recorded: not public) and **DNA** (never public). The first
  two are dated and move with the clock; a build says its date.
- The **commons** (2026-12-14, a direction, not code): a public layer of
  assertions shared between families, after the Underlay. Each
  assertion is signed by its author and nobody edits another's; trust is
  each reader's own (the evaluation layer), and so is scope: a family's
  tree is a view, a rule over the graph and its own private assertions
  (the maintainer's: descendants of a couple, their spouses, the spouses' ancestors
  on request, never those ancestors' other descendants), not a site
  with walls and an editor. Persons in different trees are joined by
  `same_as` assertions that can be retracted, never merged; nothing
  assumes one tree holds everyone. Shared first is what is already
  neutral between families: archive pages and their readings, places,
  then people long dead. Pulling another's commons is an accession, so
  it can be retracted or re-weighted whole. Why: a vendor's family site
  bundles storage, authority and scope, and so needs an owner who pays,
  an editor who polices and walls that relatives in-law cannot see;
  Geni's one merged profile per person makes edit wars.
- Lineage codes belong to a **frame**, a root person in the one graph,
  never to the system (2026-12-14, adopted; code later, roadmap). Each
  donor's segments are placed in the donor's own frame (the donor's own F
  and M copies); a code moves between frames only through shared
  ancestors: up to an ancestor's frame it gains a prefix (a mother's F is
  her child's MF), down to a descendant's it loses one, and between
  cousins only what lies above their common couple translates, the rest
  being outside the other frame. The **proband** is a family's default
  frame, the one a view opens on and may change, not a constant the
  code assumes. Lineage colours are keyed to ancestors, taken from the
  family's default frame, so one ancestor keeps one colour in every frame
  and ancestors outside it are neutral; a view that colours by side
  ("the father's side") says it is relative to its frame. Why: one
  proband worked for full siblings, who share a frame, and broke with
  their mother as a donor; a kit held for a second cousin shares a
  frame only above one couple.
- DNA stays out of the commons, and so does who matches whom, even
  between people whose trees are public (2026-12-14). Transparency (Brin's
  transparent society) is the stance for the records of the dead and for
  our methods, not for genomes. Open: an ancestral genome reconstructed
  from descendants' kits (Borland's kind) is derived from living people's
  DNA and stays private until decided otherwise.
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
- **Ways of working** (2026-12-15, [working.md](working.md)): a common
  core of five rules plus the session's kind of work, instead of every
  rule for every session, since each agent carried the whole checklist
  and followed it unevenly. Settled with it:
  - Five kinds of work for now: feature, explore, sources, research, tend.
    Revisit at a close if a session fits none.
  - Research runs on main's checkout, so private data is only ever
    changed by code that has landed, and the tool is not patched while in
    use. If research needs a branch's tool, the branch lands first.
    Revisit if this proves too strict.
  - The gnome (tend) runs when CJ asks for it; its first area is the web
    client.
  - The Wednesday close is a session CJ starts, not a scheduled task:
    topic branches live in local worktrees, often unpushed. Its draft
    appears in that conversation, and its record goes into the changelog
    commit's message.
  - The changelog goes by week, one line per topic from the commits'
    `Changelog:` trailers, instead of by day and amended later
    (`sg commits`, 2026-12-16).
  - jj is dropped for now: git worktrees only.
  The two skills for the close and the gnome are additions too. Is there
  already a way? No: the close and tidying happened by chance. Waypoint 1.
  Kill test: if the close isn't run on three Wednesdays out of the first
  six, or the gnome hasn't been asked for in a month, revisit the shape.

## Epistemic kind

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
