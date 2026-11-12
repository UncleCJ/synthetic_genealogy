# Roadmap

What comes next, roughly in order. Terms are explained in
[concepts.md](concepts.md); the current modules in
[architecture.md](architecture.md).

## The golden path

A direction, not a finish line. The evidence keeps accumulating: DNA is
carried by the living and by every new generation, and the archives hold a
wealth of records waiting to be read. The project turns what the family
still carries into meaning: who our ancestors were, where they lived, how
we are related, each claim with its evidence and its doubt.

What draws us to genealogy is also what keeps the work going: curiosity
about the people, a puzzle solved, a relative found. So each step should
aim to result in something we can see and enjoy.

Waypoints, in order:

1. One codebase on shared concepts (now).
2. A lens in place: one person or one match, seen and used (next).
3. A second family runs it unchanged.
4. A genealogist who isn't us follows one documented route, from a GEDCOM
   and a few kits to the lenses.
5. The big questions answered with it, the contested paternity first.

The test for any task: does it bring the next waypoint closer? If not, it
is parked, not dropped. Confusion and fragmentation are what the path
avoids; "How we work" in [concepts.md](concepts.md) keeps them off.

## 1. One coherent codebase

The unifying idea is already written down: the three kinds of state
(received, kept by hand, rebuilt). Every module should read received or
hand-kept state and write only rebuilt state. The guiding concept for the
genetics is **phasing as belief, not a step**: each tester has a copy
model, a fuzzy belief per stretch of each copy about which ancestor it came
from. It starts near blank, works with a single donor, and is sharpened by
whatever evidence exists. Evidence is assertions of one shape (subject,
claim, interval, source, asserted_by, weight, date); tree links and DNA
Painter paintings have equal standing, weight follows evidence quality, and
one match counts once however many sources name it. Lineage paths are kept
at full depth, not truncated to two letters.

**Round 1: foundations** (state as of 2026-11-10)

1. Done: an interval type with bp↔cM genetic-map conversion
   (`intervals.py`), and the phasing on a real map (HapMap II GRCh37, the
   map MyHeritage's cM follow). Not yet used for stays and volume year
   ranges beyond the shared year parser.
2. Done: synthetic test scenarios (`simulate.py`): single donor, donor +
   parent, twin-cousin, three siblings + parent, an unrelated kit.
3. Done: the assertion record (`assertions.py`) for hand anchors, tree
   links, paintings and shared-match votes, and an identity module
   (`identity.py`, `lineage.py`) in place of the name-normalising spread
   over several modules. Still to read into it: errata, store edits,
   research entries.
4. Done: hand-kept claims (anchors, identities, twins) apart from the
   setup, in `data/notes/assertions.toml`. Moved to round 2, beside the
   copy model: dropping the child/mother roles and the platform grouping
   with a mother slot in `kits.py`, since placement is built on them.
5. Done: the genetics steps read and write their tables through the store
   (`outputs.py`, with an `assertion` table); painting corrections name the
   painting they were made for, instead of a file timestamp;
   `config.ANCHOR_FILES` replaced by `assertions.ANCHOR_SOURCES`. The store
   records which step wrote each table; steps declaring what they need, so
   the pipeline can skip rather than fail, is item 8. The HOME map stays:
   it is the declaration of which files are hand-kept, store or cache.
6. Done: prospects without the mother, with one threshold for every
   tester. Waiting for the copy model, since they need its beliefs:
   confidence in the DNA Painter round trip, and GEDmatch validation for
   any donor pair. Not started: FTDNA ICW lists in the shared-match graph
   (FTDNA keys are names, so joining them with MyHeritage needs care).

**Round 2: the new core** (design for review: [design-copy-model.md](design-copy-model.md))

7. The copy model, replacing `phasing_labels.label()`, with leave-one-out
   support per block. Started 2026-11-10 (`copy_model.py`): a single donor,
   one HMM per copy at depth 3, lineage claims as soft evidence, tested on
   simulated families (confident grandparent calls right 92-99% of the
   time). On real data, from each sibling's own claims alone: sure on about
   36% of the painted genome, agreeing with the painting there 90-92%; its
   conflicts overlap the labeller's. Segment ends as soft crossover votes
   added the same day: conflicts become a more reliable sign of a false
   segment (simulated: 81% false, from 64%); on real data agreement with
   the painting rises 2-3 points, documented anchors have no conflicts,
   and where both decide the copy model and the labeller agree on 93% of
   claims. Phased siblings added the same day (SiblingCopyModel: one
   shared belief per parent, named by every sibling's claims): on one
   family it is sure on 92% of the painted genome and agrees with the
   painting there 96.5%. Most of the rest is one spot (chr1, maternal,
   ~154 Mb) where the documented anchor and the tree links all say the
   phasing's labels flip meaning: two siblings recombining there, not the
   third as the HMM chose. Calibrated the same day (`calibration()`): the
   single-donor model counts each segment twice, since it loses part of a
   segment's evidence to the crossovers it allows inside it (simulated
   calibration error 0.10 to 0.06; on real data sure on 33% of the painted
   genome instead of 21%, agreeing there 93%); the sibling model counts
   each segment once and allows for wrong phasing labels (0.5%). Where
   siblings are phased, read the sibling model's verdicts: the single
   model's newly decisive ones include a few false conflicts with
   documented relatives. Placement through the copy model added the same
   day (`copy_model.place`, the side still from the mother's list, the
   grandparent where the model is at least 0.9 sure): on simulated
   families every held-out relative's segment it places is right; on real
   data it places 95-97% of the sided cM the painting places, agrees with
   it on 99.4% of segments where both decide, agrees better with the
   held-out DNA Painter paintings (91% against 86%) and with siblings
   sharing a segment end to end (97.8% against 97.0%). The differences sit
   almost all on two maternal stretches (chr1 below ~154 Mb, chr15 ~90
   Mb), where it reads the phasing's labels the other way round. Switched
   the same day: placement reads the copy model by default (`[placement]
   method`, "painting" to go back), the painting's reading kept beside it
   (`painting_grandparent`). Downstream every check holds or improves
   (siblings placing a match on the same grandparent up 0.2-1.2 points per
   pair; DNA Painter 91% from 86%; matches spread over several
   grandparents 97 from 123); the price is coverage where few relatives
   speak (the mother's placed segments 76,000 cM from 88,000: chr3, chr22,
   the starts of chr8, 17 and 19), where the painting names a copy by one
   vote per chromosome. The side from the siblings added 2026-11-11
   (`match_placement.sides_from_siblings`): where the mother's list gives
   no side, the phasing's copy labels say which siblings carry the same
   copy of each parent, and which of them share the segment with the
   match names the side (outcome rates learnt from the segments the
   mother's list decides; 10 cM and up). Held out, it is right 98.6-98.9%
   where the mother shares the segment; on one family it gives 1,723 more
   segments a side and places 1,570 more matches, and all 69 new sides
   that the other vendor's export also decides agree with it. It does not stop at grandparents: where full-depth
   tree links allow, it carries great-grandparent labels on each copy, and
   adjacent incompatible labels yield ancestral crossover edges (a
   crossover in the deeper ancestor's meiosis). Deep labels read back 2026-11-11
   (`deep_labels.py`): on one family the sibling model is sure of a
   great-grandparent on 0-37 cM per sibling and likely (0.7-0.9) on
   600-900 cM. The evidence is the limit, not the model: every claim that
   names a great-grandparent is a tree link, nearly all by name join, 1-41
   per great-grandparent, and every deep claim the model reads against
   already differs at the grandparent (a wrong person, not a wrong deep
   letter). Deeper labels need confirmed identities on deep paths, or a
   new kind of evidence (a footprint prior from shared matches: section 7,
   geography of matches). The same day, tree links joined on a distinctive
   (non-patronymic) surname count like confirmed identities (the model read
   against 10% of their segments, against 28% of patronymic ones): sure of a
   great-grandparent on 20-140 cM per sibling, likely on 870-1,280 cM,
   other checks unchanged; `deep_labels.py --confirm` lists the patronymic
   joins on deep paths, the only ones worth confirming by hand.
   Later, recursive deduction:
   a grandparent's descendants, through their tested descendants, separate
   that grandparent's own two copies (the prerequisite for the copy test in
   item 2). Requirements and a first version on the
   simulator 2026-11-11 (`grandparent_copies.py`): her crossovers are
   found from her other descendants' segment ends (68-87% with 4-9
   first-cousin lines), and with 8 or more relatives through her mother
   the copy test reads right in 8-10 of 10 simulated families; naming her
   father's copy, not finding edges, is the weak part. The copy test now has a permutation null
   and a real-data check on the three uncontested grandparents (right
   direction on all three; held-out relatives named on their own side
   84-100%); with two relatives through her mother it has no power yet
   (simulated: 8 such relatives give p < 0.05 in 8 of 10 families). A joint per-line state
   model using absence (`posterior_joint`) calls cleaner but fewer of her
   crossovers and leaves the copy test as it was; kept as an option. `--others` ranks the
   unexplained matches on her copy by the copy they sit on, to find testers
   through her mother. Placement in two halves (side, then grandparent), and
   `revelations` versus `match_placement` settled as runner and library.
8. A pipeline driven by the data available: steps declare needs and
   outputs and skip rather than fail; `--without <person>` runs for
   validation; an explicit fixed-point loop instead of running twice.
   Meanwhile, for a family without raw kits (single testers, half-siblings,
   a tested grandparent), `--keep-going` (2026-11-11) runs every step and
   lists the failed ones at the end: the records steps, anchors and the
   copy model run; placement fails on the missing painting, and with it
   everything that reads `placed_matches` (prospects, relatives, store,
   icw, graph, export). Placement without a painting followed the same day:
   the copy models alone name grandparents, and relatives at a known path
   (`[[placement.relatives]]`: a half-sibling, a grandparent) give the side,
   and the grandparent where the path names one, of the segments they share
   with the same match. On one such family 15 of 22 steps now run; the rest
   lack data (raw kits, DNA Painter, shared-match runs) and should skip.
9. Sharpeners: the HMM for any n ≥ 2 siblings with an optional parent; a
   twin-cousin or half-sibling kit; sibling consistency as "same copy"
   links instead of a painting editor; a relatedness check that flags kits
   whose sharing doesn't fit their stated relationship. Relationship odds
   from simulated distributions (2026-11-11, `relationship_check.odds`):
   calibrate against the Shared cM Project, and model population IBD for
   distant relationships.

**Round 3: the rest**

10. Pile-up masking in placement; the X chromosome model; the records
    tools (`volumes`, `gazetteer build`, `residences`) as pipeline steps; a
    shared view helper for the HTML views; output descriptions in `serve.py`
    supplied by the writing step; the showcase check through the identity
    module.

    The views (2026-11-11: two, Geography and Archives; the People view
    is dropped, its couple map now "+ spouse" in the geography view's
    person facet, numbered paths included). Clusters show their colour mix
    as a ring, with a key that follows the colouring (auto: by person when
    a few are chosen, by period within one branch, else by branch). Open:
    - The life path, to be cleared up as a concept: what a person's path
      is (which events and records, stays or entries), how year-only and
      undated events are ordered, how a stop is numbered, and how
      precision shows. Today the geography view draws dated tree events
      only, numbered per run of one place; the dropped People view's
      life map (`lifepath.py`, in git history) also drew record stays,
      dashed. Paths are drawn for one or two people.
    - No family tree or way to walk relations and lineage paths yet; it
      comes before any per-person view. The People view's lifeline
      (volume years per parish, gaps, moves) could return in one; until
      then `residences.py` lists the gaps.
    - An archives panel in the geography view: the volumes and pages of
      the parish or place in view, beside the map. Both views are built
      after the steps they read (volumes, store, places), a second stage
      once the pipeline drives the records tools.
    - Family branch as a drill-down, generation by generation: M as the
      superset of MF and MM, MF of MFM and MFF, and so on (today one
      grandparent branch at a time). Ancestors already carry their full
      lineage codes; relatives carry only the grandparent branch of their
      closest shared ancestors, so deeper levels need that path at full
      depth from `volumes.kinship`, and pedigree collapse puts one person
      under several codes.

Then a package layout and `pyproject.toml`, laid out by the layers this
work produces (not chosen in advance; with about 40 flat modules,
setuptools auto-discovery would make `pip install .` fail today). With it,
move `research/README.md` to `docs/research-log.md` and drop the fallback
in `research_log.py`.

## 2. The contested paternity

The first use case. A great-grandmother's father denied paternity while
acknowledging her older sisters; records survive, descendants of all the
sisters can test, and one match descends from the named man's family.

1. Phase a sibling set of her descendants to grandparent level, and anchor
   each chromosome's side and copy labels with known cousins.
2. Phase one generation up: her children, represented by their tested
   descendants, separate her two original copies.
3. The sister test: acknowledged sisters' descendants matching on both of
   her copies means full sisters; on one copy only, maternal half-sisters.
4. Check the match from the named man's family against a prediction: its
   segments must fall on her paternal copy, in exactly the cousins who
   carry that copy there.
5. Write it up: a likelihood ratio for full versus half sisters from the
   second-cousin amounts (siblings' totals are not independent), a
   hypothesis page weighing DNA and letters, and a calibration of how many
   testers make it decisive (Ped-sim or msprime on the actual pedigree).

## 3. Data

Run the readers on the remaining archived exports; check chip overlap for
the raw kits; recruit testers on each line the use case needs; a rerunnable
manifest of the cloud archive (type, date, size, which reader).

## 4. Model gaps

Sex-specific genetic maps; endogamy; an exploratory per-copy match-space
view (Jaccard on cM intervals, pile-ups masked). The interval engine, the
X chromosome and pile-up masking are in item 1.

## 5. The second case

Linnea's unknown father, with the same tools and its own config
(`FAMILY_CONFIG`).

## 6. Places as dated assertions

- Resolve by archive code (exact), then volume label, then name (names are
  ambiguous: "Ryr" is four parishes).
- **Parishes, congregations and towns as separate entities** (decision in
  concepts.md): harvest all Wikidata items per cited archive code, with
  dates, dated codes and successions (archives with more than one item are
  the Gränna-like cases); tag cached volumes by the congregation their notes
  name; split Gränna and review the odd keys (town names, regiment and
  castle congregations, the dated key); a resolver that returns candidates
  narrowed by date, volume and farm, else the archive. Cross-check with
  Skatteverket's "Sveriges församlingar genom tiderna".
- Missing historical aliases on Wikidata; county and diocese at an event's
  date; TORA for farms.
- One place parser (started 2026-11-10): whole place strings now split
  (`plac_parts`, moves read as their destination) and resolve
  (`explain_plac`) in the gazetteer, which `places_rules` traces directly.
  Still two parish rules: `volumes.normalise` (parishes from the
  citations, `PLAC_SUFFIX`) and `Gazetteer.parish_rule` (the gazetteer's
  parishes, `PARISH_SUFFIX`); join them once the gazetteer is built as a
  pipeline step, so every family's parishes are in it before the views run.
- One reference reader (2026-11-11, `references.py`): Riksarkivet citations
  (also led by the code), Arkiv Digital references, MyHeritage labels
  (double-letter series, one-year volumes) and image links, read in
  citations and in notes, addresses and event values; a reference in an
  address is no longer read as a place. Image links alone get their
  volume when a volume of the event's parish, in the event's series,
  lists that image series at Riksarkivet (`volumes.image_volumes`; on one
  family 90 of 127 such rows). Still open: the parish rules still assume the
  family's own citations name every parish ("Östra Eneby" against the key
  "Norrköpings Östra Eneby"; "till Maria Församling" read as a parish).
- A full parish list (2026-11-11, `parish_names.py`, from Wikidata: 5,908
  socken and församlingar, 303 kommuner): place strings now find parishes
  no citation names, with written counties (historical ones mapped to
  today's) ruling out namesakes, a kommun or town after a parish giving
  way to it, a town alone naming no parish, and moves read as their
  destination ("till X"). Parishes written as such count for every row,
  not only later ones. On one family 585 more place rows get a parish
  (2,319 without -> 1,735, none lost), on another 426 (1,383 -> 963); the
  rest are mostly abroad, towns alone or county only. `explain_plac`
  (the maps) reads the list the same way when no part is a gazetteer
  parish (unresolved strings 1,432 -> 1,037 and 728 -> 532), and the
  tree store gets place rows for such parishes (`place_store`), named
  uniquely ("Skog (Gävleborgs län)" where two share a name). Still open:
  Wikidata's counties are today's.
- Short and old forms (2026-11-11, `explain_plac` last resorts): regions
  written short ("Älvsb. l.", "Krist.", "Jnkpng", "AB-län") and split off
  a part ("Sjötofta Älvsb. l."), county letters as a written county,
  parish kinds abbreviated (sn, fs, Stadsf.), "St." as Stora or Sankt, a
  capital direction without a dot, names in brackets, and, only after the
  farms and on a unique hit: a lone parish name, old spelling (Jerfsö,
  Adelöf), lost å/ä/ö, dotted short forms (Sexdr.). A lone kommun's name
  is its town, left to the store's geocoding. Unresolved events 1,269 ->
  866 and 909 -> 370 (one family's and another's); the volume rows gain
  35 and 79 parishes. Not in the parish list: Norra Ryr.
- Places shown whole (2026-11-11, `place_hierarchy.py`): the geography
  view shows each place as detail, parish, town, landskap, län ("Dädesjö,
  Uppvidinge" as "Dädesjö, Uppvidinge, Småland, Kronobergs län"), filled
  from the tree's other strings; on one family, names with no level above
  the farm 8,925 -> 1,219 of 16,179 points (the rest mostly abroad). Still
  open: the archives view, which shows farms and parishes without it.
- Riksarkivet's volume facts (2026-11-12, `riksarkivet.py`): read from each
  archive's inventory (one request), with the page span from the note (on
  one family 185 of 744 cited volumes), the image count (364; image series
  starting with C have no open manifest), the catalogue (NAD) page, and
  codes damaged in copying matched against the inventory (78 rows). Page
  strips run over the volume's span; citations link the cited image, else
  a guessed image for the page (≈), else the volume, in place of
  MyHeritage's and Arkiv Digital's paywalled links. Still open: checking
  the guess (uppslag versus pages), and volumes without a span.
- Places abroad (2026-11-12, `gazetteer.country`): one country list. A
  string outside Sweden (a country in the last part, a US state, a
  Norwegian fylke, Danish or Norwegian words or letters) skips the Swedish
  rules and is geocoded by the store, at the country when nothing finer is
  found; labels keep it as written. Unresolved events 258 -> 191 and
  208 -> 187. Still open: a country facet in the geography view; foreign
  parishes (Danish sogn) as places of their own.
- Review the gazetteer proposals; apply person-level errata in `gedcom_io`;
  collate stays and open the gap volumes `residences.py` lists.
- Reading errors: the long s (ſ) read as f, as p, or beyond recognition
  (-hult names suffer most). Candidate checks, unvalidated: f→s before
  s/h/t giving an existing name in the parish; an edit-distance search
  against TORA or OSM names in the parish; a parish lookup that falls back
  to `ortho()` on a unique hit. Old f for v (Kalf-, Hof-) stays a hand
  rename, since a general rule would break names like Rolf.

## 7. Geography of matches

Next to explore. Joining the two halves a second way: every lineage path has a footprint
(the dated places of its ancestors), so any DNA claim that names a path
inherits one. Matches, clusters and prospects would then point to parishes,
decades and the volumes to open; a parish would show which matches point to
it; and a match whose segments say one branch while its shared matches point
to another branch's parishes is worth opening. First a throwaway experiment
over existing outputs: do the branches differ geographically per period,
and in a hold-out test, do shared matches alone rank the real ancestral
parish in the top 3 or 5? Only a usable hit rate makes it a pipeline step.
Match-level maps stay private, since matches are living people.

## 8. Simulation on the actual pedigree

Ped-sim or msprime's fixed-pedigree mode on the pedigree from the tree
store: many simulated genetic outcomes of one known pedigree, with
crossovers placed by a genetic map. It would calibrate today's judgement
calls (the 7 cM floor, the short-block rule, the mother-window rule, the
anchor weights), give the sister test its power and the cM distributions
for a full- versus half-sister likelihood ratio (simulated jointly, since
siblings' totals are not independent), and feed the synthetic test
scenarios. Vendor detection (thresholds, false segments, phasing errors)
must be simulated on top, or the results flatter the method. After the
store becomes the hub; start with a short tutorial for CJ before any design.

## 9. Parked

Hypotheses as computed objects (likelihood ratios beside documents; after
simulation); structuring records from images (handwritten-text recognition
of household examinations into proposed stays); ideas from the 2020 gist
not carried forward (match metrics such as SNP density, age as a
constraint, patronymics, causality, ancestry composition, cultural
heritage).

## 10. Earlier ideas, not started

Verify the unverified export formats with real samples; a triage and group
interface; an existing tool as a host for the inference engine instead of a
new application; Gramps or Wikibase as the store of record.
