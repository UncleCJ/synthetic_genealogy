# CLUSTER_VIEW(1)

## NAME

sg cluster_view — one cluster's page: who is in it, and where they sit

## SYNOPSIS

    sg cluster_view SUBJECT CLUSTER [--platform NAME] [--out FILE]

## DESCRIPTION

Writes one self-contained HTML file, and the Markdown beside it, for one
in-common-with cluster. The members share with each other, so they are
probably one line; a cluster is therefore a putative ancestor with no name
yet, and the page says where that ancestor's DNA sits on the donors
([design/cluster-footprint.md](../design/cluster-footprint.md)). Which
ancestor it is stays a question for the evidence: nothing is asserted.

Browsing starts at the index on an ancestor's page (ancestor_view(1)),
which says which clusters land under a lineage code and how hard each
leans; this page is where one of them is read.

Four sections.

**Who is in it** — the members: the cM the vendor reported to the donor
whose list the cluster came from, the cM placed to a grandparent on any
donor, which donors those are, what the member's own segments point at
(`deep_labels.rank`, the branch and the leading spouse within it) and the
size of their tree. A member with no placed cM is in the cluster on shared
matches alone. Each name links to that match's report (match_view(1)).

**Where they sit** — the footprint: per lineage code, then per donor, the
stretches two or more members share, longest first. One copy at a time,
named by the code, because abutment across two copies is no evidence at
all; a cluster whose members sit on two codes is told as two footprints,
not one. **from** and **to** bracket the stretch, **cM** is the part of it
the members actually hold in common and **members** how many are on its
deepest place, as in ancestor_view(1). The start links to the locus view
there (locus_view(1)).

**Who parts company** — the pairs that meet at a spot without overlapping:
one member stops where another starts, so on the two sides of that spot
the donor's copy came down from different ancestors, and those two are
*not* on one line there. This is the sign a depth cannot carry. The odds
are `stretch_groups`' `EDGE_FLIP`, the simulator's for a spot with that
many ends: the method, not yet the values.

**What it leans to** — the share of the cluster's placed cM on the leading
code, and where the rest went. A cluster of one line should lean hard; one
spread over several is passing through, or the run cut too wide.

A stretch's members match the donor there, not each other. The clusters
say they share somewhere, the segments say they are here, and neither says
they share *there*: a footprint is not a triangulation group.

## OPTIONS

`SUBJECT` — the donor whose run the cluster comes from, as `family.toml`
names them. Membership is that run's cut of that donor's match list:
Genetic Affairs cuts afresh each time, so cluster 1 of one donor is not
cluster 1 of another, and the two are never pooled.

`CLUSTER` — the cluster's number in that run.

`--platform` *NAME* — the vendor's list the run was made from (default
`MyHeritage`). A match key is only the same person on the same vendor's
list.

`--out` *FILE* — where to write; the HTML goes beside it with the same
name. Default `cluster_SUBJECT_PLATFORM_CLUSTER.md` in the data folder.

## FILES

Reads `placed_segments.csv`, `copy_model_blocks.csv` (for what each member
points at) and the `[[icw]]` runs in `family.toml`. Writes the two files
above in the data folder.

The links out open pages other tools write, in the same folder: a member's
report comes from `sg match_view --focus NAME`, a locus page from `sg
locus_view --at CHROM:MB`. A link is dead until that tool has been run.

## NOTES

The page names matches, who are living people, so it is private and
written to `data/`. It makes no network requests and writes nothing back.

A run where an average match shares with much of the list has nothing for
clustering to find — in an endogamous line everyone shares with everyone
and the diagram comes out one block (`icw_io.saturation`). The index on an
ancestor's page refuses such runs; this page does not check, since it is
asked for one cluster by name.

## SEE ALSO

ancestor_view(1), match_view(1), locus_view(1),
[design/cluster-footprint.md](../design/cluster-footprint.md),
[design/stretch-groups.md](../design/stretch-groups.md)
