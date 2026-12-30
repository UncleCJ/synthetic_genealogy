# Stretch groups

The model below is built as `stretch_groups.py` (spots, stretches,
membership weights, abutments; `tests/test_stretch_groups.py` checks it
against the simulator's truth). What is not built is everything after it:
the density knowledge, the verdict scoring, the follow-up runs and the
pages. A design for saying who shares what, where: the matches and
donors on one stretch of one copy, as a group with weights rather than a
partition. Linked from its roadmap item (waypoint 2). What the pages show
today is in [views.md](../views.md); the machinery it reuses is in
[genetics.md](../genetics.md).

The conclusion we cannot state today reads like this: *you and Joachim
share with this match on chromosome 6; Charlotta shares part of that
stretch and nothing else there, but she has chromosome 8 as well, where
two other matches sit.* Every fact in it is already derived. Nothing puts
them together, and nothing says it for a group of matches at once.

The nearest thing we have is `edges.py` (edges(1), genetics.md,
breakpoints), which already clusters segment ends across matches and
says who ends there, how they are placed, how crowded the spot is and
what explains it. It reads along a chromosome and prints text. Most of
what follows is that reasoning grouped by stretch instead of by spot,
told across donors, and put on a page — not new inference.

## The term

**Cluster** in this project means an in-common-with cluster — an
AutoCluster or Genetic Affairs run, read by `icw_io` ([glossary](../glossary.md),
shared-match link). A grouping built from segments is a different thing
with different failure modes, so it needs its own word: a **stretch
group** is the matches and donors whose segments cover one stretch of one
copy, each with a weight. *Stretch* already means a piece of a copy
between two edges (`grandparent_copies.stretches`), which is what this
is. If the design is built, both go to the glossary; if the two ever
need to be compared in one sentence, they can be, which is the point of
keeping the words apart.

## What exists

Nothing here is new machinery. The parts, in the order they would be used:

| Part | Where | What it gives |
| --- | --- | --- |
| placed segments | `placed_segments.csv` | subject, match, chrom, start, end, cM, parent, grandparent — the whole input |
| end clustering | `grandparent_copies.edges` | ends of different lines within `TOL_CM` (1.0 cM) are one spot; a segment running past a spot on both sides vetoes it; a sibling crossover within `NEAR_CM` (1.5) explains an end cluster |
| stretches between edges | `grandparent_copies.stretches` | the interval model, with a parity that flips at each edge |
| overlap and sets | `common/intervals.py` | `jaccard`, `merge`, `covered`, `IntervalSet` |
| who else is on a segment | `match_view.build` | neighbours at overlap ≥ half the shorter, ≥ 7 cM, capped per focus segment |
| everyone at one locus | `locus_view` | same-copy outlining (Jaccard ≥ 0.9), the density ratio against the genome-wide median (pile-up) |
| end clusters, already | `views/edges.py` (genetics.md, breakpoints) | **E** rows: a cluster of segment ends across matches, who ends there, their side, grandparent and tree codes, how many segments cover the spot, and what explains it; one-way clusters read as coverage limits (`ONE_WAY`) |
| the local null | `edges.BACKGROUND_CM` | an end cluster compared with the ends within 10 cM, not against a genome-wide figure |
| the independent check | `match_graph`, `icw_phasing` | shared-match support = reported / observable; votes, and pairs placed on different sides |

`grandparent_copies.edges` is the find: the boundary reasoning the group
weight needs is written, generic (cM and lines, no family in it) and
already has the veto that keeps a segment merely passing through a spot
from counting as an end there. It was written for recursive deduction
(genetics.md), on a grandparent's copy; here it would run on any copy.

## The model

Per copy (donor × parent, or × grandparent where placement is sure) and
per chromosome:

1. **Spots** from every segment's ends, `edges`-style: ends within
   tolerance are one spot, a spanning segment vetoes, a sibling crossover
   within `NEAR_CM` explains the spot as the donor's own break rather
   than the ancestral segment's.
2. **Stretches** between consecutive spots.
3. **Membership with a weight.** A match belongs to a stretch by how its
   segment meets it, in two cases: an end of the segment is one of the
   ends a bounding spot is made of (*at a spot* — it was broken where the
   stretch was), or neither end is (*loose* — it runs past the spots, or
   stops between them where nothing was called). Loose says the match is
   there, not that it belongs to this group. The share of the stretch
   covered damps the weight, and the donor's pile-up flag should too once
   the density knowledge below exists.

   This was four cases when the design was written — both ends at spots,
   one end, neither end but inside, running past both — and the simulator
   would not separate them. Within *loose*, stopping between the spots and
   running past them come out alike; *both ends at spots* against *one
   end* is barely ever seen, because consecutive spots are rarely one
   segment's two ends. So the count of ends at spots is kept beside the
   kind as a fact a view may show, and the weight rests on two cases.
   Two further cautions for whoever builds the view. The *at a spot*
   advantage holds pooled over simulator runs and reverses on about one
   run in five, on few pairs; it is thin, not established. And a segment
   running past a spot *vetoes* that spot (step 1), so it rarely survives
   to be a loose member of the stretches either side — the weak case the
   design worried about mostly removes the stretch boundary instead.
4. **Soft.** A match sits in several stretches with different weights.
   There is no partition, no cluster number, no cut-off to tune first.
5. **Apart as well as together.** Two matches that abut — one ending
   where the other begins, with no overlap — are evidence of a break
   between them, so they belong to *different* ancestors there. A
   membership weight alone loses this, because it has a magnitude and no
   sign: the two land in adjacent stretches with nothing recorded
   between them. A stretch group therefore carries both relations, and a
   spot carries the count of distinct lines ending at it.

**The abutment is the stronger signal.** It is what `edges` is built on:
a spot needs ends from `min_lines` (2) different lines, and
`grandparent_copies.EDGE_FLIP` already puts odds on it from the
simulator — a spot where one line ends is a true break 30% of the time,
two lines 75%, three or more 97%. A segment spanning the spot drives the
flip probability to nothing, so "one match runs straight through where
two others abut" is already modelled as evidence *against* a break.
Overlap says two matches may share an ancestor; abutment says they do
not, and says it with calibrated odds. Both belong on the page.

**The donors are members too.** A sibling who carries only part of the
stretch is a member of the sub-stretch, and the spot where their share
stops is their own crossover (`NEAR_CM` says which). That is the
"Charlotta has part of that" half of the sentence, and it comes out of
the same step rather than a special case.

## Density is knowledge, not a threshold

"Where matches are dense" is not a nuisance parameter to be fixed inside
whichever view needs it. It is a property of the donor's genome, the
chip and the vendor, it is the same fact every part of this asks about,
and it is worth keeping as such. Today it is asked four times, four
ways:

| Where | Quantity | Rule |
| --- | --- | --- |
| [glossary](../glossary.md), pile-up flag | coverage, 1 Mb bins, per donor | top 5% |
| `match_placement.pileups` | coverage, 2 Mb bins | robust z ≥ 3 (median and MAD) |
| `locus_view.density` | coverage, 1 Mb grid | ratio ≥ 3 against the donor's median |
| `edges.BACKGROUND_CM` | **ends**, within 10 cM | the local background for an end cluster |

The last is a different quantity and rightly so: how many matches
*cover* a place and how many segment *ends* land there are not the same,
and it is the ends that an abutment has to be read against. The first
three are one quantity under three rules, which is the fragmentation the
project's own rule is against. One of them should become the way, the
others call it, and the choice is a decision to record rather than a
preference.

What the knowledge should hold, per donor and platform:

- **Coverage** along each copy: how many matches cover each place, as a
  rate, with the pile-up flag derived from it rather than beside it.
- **Ends**: how many segment ends land where, and in which direction.
  `edges.ONE_WAY` already reads a one-way cluster — all starts, or all
  ends — as a coverage limit where the chip's SNPs run out, not as a
  crossover. That distinction is the single most useful thing in this
  table, and it belongs to the genome, not to one tool's run.
- **The regions that are known in advance**: the HLA region at chr6
  ~28–34 Mb, the centromeres, the low-recombination stretches where
  cM/Mb falls under about 0.35. `revelations._pileup_section` carries
  the HLA note as prose inside a report today. This part is reference
  data, true for everyone, and does not belong in a per-family output.

Then the abutment null is a lookup, the group weight damps itself, the
pile-up warning on every page says the same thing, and placement's
pile-up masking (waypoint 5) has something to mask with. Waypoint 5
already names this twice: "per-segment nulls from the donor's own
genome" and "a per-donor artefact mask". This design does not build it —
it is the first thing that would make the weights mean anything, and the
view should say "dense here, read with care" from the table rather than
compute its own ratio.

## Verdicts, and follow-up runs

A stretch group is not a triangulation group: we know each member
matches a donor on the stretch, not that the members match each other.
What we do have instead is the **ancestry verdict** on each member's
segment — the copy model's leave-one-out judgement that the copy there
is under the claimed code, *agrees*, *dissents* or *unclear*
([glossary](../glossary.md), verdict; `copy_model.verdicts`). A group
whose members' segments all carry agreeing verdicts under one code is as
near a triangulation group as this data reaches, and the near-miss is
named rather than hidden. A group whose verdicts disagree is the
interesting case: a pile-up, a double relationship, or a misplacement —
the same three suspects `icw_phasing` already lists for cross-side
pairs.

So the verdict belongs in the weight, and the grouping is worth running
more than once:

1. Group on segments and spots alone, verdicts not consulted.
2. Score each group by its members' verdicts: how many agree, under
   which code, and how much cM each brings.
3. Where a group agrees strongly and a member had no placement, that is
   a candidate placement for it — a **low-weight** assertion, exactly as
   `icw_phasing` writes its neighbour votes today, and read by the copy
   model through the claim weight `w` it already has.
4. Re-run. Stop when nothing new is placed, or after a fixed number of
   passes.

**The circularity is the whole risk.** Placement already consumes
segments, and the copy model already consumes placement; if a group
inherits its members' verdicts and then writes assertions that those
same verdicts judge, the group confirms itself and the posterior means
nothing. The project's existing answer applies unchanged: judge
leave-one-out. A group must be scored with *all its own members'* claims
held out, not one at a time — otherwise two members of a group vouch for
each other. `copy_model` is one small change from supporting this:
`_factors` compares `r.claim_id == skip`, so `skip` would need to take a
set of claim ids rather than one. That change, and a test that a group's
score does not rise when the group grows, are the first things to build
if this is ever more than a view.

## How we would know it is worth keeping

Two tests, both available without new data:

- **Against the truth**, on `simulate.py`: generate a pedigree, paint it,
  run the grouping, and ask what share of a stretch group descends from
  one ancestor. The simulator is where `grandparent_copies` was checked,
  so the harness is there.
- **Against what we know**, on the family's data: for stretch groups
  whose members include two or more confirmed identities, do those
  identities share a line? Compare with the in-common-with clusters over
  the same matches. If segment grouping does not beat the ICW cluster on
  matches both can see, it has not earned a step; it may still earn the
  view, since the view states facts rather than inferring.

Both are the project's usual order: say it on the page from what is
already derived, measure the inference separately, and only then let it
write assertions.

## What it would show

The statement first, inference later:

- **In `match_view`**, built: a "where we share" table per focus match.
  It reads the spots with every donor end counting (`min_lines=1`, no span
  veto), because it states where shares begin and stop rather than whether
  a break is real — with the inference's guards on, a lone end is never a
  boundary and "she has part of that stretch" cannot be said at all. As
  designed: one row
  per chromosome, the donors sharing there with each one's stretch and
  cM, the copy, whether one donor's stretch contains another's, and the
  other matches on it. This is the original sentence, and it needs step 1
  of the model at most — for a single match the spots are its own
  segment's ends.
- **In the genome lens**, the match and locus focus kinds already
  designed ([genome-lens.md](genome-lens.md)): a stretch group is what
  the locus focus is looking at, so this is its content rather than a new
  page. Brushing a stretch gives its group; a member's weight is the
  fading already in the lens's vocabulary.
- **Nowhere else.** No new tool, no new output file until the second test
  above says there is something to write.

## Open questions

- Which copy to group on. Grandparent where placement is sure, side where
  it is not; a match placed on neither is in no group, which may lose the
  interesting ones.
- Vendor ends are not the ancestral segment's ends. Thresholds differ by
  platform, FTDNA rows nest, and a false break makes a spurious spot.
  Waypoint 5's first model (vendor calibration: the false-break rate and
  an end model) is what would make a spot trustworthy, and waypoint 5's
  second (the deep-crossover test, two-way end clusters beyond the
  grandparents) is the same machinery read one level deeper. So the
  weight stays a sketch until then, and the view states coincidence
  without claiming a cause.
- `EDGE_FLIP` does not transfer as it stands. It was calibrated on a
  grandparent's copy with 3–9 child lines of first cousins in the
  simulator; a donor's copy with vendor-reported match segments has
  different line counts and much noisier ends. The numbers are the
  method, not the values, until the simulator is run in this setting.
- Abutment needs a null (above): `edges.BACKGROUND_CM` is the nearest
  thing today, and the density table is where it should come from.
  Abutment across two different copies is no evidence at all and must
  not be counted — on a painted browser a paternal segment ending just
  where a maternal one begins looks like a crossover and is coincidence.
- Endogamy: where everyone shares with everyone, spots pile up and every
  stretch has a group. `icw_io.saturation` already says when the ICW side
  has nothing to find; the segment side needs its own version of that
  warning before a reader trusts a group.
- A group is not a triangulation group (above). The two checks we have
  are the verdicts and the shared-match graph, and the graph is ICW over
  the whole genome, not the stretch. Say so on the page: a reader who
  knows the term will otherwise supply the stronger claim themselves.
- How many passes, and whether they converge at all. Each pass can only
  add low-weight assertions, so it should settle quickly, but that is an
  argument, not a measurement.
- Independence: a match several sources name must count once in any
  weight (waypoint 5, models, item 5).

Private throughout: a stretch group names matches, who are living people,
so anything built goes to `data/` like `match_view` and `locus_view`.
