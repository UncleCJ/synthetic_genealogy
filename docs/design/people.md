# People: tree persons, matches and outlines as one kind

An open question, not a design: should the genome page and the family
page stop being two kinds of page over two kinds of thing, and become
pages over *people* — some of them ancestors, some of them placed
matches, some of them only outlined by evidence? Raised at the end of
the cluster-footprint work (2026-12-30), and written down here because
the measurements of that week kept pointing at it.

## What the model says today

- **Two focus kinds.** [views.md](../views.md) lists a person and a match
  as separate kinds of focus, with the family page over the first and the
  genome page and match report over the second.
- **One key joins them.** The lineage code: the copy model's blocks,
  placed matches and the family page's ancestors all carry one.
- **A link, made by hand.** A confirmed identity joins a match to a tree
  person; the genome page's column says whether the join was that or a
  guess from the name.
- **Unnamed people already exist.** Parent slots are two per person,
  filled or not, and evidence can outline an ancestor nobody has named
  ([concepts.md](../concepts.md)).

So the pieces of a merged model are there. What is not there is one kind
of thing with one page.

## Why this does not contradict "paths, not people"

That principle is about how DNA is addressed: along lineage codes and
Ahnentafel numbers, because DNA travels along paths and one person under
pedigree collapse holds several of them. It stays true whatever the pages
are indexed by. The question here is narrower: whether a match, an
ancestor and an outline are three kinds of record or one kind in three
states of knowledge. A merged kind would still carry paths, and a person
holding several paths is an argument for the merge rather than against
it, since a match reached by two paths is the same problem.

## What the week's work showed

Not proof, but the direction everything leaned:

- The match report already reads a match as a person with a position:
  where we share, stretch by stretch, on which copies, through which
  grandparent ([stretch-groups.md](stretch-groups.md)).
- A cluster is a putative ancestor nobody has named, and its footprint is
  evidence outlining them — which is the "outlined ancestor" the concepts
  already allow, arrived at from the DNA side
  ([cluster-footprint.md](cluster-footprint.md)).
- A cluster's footprint is a property of that ancestor, not of the donor
  who saw it: donors agree about where it sits, and pooling them widens
  the window a little. The thing being described is a person, while the
  page describing it is indexed by donor.
- The union of those footprints is an ancestor's partly reconstructed
  genome: a person-shaped object, indexed by position.
- And the warning, from the same week: a side-block does not split into
  lines by its footprints. Whatever a merged model does, it must not let
  an algorithm mint people out of clusters. An identity is an assertion
  with its provenance, as every other claim here is.

## What merging would mean

One kind, with a place in the tree that is known (a tree person), partly
known (a side, a grandparent, a lineage code — most placed matches) or
unknown (a cluster's outline, a match nobody has placed). Then:

- the family page and the genome page are two lenses over that kind, and
  a person's page carries whichever apply: pedigree, lifelines, segments,
  matches, footprint;
- an ancestor's page gains the matches that descend from them, which is
  the "ancestor focus" the genome lens already wants
  ([genome-lens.md](genome-lens.md));
- the match report becomes the page of a person whose place is not known
  yet, and improves by learning their place rather than by growing;
- placing a match is then one thing: an assertion moving a person from
  one state to another, with its evidence beside it.

## What it would cost, and what would decide it

- **Identity.** One person is several kits, several vendors and several
  cluster runs. Merging without solving that mints duplicates, which is
  the roadmap's independence-groups problem seen from the other end.
- **Whose tree it is.** MyHeritage is master for tree persons; this
  project does not invent them. A merged kind must keep "a person we
  record" apart from "a person the tree holds", or the master is lost.
- **Privacy.** Tree ancestors are long dead and matches are living. One
  kind over both makes it easier to leak the living into something
  committed, so the split that privacy-workflow.md keeps would have to
  survive the merge in the data even if the pages join.
- **Address and store.** The family page addresses a store id; matches
  are addressed by key per platform. One kind needs one address, which is
  a store change, not a view change.

The smallest thing that would decide it: give one ancestor a page that
lists the matches placed to them and the stretches those matches cover,
and see whether it reads as a better genome page or as a worse family
page. That is a page over the existing data — no merge, no store change —
and it is the honest test of whether people are the right unit.
