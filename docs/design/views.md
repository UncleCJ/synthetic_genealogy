# Views: what comes next

The designs behind the roadmap's view items (waypoint 2), in detail. What
exists is in [views.md](../views.md); the roadmap says what is open.
Section numbers below are the old roadmap's (before 2026-12-16).

Six pages today (Family, Geography, Archives, Genome, the match report,
the locus view) and the shelf's image viewer; [views.md](../views.md) reads
them through the model (focus, lens, page, overlay). Each page chose its
own focus and address, and they link to each other unevenly. This section
holds what they share and what comes next; the last part orders it by
effort.

Views as **lenses on one shared focus** (proposed 2026-11-12): a group,
one person, or a comparison set of two to five. Each lens draws one
shape (map, graph, timeline, segments, documents), never calls another,
and edits only by writing assertions, so undo is retraction. One lens
per concept (one records view, reached from everywhere); counts first,
detail on demand; uncertainty drawn the same way everywhere; empty
lenses hidden; every state addressable by URL, as the two views are
today. Before building one, a design on paper per lens (focus, what it
draws, what it reads, which assertions it writes) gives the list of
questions the store must answer, and rounds 1 and 2 are checked
against it. The model separates lenses (one shape) from pages (lenses
sharing a focus) and adds overlays keyed by person or lineage code
([views.md](../views.md)); Family is a page, and its tree lens is pulled
out when a second page needs it.

### Focus selection

Proposed 2026-11-23. A focus is a set of things of one kind, chosen by
rules. Geography's facets choose events only, and only by the event's own
values: `type=birth&place=Källeryd/Hagelstorp` draws the births at
Hagelstorp, not the people born there with the rest of their lives, and
nothing can ask how far someone moved or where they were last seen.

**Kinds.** Received or kept: people, events (a person at a place and
date), places, volumes. Derived, computed in the pipeline as rebuilt
tables, never kept:

- **Steps:** consecutive places on one person's life path, with from, to,
  years, the time between and the distance (great-circle between the
  place points; a parish point makes it approximate, and says so). "Moved
  more than 30 km" is a rule on steps.
- **Loose ends:** where a path stops without a death or burial: the last
  dated place, the year, the age then, and whether the volumes that would
  continue it (the next household examination, the moving records) exist
  and are open. Ranked by nearness to the proband and by how
  answerable they are, they are leads, not errors; an emigration note
  ends a path with a known continuation.
- Later: gaps (a stretch of a path between two records, `residences.py`
  today) and the union web's households at a date.

Both wait on the life path as a concept (Geography, below): which events
and records make a path, their order where dates are vague, and how
precision carries into a distance.

**Rules.** A rule names a kind and a condition on its values, or on a
linked kind through person, place or year: people by their events (born
at a place, any level of the hierarchy, a year span optional), by lineage
code, by descent from a person to a depth, by surname with its variants,
by occupation, by linked match or kit, by open errata, by an event
without a source; places by their people (where a line lived); steps and
loose ends by their person and by their measures (distance, years, age).
Clauses joined by "and". A person focus is a people rule of one.

**Select or mark.** A rule either narrows what is shown (select) or
highlights within it, the rest faded (mark): select the ancestors, mark
their steps over 30 km; select a branch, mark its loose ends before 1900.
In the address: `sel=` and `mark=`, each `<kind>:<rule>`, e.g.
`sel=person:born@Källeryd/Hagelstorp`, `sel=person:line@FMF`,
`mark=step:km>30`, `mark=end:year:-1900`. Today's facets stay as the
event filter under a selection.

**Where it runs.** Derived kinds and their measures in Python (a module
beside `stays.py`, reading the store and the gazetteer), written as
rebuilt tables, so the pages only compare values; one rule parser in
Python (page writers, `sg store_query select <rule>`) and a JS twin
emitted from Python (as `FOLD_JS` is), tested on the same synthetic
cases. Descent and ancestry rules need parent links on the page, which no
view embeds today: the first case for a shared people table (below, how
the views get their data).

**Named selections** once a rule is reused: hand-kept
`data/notes/groups.toml` (name, rule, note), offered as a menu; a
hand-picked list (the comparison set) is a rule of ids.

**Counts first:** a selection opens on its size, year span, main
parishes and branches, and how many have sources and matches; steps on
their distances, loose ends on how many are answerable.

**Pages** that take a selection: Geography (people's events, steps as
arrows, loose ends as open markers), Archives (the volumes covering the
places and years, and the volumes that would close loose ends), a
timeline lens (lifelines by birth), Genome (matches whose path ends in
the people). Family keeps a person focus but can mark the selection's
members.

**Order:** people rules on Geography (born, lived, died at; lineage
code), with `sel=`/`mark=` from the start; then the life path settled
and steps with distance; then loose ends with the volumes that would
close them.

Built (the changelog, 2026-11-23): people rules on Geography with `sel=`
and `mark=`, the life path, steps and loose ends. Open: the Python twin
and `sg store_query select`; named selections; other pages; descent rules
(need parent links on the page); steps summed per parish pair; loose ends
in Archives and the work list; the cache holds inventories only for
archives once looked up.

### Linking

Proposed 2026-11-23. The nav bar carries the focus to every page. Inside
the pages, Family links to Geography and Archives; Geography and Archives
to each other and to Family; Genome to Family; Archives and Family to the
shelf (⌂). Nothing inside a page links to Genome, and the match report and
the locus view are reached only by hand.

- The links inside the pages still build their own addresses; they move
  to `linkTo` (`pages/shared/links.js`) when next touched.
- Every mark that names a person, place, volume, lineage code or match
  links to the page for it: a click moves there, a context link
  (glossary) keeps the current page.
- Missing links, first: Family → Genome per person with linked matches,
  and per ancestor once the ancestor focus exists; Genome → Geography (a
  match's tree path as a footprint, section 8); the shelf viewer → the
  people citing a page.

### Geography

Refinements (proposed 2026-11-23), roughly in order:

- Selections as its focus (above): `sel=` and `mark=`, steps as arrows
  (marked over a distance), loose ends as open markers; the facets keep
  filtering events.
- One row is one event: a marriage drawn once with both spouses, so the
  histogram and legend count what the table counts.
- Place precision drawn: a farm as a dot, an event placed on its parish
  point as a ring, so a cluster at a church isn't read as a village.
- Time as a control: a year scrubber showing who was where in a window
  (stays and events), the rest faded, as the lifelines read.
- Steps of a selection summed per parish pair: where the people born
  here went.
- A place card on click: hierarchy and dated names, the people there by
  decade, the volumes covering it (the archives panel below), links to
  Archives and the shelf.
- A country facet (section 7).

Open from before:

- Geography against the lens model (noted 2026-11-14): its focus is
  loose (a group by facets, with a Person facet beside them), and its
  table lists events of mixed kinds: tree events, citations and stays,
  with household examinations shown as such rather than as stays. To
  settle: what one row is, and whether the focus is a group, a person
  or both. The Relationship facet rests on assumptions to revisit:
  ancestors also count as relatives, spouses are taken as not
  relatives although a spouse's family in the tree would be neither,
  and unlinked people are left out for now; "ancestors" could become
  a toggle instead of a value. The Family branch facet is oversimplified
  too: only ancestors carry a branch, so F and M select the parents
  alone, and the proband, siblings and anyone off the direct line fall
  outside every branch. A branch could mean everyone whose kinship
  runs through that line (the drill-down below), with F and M as its
  first level. A relative's branch is the proband's ancestor all their
  paths pass (a paternal first cousin: F), which is how they are
  related, not which ancestral line they belong to; the two may need
  splitting. An adopted relative carries a branch at all, though no
  DNA comes that way (the store keeps the pedigree type).
  "Unlinked" means two things: in `gedcom_io` a person with no family
  link to the proband (dropped at import), in `lineage.kinship` one
  linked but neither a blood relative nor a relative's spouse (a
  half-sibling's mother's family, a spouse's parents). One of them
  needs another name. Branch, Relationship and Surname count people;
  Event type, Parish, Layer and Person count events ("n events"), as
  they split one person's events (the split is listed by hand). The
  time histogram and the colour legend still count points, and an
  event of two people (a marriage) is two points, one per spouse.
- An archives panel in the geography view: the volumes and pages of
  the parish or place in view, beside the map. Both views are built
  after the steps they read (volumes, store, places), a second stage
  once the pipeline drives the records tools.
- Map layers (maplayers(1)), open: Generalstabskartan, häradsekonomiska
  kartan and laga skifte maps by control points against the ekonomiska
  kartan; Lantmäteriet's historical orthophotos (1949–2005, a WMS behind
  credentials, so through serve.py); the chosen layers and opacity in the
  address.
- Old maps of the gazetteer's farms (maplayers(1), gazetteer/oldmaps.toml),
  open: place more, in order of family weight (Toretorp, Stava, Berga next);
  a page in serve to click the pixel side of a matched point on the scan
  (today read by eye from crops) beside `--candidates`; laga skifte and
  storskifte maps through the same matching; Lantmäteriet's maps (LMS, LMM)
  that have no Riksarkivet image, onto the shelf.
- Family branch as a drill-down, generation by generation: M as the
  superset of MF and MM, MF of MFM and MFF, and so on (today one
  grandparent branch at a time). Ancestors already carry their full
  lineage codes; relatives carry only the grandparent branch of their
  closest shared ancestors, so deeper levels need that path at full
  depth from `lineage.kinship`, and pedigree collapse puts one person
  under several codes.

### The family page

- The family page, open: the person section as a life narrative (the life
  path, under Geography), references tied to the claims they support
  (span against events), comparison focus, the contested parentage drawn
  as rival parent slots, household entries linked child to adult. The
  People view's lifeline (volume years per parish, gaps, moves) could
  return in it; until then `residences.py` lists the gaps. For keeping the
  shape in sight while walking: relatives coloured, paler, by where their
  branch leaves the proband's line, and people reached by marriage dashed
  or plain; people reached only by marriage and with no matches or
  sources dimmed, as candidates for pruning in the master tree; an
  overview of where the focus sits beyond the four generations shown.
  The union web (people joined by partner links: a widow's next husband,
  his late first wife, step-siblings), sliced at a date by the unions
  standing then, as the household the examination books should show; the
  lens still says half-sibling where the kind is open.
- **Context of a life**, open: household size beyond a rough count (farm
  headings to split households; titles boxed apart); care of elderly
  relatives beyond the few elders read; neighbours (tree people on
  adjacent pages); the parish's own context (epidemics in the death book,
  famine years); the quick back-and-forth steps left (127, from the tree's
  residence entries) as fix notes.
- **Relation evidence** (`relations.py`), open: marriages; a count of seen
  links per generation on the page; a link not found as "machine" because
  the check found the child's baptism row alone (the entry names the
  parents, the OCR does not read them); a rule that holds new parents
  above a link not yet seen.
- **Spreading the mesh:** drawing the tree on a time axis rather than
  by generation, so the drift shows (a cousin's children can be older
  than the proband); the household lifelines are the local first step.
- **Match counts on the pedigree** (proposed 2026-12-21, after a
  genealogical society's tool that colours a printed pedigree by how
  many matches pass through each ancestor): an overlay on the tree lens,
  not a lens of its own; it asks how many matches back each ancestor,
  where the genome lens's ancestor focus asks where their DNA lies. The
  counts come from the placed matches' lineage codes, not from paths
  listed by hand. Per ancestor two numbers: the matches passing through,
  and those whose `via` node is this couple (k for 2k, 2k+1), drawn on
  the couple's join. Counted per path, so pedigree collapse and matches
  with several paths add up as on the pedigree itself. In the shared
  vocabulary: the box keeps its lineage colour, the count is a bubble,
  an ancestor no match backs fades, weak or rejected placements and
  declared endogamy count lighter. Clicking a count selects those
  matches by lineage code (`sel=`), with a context link to the genome
  lens's ancestor focus: the tree as a way into the match list. First
  step on the family page's four generations; later, per donor in a
  frame, depth past four (a printable page wants six), and the count
  against an expected one (a branch with many tested descendants draws
  more matches), drawn lighter as derived. A mockup drew the same
  overlay on the family page's pedigree and on a six-generation tree
  running right (`experiments/match_counts/`) (decisions.md, Visual vocabulary); on the family page the
  top row's rings and marks for lines going further up crowd it.

### The genome lens

The **genome lens** (design in
[genome-lens.md](genome-lens.md)): one segments
lens with donor, ancestor, match and locus as focus kinds, reading the
copy model's blocks and verdicts. The donor focus is built
(`genome.html`); the painting PNGs stay until it also draws segment ends
and crossovers, and the showcase has no genome page yet (its nav links
one). Open, in order:
ancestor focus as templates (a code's interval sets per donor and
copy, `intervals.IntervalSet`) with a link from the
family page; match and locus focus, folding in `match_view`'s browser
and `locus_view`; a match scored against the templates (holes where
the ancestor's DNA lies, siblings' absence within complete panels;
`copy_model.match_branches` on real data); matches grouped by which
donors share a stretch (a group focus); later, writing placement assertions, which waits on
how the views get their data.

### Other perspectives

Proposed 2026-11-23: pages reusing the lenses on new kinds of focus,
ordered by what they give for the effort.

- **Farm history** (a place below the parish): who lived there, as
  household lifelines over time from stays and events; the farm's names
  and splits as met; the volumes that cover it. Mostly a timeline lens
  over a people selection by where they lived.
- **The work list** (the tree): what needs doing, person by person,
  nearest the proband first: events without a source, dates against a
  cited record, errata waiting upstream, empty parent slots, implausible
  ages (a mother over 50 or under 15, a child after a parent's death, a
  life past 105), gaps between stays (`residences.py`), loose ends (focus selection),
  places the
  gazetteer cannot resolve. Mostly existing checks gathered on one page.
- **Coverage** (a lineage code, the proband by default): per generation,
  the ancestors known, sourced in an original record, placed on a farm,
  and seen in DNA (blocks, placed matches); a fan chart coloured by it.
  Shows where the next search pays.
- **One-name study** (a surname with its variants): every bearer, grouped
  into the tree's connected lines, each with its earliest known ancestor
  and home parish, so lines not yet joined stand side by side.
- **Who could test** (an ancestor or code): descendants presumed living,
  nearest first, with the expected cM to the donors and any kit;
  recruitment (section 4) and the sister test (section 3) need it.
  Private by nature.
- **Who else researches** (a branch): the other trees holding it and
  their keepers (other_trees(1); the family page shows a person's). Open:
  WikiTree ancestors with several same-year namesakes stay unlinked;
  activity of a tree is unknown.
- **Occupations** (moved from "Earlier ideas"): `sel=person:occupation@snickare`,
  titles normalised and dated as places are.
- **Family statistics** (later, for enjoyment): age at marriage, at first
  child, at death, child mortality, by decade and branch; a group against
  the whole tree.

### Shared by the views

- Back and forward as undo, the same in every view: a change to what
  is looked at (focus, a filter) adds a history step; a change to how
  (pan, zoom, folds, open facet groups) replaces it, kept in the
  address. Today Geography and Archives replace on every filter change
  and the family page keeps folds out of the address. Also a link from
  Geography's person facet to carry on with that person in the family
  lens.
- References in one order everywhere, computed, never stored: by
  span (first, then last year), then archive name, then series in
  the archive schema's order (records.md), lowest precedence.
- **Fading** (proposed 2026-11-13; "fog of war" without the fog):
  what lies off the focus's own dimension, such as an in-law's family,
  shown only partly and lighter, so a layout can spread the tree over
  time and space without drawing all of it. The same weight could
  carry certainty (vague dates, unsourced events, the older records
  where names blur into spellings and possible confusions); whether
  one fade can honestly say both is open.
- Errata as the to-do list for the master tree: an applied erratum is
  a fix still waiting in MyHeritage, and it retires itself on the next
  export, so no editing interface is needed. Open: facts about a union
  (a divorce, a marriage date) have no key yet, and the lens neither
  marks a person with open errata nor lists what waits upstream.
- Hand edits from the command line (`tree_store.py` subcommands; man
  pages for every hand-run tool in docs/man/, index intro(1)): additions in the store, corrections in errata.
  Open: people and families have no edit command
  ([#1](https://github.com/UncleCJ/synthetic_genealogy/issues/1)); citations
  that lose their event on a re-import are only logged
  ([#3](https://github.com/UncleCJ/synthetic_genealogy/issues/3)).
- **A family's export for its contributor** (asked 2026-12-12): a
  snapshot already serves itself (`view.cmd`, `view.sh`; only uv or
  Python needed, backup(1)). Open: the export made tidy (one family's
  data without the maintainer's own files, what goes in, a README
  written for the recipient); `view.cmd` not yet run on Windows. Also
  the review page in a snapshot (asked 2026-12-13), so a contributor
  can confirm or reject the reads of her cited lines: today it needs the
  repository (`sg/views/review.py`) and the page images on the shelf,
  neither in the zip. It would take the crops of the cited lines into
  the snapshot (small, unlike the 1.2 GB shelf), a review that runs on
  `serve.py` alone, and judgements saved into the snapshot's
  `notes/reviews.tsv`, to be sent back and merged.
- **Snapshot deltas** (asked 2026-12-14): a contributor receives
  snapshots and runs them with uv; as the shelf grows, a snapshot could
  carry only what changed since the last one sent (a manifest of
  checksums in each, `--since` an earlier one), unpacked over it.
- **A public build on GitHub Pages** (designed 2026-12-14, decisions.md:
  the 110-year cutoff, open people and placeholders). Built 2026-12-14:
  the home and family pages (`sg/public.py`, `sg site --for public`),
  verified and taint-checked; the same day Geography, Archives and the
  old maps; published that evening on the `gh-pages` branch (site(1)).
  Left: a page for the notes judged one by one, an about page (what this
  is, sources, licence), and a look at the live map (OSM tiles from
  github.io).
- Architecture pictures for packaging the views (say as an iPad
  app): one diagram per question (data, views, what runs where), none
  yet beyond the layer sketch in architecture.md.
- A place search could also list matching people (linked to the family
  page, or to their places); left out for now to avoid clutter.
- How the views get their data, to consider closely before the lenses
  multiply (for now each view embeds its own, decisions.md): one data
  file or store export shared by the views, a backend over the store
  (lenses that write assertions need one), or the views melded into
  one page. Each changes the deployment contexts in data.md, so it is
  decided, with its assumptions, before it is built. Archives' data
  repeats parish and volume strings on every row (it gzips about 25
  times smaller).
- **Frames instead of one proband** (decided 2026-12-14, decisions.md):
  codes per donor's frame, translated through shared ancestors; colours
  keyed to ancestors; a custodian beside each borrowed kit. `proband`
  appears in 29 modules. 12-14: `lineage.translate` moves a code
  between frames through a shared ancestor (`ROLE_FRAME` places a parent
  donor); the DNA Painter export uses it, so the mother's backup and
  painting read from her own frame. Open: the other places that take the
  proband's codes for every donor (locus view, match view, placement),
  donors placed in the tree rather than by role, a check on simulated
  data (`simulate.py`), then a cousin's kit held by a custodian, whose
  frame meets the family's only above one couple.
- Lineage colours (one scheme, described in `lineage.py`), open: pedigree
  collapse gives one person several codes, and the lens takes the first;
  relatives off the direct line carry no code, so no colour; unvalidated
  past five generations.
