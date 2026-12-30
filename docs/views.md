# Views

The view model and what each page shows. Designs for what comes next:
[design/views.md](design/views.md); terms: [glossary.md](glossary.md).

## The model

- **Focus:** what is looked at. A person; a group (a branch by lineage
  code, a household, a list); a comparison set of two to five; a match; a
  locus (an interval on one chromosome); a place; a volume. The focus
  lives in the address, so every state can be linked.
- **Lens:** one shape over one focus. The shapes: tree (pedigree,
  descendants), timeline (lifelines, stays), map, segments (chromosomes),
  table or documents (events, references, volumes). A lens never calls
  another lens.
- **Page:** lenses sharing one focus. Composition happens here, not inside
  a lens, so a lens can appear on several pages.
- **Overlay:** a value from another domain drawn on a lens's marks with
  the shared encodings (lineage colour, fading for uncertainty, ticks for
  instants). Keyed by person id or lineage code, so a tree lens can carry
  DNA or places without becoming a DNA or map lens. A dated base map
  (`maplayers.py`) is not one: it lies under the map lens's marks, keyed
  by place and year, not drawn on them.
- **Links** between pages are context links or plain links (glossary).

The lineage code is the key that joins DNA and the tree: the copy model's
blocks, placed matches and the family page's ancestors all carry one, and
`lineage.py` gives each code its colour.

## Visual vocabulary

The same in every view. Time runs to the right (within a life or a
family) or down (a list); a span (a life, a marriage, a stay) is a bar whose length means something, an instant a
tick; an uncertain or missing end fades instead of stopping; derived
facts are drawn lighter than sourced ones; bubbles mean weight or
cluster, never time. Each picture answers one question and picks its
axis for it (generation, years, or path length from the proband), as
UML picks a diagram type: ancestors form a regular doubling graph,
descendants an irregular one, and mixing them gives an hourglass that
reads well only near its centre.

## Language

The views in the menu are in Swedish or English. A page takes the first of
the two in the browser's list, else English: the same rule start(1) uses
on the computer's list. The menu's switch (`Svenska`, `English`) overrides
it, kept in the browser (`sg.lang`) for every view.

The English texts stand where they are used and are the keys to the
Swedish ones in `sg/views/pages/texts.toml`; a text without an entry shows
in English. In a script, `tx('… {n} …',{n})` gives a text with its blanks
filled in, `txn(n,one,many)` picks by number and `ofName` makes a
genitive; what stands in a template's markup, tooltips and placeholders
too, is swapped by itself. Data values stay English in the data, the
address and the filters, and are put in Swedish where they are shown.
Relations are named the Swedish way (`shared/slakt.js`: farbror, syssling),
not translated word by word. `tests/test_texts.py` finds missing texts and
entries left over.

## The pages

| Page | Focus | Lenses on it |
| --- | --- | --- |
| Family (`familyview.py`) | person | tree (pedigree, descendants), timeline (household lifelines), tables (events, references) |
| Geography (`geoview.py`) | group, by facets | map |
| Archives (`archivesview.py`) | place, volume, person | documents |
| Match report (`match_view.py`) | match | segments, tables (paths, ancestors, references) |
| Locus (`locus_view.py`) | locus | segments |
| Genome (`genomeview.py`) | donor | tables (matches, segments, counts), segments |
| Work list (`worklistview.py`) | the tree | tables (tasks) |

The family page's lenses are one piece of code; the tree lens is pulled
out when a second page needs it (a group focus, or a tree with an
overlay), not before.

### Family

`familyview.py`, `family.html`. One person in focus (`#p=<store id>`,
default the proband); click anyone to move the focus. Six sections:

- the pedigree four generations up, time running down the page, joined by
  lines in lineage colours; each ancestor with years and lineage codes
  (every path under pedigree collapse); a missing parent is an empty
  parent slot, a person without a name a dashed box;
- the families, in the order the books list a household: parents and
  siblings, then each partner with their children, each union described
  as far as the data goes (married, the ages, how long, how it ended). A
  union stands until a divorce, or until a partner begins another after
  its last child;
- life events by year with the age: the person's own, then derived ones
  drawn lighter (deaths and marriages in the family, grandparents
  living, moves from Geography's steps, service and household roles read
  from the shelf's rows); the death carries a notice of who was left. A
  derived event that looks wrong points at a wrong link in the tree;
- the references in the shared order, one row per volume and page, with
  the archive shelf's hints (page number, whether the page's text agrees,
  moves and remarks read by rows(1)), shown and never stored;
- what is kept beside MyHeritage: errata fixes and notes, citations added
  in the store;
- the descendants as lifelines on the section's own time scale, folded
  past the grandchildren.

Hover texts, glyphs and folding are the page's own (`pages/family.*`).

### Geography

`geoview.py`, `geography.html`. Every located tree event and
household-examination citation on a map, filtered by facets as in a tag
browser (time, layer, event type, branch, precision of place and date,
parish, person). People by rule: `sel=` keeps the people a rule picks
with all their events, `mark=` colours them and fades the rest (the
grammar is in `geoview.py`); `step:` rules draw moves on the life paths
(`lifepath.py`), `end:` the loose ends, coloured by how answerable they
are. Dated map layers lie under the events (maplayers(1)). "Find on map"
asks OpenStreetMap from the browser.

### Archives

`archivesview.py`, from `volumes.py`'s rows, `archives.html`. Parishes
with archive codes and Wikidata items, farms with every cited volume and
page, a parish's volumes by series page by page, and one volume's farms
coloured by page. Geography and Archives keep their state in the address
bar, so either can be bookmarked or opened from the other.

### Work list

`worklistview.py`, `worklist.html`, written by the geography step. Tasks
by what to do next, nearest the proband first, or grouped under each
ancestor by generation: errata by their state against the current export,
MyHeritage records that copy a Riksarkivet citation, age checks,
unresolved places, empty parent slots, gaps between record stays with the
volumes to open, loose ends, and the research log's entries. An
unresolved place is one with no point on the map or no parish; a string
naming a town, a kommun or a county says so instead, since there is no
parish in it to find.

### Genome

`genomeview.py`, `genome.html`, donor focus. The donor's match list
(every platform, the tree's link to each match, placement, the copy
model's verdicts) with filters in the column heads; the listed or
selected matches' segments under the copies they come through; the
copies painted with the copy model's blocks, faded from prior to sure,
with counts per code against the expected share. The other focus kinds
are a design: [design/genome-lens.md](design/genome-lens.md).

The tree's link to a match is a hand link (a confirmed identity) or a
join by name, and the column says which. A name a vendor shows is often
shorter than the tree's, so a join is tried on every given name with a
whole surname first, then on the first name alone, or on one word of a
surname made of two (a maiden and a married name); the latter is called
weak where the surname is patronymic, since a namesake is likely there.
Where our tree finds nobody, the vendor's own tree link is shown.

### Match report

`match_view.py` (match_view(1)): a match-centred chromosome browser and
research report in one self-contained file: where the donors share with
each focus match, stretch by stretch (`stretch_groups`), each donor's
copies painted by grandparent, the focus matches' segments, other matches
on the same stretch, shared matches, linked tree persons and the research
entry.

### Ancestor page

`ancestor_view.py` (ancestor_view(1)), a lineage code in focus: what the
donors carry of that ancestor by the copy model's blocks, the matches
placed under the code, the stretches two or more of the largest of them
share on each donor (`stretch_groups` with the match as the line), and how
much of the ancestor the donors can show at all, and the in-common-with
clusters that land under the code. `cluster_view.py` (cluster_view(1)) draws
the index over every run, and reads one cluster: its members, their
footprint per copy, and the pairs that part company there. A report, not yet a lens
focus ([design/genome-lens.md](design/genome-lens.md),
[design/people.md](design/people.md)).

### Locus view

`locus_view.py` (locus_view(1)): everyone in the family who shares DNA at
one interval, on which copy, with shared-match links (triangulation) and
a pile-up check.

Also: the home page (`homeview.py`), the place rules page
(`places_rules.py`: every normalisation with live examples, so the page
cannot drift from the code), and serve(1)'s shelf viewer and review
queues.
