# Cluster footprints

A design on paper for browsing matches by cluster rather than one at a
time: where a whole in-common-with cluster sits on each donor's copies,
as stretches with a depth. Linked from its roadmap item (waypoint 2). The
grouping it runs on is [stretch-groups.md](stretch-groups.md); the pages
are [views.md](../views.md).

The match report answers *where do we share with this person*. Asked once
per match it is too much detail to see a family by, and it centres on
someone whose place in the tree is what we are trying to find. The
cluster is the better unit: its members are in focus together, and what
we want of it is not a list of names but the stretches they hold in
common, per donor.

## Placement in reverse

Placement asks, of each segment, which ancestor it came down from. This
asks the other way round: given a cluster — a set of matches who share
with each other, so probably one line — which stretches of each donor's
genome does it occupy? That is the project's own frame for recursive
deduction ([genetics.md](../genetics.md), "Recursive deduction"): the
ancestor's genome is the natural unit, and each donor's segments are
windows into it. A cluster is a putative ancestor we have no name for
yet, and its footprint is the part of that ancestor's genome we can see.

Nothing is inverted computationally: the same grouping is run with the
match as the line instead of the donor.

## The term

A **cluster footprint** is where one cluster's members sit on one donor's
copy: the stretches, each with how many members are on it. *Cluster*
keeps its meaning, an in-common-with cluster read by `icw_io`; *stretch*
and *stretch group* keep theirs. Settled 2026-12-30, with **cluster
index** for the table of them, and in the [glossary](../glossary.md) in
full: the words were provisional while the reading was, and both now have
code behind them.

## What exists

| Part | Where | What it gives |
| --- | --- | --- |
| cluster membership | `icw_io.load` | per run: match, cluster, cM, tree |
| the grouping | `stretch_groups` | spots, stretches, membership, abutments — with the match as the line, this is the footprint |
| segments | `placed_segments.csv` | subject, match, chrom, start, end, cM, parent, grandparent |
| shared matches merged | `match_graph` | one graph from several runs, support as reported / observable |
| votes against placement | `icw_phasing` | where the shared-match side disagrees with the segment side |
| when clustering is hopeless | `icw_io.saturation` | above about half, everyone shares with everyone |
| what a branch points at | `deep_labels.rank` | the ancestor the placed cM leans to |
| leave-one-out judgement | `copy_model.verdicts` | agrees / dissents / unclear per claim |

So the engine is built. What is missing is the reading: group per cluster
and donor, and a page to browse them by.

## The model

Per cluster, per donor, per copy where placement is sure enough:

1. The members' segments on that donor, 7 cM and up, as lines.
2. `stretch_groups.build` over them: the spots are where members' segments
   end together, the stretches lie between, membership says who is on
   each, and the abutments say which members part company there. Which
   reading of the grouping is a choice to make and record, as the match
   report had to: inference's reading, where a lone end is no boundary and
   a spanning segment vetoes a spot, or the reader's, where every end
   bounds a stretch so that a member holding part of one can be seen at
   all ([stretch-groups.md](stretch-groups.md)).
3. The **depth** of a stretch is how many distinct members are on it. The
   footprint is the stretches with depth above one, in cM order.
4. Beside each stretch, what placement already says about it: the
   grandparent or side the members' segments carry there, and how much
   they agree.

The same cluster is grouped on each donor in turn. A cluster that is one
ancestor's line should land on one place per donor, and the places should
be related across donors, because the siblings' copies are mosaics of the
same grandparental genome.

## Does it hold?

Measured on the family's own data before anything was designed, then
measured again when the first reading looked too pessimistic. Cluster
members concentrate well above a null drawn from matches of the same size
on the same donor, and a cluster found on two donors is nearly always in
the same place on both. The figures are in the commits; they are not
repeated here, since numbers from runs go stale.

**A single best place is the wrong summary, which is why this design does
not use one.** The first measurement asked where each cluster peaks on
each donor and compared the two points. Most of the apparent disagreement
was the comparison's fault: the peak is an argmax over many near-equal
positions, and at the other donor's point the cluster usually still has
most of its depth. Scoring by what survives at the other place rather than
by the argmax raises agreement sharply. The footprint — the stretches with
their depths — is the object; the peak was only a cheap proxy for it.

What is left after that correction is mostly not a fault either. Where two
donors really do hold a cluster in different places, placement usually
says the same grandparent at both: one line, and the donors carry
different pieces of it, which is what siblings do and exactly the case the
ancestor's genome is reconstructed from. Clusters whose two places sit
under different grandparents, or different sides, are rare. Pile-ups do
not explain the difference: the places where donors differ are no more
crowded than the places where they agree.

So the page should not treat two donors' different places as a warning. It
should put them side by side under the grandparent they share, as two
windows into one ancestor's genome, and keep the warning for the rare
cluster whose places fall under different ancestors.

## How wide a window is it?

Measured as well, since the page will show a union and a reader will take
it for the ancestor: a cluster's footprint pooled over its donors is a
small part of a grandparent's genome. Pooling helps, modestly — the union
is wider than the best single donor's — and it saturates: the third donor
adds something, the fourth adds almost nothing to the extent, whatever it
adds to confidence.

There is a ceiling, and it belongs on the page. **Count positions, not
shares of DNA** — the mistake this design made at first, caught when the
ancestor page was built on the copy model's own blocks. A grandparent
gives a grandchild about a quarter of their DNA, but covers about half
their *positions*, because at each of those places the other copy comes
from the other side; the blocks bear it out, a donor's four grandparent
codes summing to about two genomes. So a grandchild can show about half of
one grandparent, a child all of a parent, a great-grandchild a quarter,
and k donors between them one minus the product of what each cannot show
— for three grandchildren, seven eighths rather than the four sevenths an
earlier reading of this section claimed.

A cluster whose union approaches that ceiling is not one ancestor's line
at all — it is the whole side, and the handful in this family's data that
come nearest are large clusters on one grandparent, which is what a side
looks like when clustering gathers it in one block. The correction moves
those clusters from the ceiling to about two thirds of it, and leaves the
reading intact: they still stand an order of magnitude above the ordinary
cluster, and the same three are the ones a half-the-ceiling flag catches.
So the index should carry the union *against the ceiling for its donors*,
not the raw cM: a line shows a small fraction of what its donors could
show, a side most of it, and the two should not be read the same way.

The union is positional, not by copy: a grandparent has two copies at
every place, and which one a cluster sits on is `grandparent_copies`'
question, not this one.

### Which clusters are whole sides, and why

Worth knowing, since the page must flag them. The ones at the ceiling in
this family's data are large clusters full of close kin: several times the
members of an ordinary cluster, a much higher median match size, and a
good share of members close enough to be second cousins or nearer, where
an ordinary cluster has none at all. Dropping their largest members
barely moves the union, so no single hub is holding them together — the
whole membership is close.

That is clustering working as designed on a list that was not cut for it.
A close relative shares with nearly everyone on their side, so admit
enough of them and the in-common-with graph has no reason to split the
side at all; each close match covers a lot of genome, and together they
cover about everything the donors inherited from that grandparent. It is
not endogamy: saturation is low in every run here, so there was plenty
for clustering to find. The remedy belongs to the run, not the page — an
upper cM cut when the clustering is made — but runs arrive as they are,
so the page states what it sees.

The flag to use is size, closeness and the union against the ceiling.
**Not purity**: these clusters are as pure as any, almost entirely on one
side and mostly on one grandparent, and a purity column would pass them.
That is the case for reading the union against the ceiling instead.

Cutting the close matches out does not undo it. Tried both ways — leaving
them out of the cluster as it stands, and re-clustering the
in-common-with graph without them, with the same clustering run on the
whole graph as a control, which reproduces the block and so is fair to
compare against. Either way the side shrinks rather than splits: the
widest community falls well short of its ceiling once the close matches
are gone, and further still without the ordinary ones, while the number
of communities barely moves. The close kin were carrying the coverage, not
holding the block together, which agrees with no single member mattering
much when dropped.

It is tempting to answer that the segment side can split what the
shared-match side cannot — members of one block on different stretches
being different lines — and that was claimed here before it was tested.
Tested, it does not hold. Joining members who share a stretch makes a
graph so dense that community finding splits it whatever is there, and
the split it finds is no better than one found in the same graph with its
weights shuffled. Joining only members who *end at a spot* together,
which is the strong membership the grouping already distinguishes, gives
a sparse graph and a clean-looking split, and that one is no better than
its null either.

What survives is weaker and worth stating exactly: built from each donor
separately, the splits agree above chance every time, and never
disagree — but they agree only slightly. So there is structure inside a
side-block, and it is too weak to cut the block into lines with. The page
should show a stretch's membership as what it is, the members sharing
that stretch, and must not promote it to a group of people on one line.
Doing that would be inventing the very conclusion a genealogist is
supposed to reach with evidence.

## What it would show

- **A cluster index**, per run: the clusters, their size, how many members
  are placed, the grandparent their segments lean to, and the depth of
  their deepest stretch. Browsing starts here, not at a match. *Built*, as
  `footprints.index`, drawn by cluster_view(1) with no arguments and cut
  to one ancestor on that ancestor's page (ancestor_view(1)). Read with a
  lineage code it groups on that code's segments alone, which is how the
  "which copy" question below is answered for this use: the ancestor's
  copy, named by the code. Saturated runs are refused there, as asked
  below.
- **A cluster page**: the members (with cM per donor, tree links, what
  each points at), and per donor the footprint — stretches with depth,
  the copy, and the members on each — plus the abutting pairs, which are
  the members the segments say are *not* on one ancestor there. *Built*,
  as cluster_view(1), which runs the grouping once per lineage code the
  members are placed on: one copy at a time, since abutment across two
  copies is no evidence at all.
- **Links out**, not duplication: a member opens the match report, a
  stretch opens the locus view, the ancestor leans on `deep_labels.rank`.
- **Nowhere else.** No new output file and no assertions written: a
  footprint states what is observed, as the match report's table does.

## Open questions

- **Pile-ups inflate depth.** A stretch in a dense region gathers members
  because everyone is there, not because of one ancestor. This is the
  density knowledge [stretch-groups.md](stretch-groups.md) asks for, still
  unbuilt, and until it exists the depth of a stretch in a flagged region
  means little. The page must say so rather than rank by depth alone.
- **Cluster membership is per run and per donor.** Two runs over the same
  donor cut differently, and a cluster from one donor's list is not the
  same object as one from another's. `match_graph` merges runs for the
  graph; whether footprints should be computed per run or over the merged
  graph is open, and the answer decides what "the same cluster" means.
- **Which copy.** As in the stretch groups design: grandparent where
  placement is sure, side where it is not; members placed on neither are
  in no footprint and may be the interesting ones.
- **Endogamy.** `icw_io.saturation` already says when the shared-match
  side has nothing to find; a footprint built from a saturated run is
  noise and should be refused rather than drawn.
- **A footprint is not a triangulation group** — the members match the
  donor, not each other, on that stretch. The ICW side says they share
  somewhere, the segment side says they are here; neither says they share
  *here*. The page has to state that, as the match report does.
- **The union across donors** is the thing this points at and this design
  does not reach: one ancestor's partly reconstructed genome, the idea
  genetics.md already names (Borland-style reconstruction). The footprints
  of one cluster on several donors are windows into it; they usually agree
  where they overlap, they widen the window a little, and they stop
  widening it after the third donor. Drawing that union as an
  ancestor's genome means separating the grandparent's two copies first,
  which is `grandparent_copies`' work, so the next design is that one
  joined to this, not this one extended.
- **What to do with it.** Naming the ancestor behind a footprint is the
  prize, and it is the step this design stops before: it would write
  assertions, and the circularity warning in
  [stretch-groups.md](stretch-groups.md) applies unchanged.

Private throughout: a cluster names matches, who are living people, so
anything built goes to `data/`.
