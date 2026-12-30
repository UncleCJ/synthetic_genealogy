# ANCESTOR_VIEW(1)

## NAME

sg ancestor_view — one ancestor's page: who shares their genome, and where

## SYNOPSIS

    sg ancestor_view CODE [--top N] [--out FILE]

## DESCRIPTION

Writes one self-contained HTML file, and the Markdown beside it, for the
ancestor a lineage code names. The match report asks where we share with
one person; this asks the other way round, of one ancestor: how much of
them each donor carries, who is placed under the code, and where those
matches sit on the ancestor's genome.

Four sections.

**What the donors carry** — the cM the copy model paints as this
ancestor's, per donor. A position is counted once however many blocks hold
it: the sibling and single-donor models both write blocks, and the sibling
model is read where a donor has it. Blocks under 0.9 posterior are left
out.

**The matches placed here** — every match with a segment placed under the
code, by total cM: the donors it is placed against, its cM, its longest
segment and how many chromosomes it lies on. The largest 40 are listed and
the rest counted.

**Where they sit** — the stretches two or more matches share, per donor,
longest first: **from** and **to** bracket the stretch, **cM** is the part
of it the matches actually hold in common, how many are on it at its
deepest, and who they are while they are few. The two differ because a
stretch runs between spots and a spot needs ends of two different matches:
one match's lone end is no boundary, so a stretch can reach across a gap
where nothing was called. Membership alone would then count two matches
that never meet; what is reported is the part they are both on. This is the stretch grouping (`stretch_groups`)
with the match as the line instead of the donor
([design/cluster-footprint.md](../design/cluster-footprint.md)). It is run
over the largest matches only (`MAX_SET`), because every match placed
under a grandparent is thousands of people and a stretch carrying hundreds
of them, which says where the donors have coverage rather than who shares
this ancestor.

Spots where every end runs the same way are kept here, unlike in
inference, where an all-stops cluster is read as the chip's SNPs running
out: matches descending from one ancestor stop together where that
ancestor's segment ends, and dropping those spots leaves one long stretch
carrying everybody. On this family's data such spots recur across donors
no more often than two-way ones, so they do not look like an artefact of
the chip.

**How much of them we see** — the union of those matches' segments by
position, what the copy model paints as the ancestor's, and what the
donors could show at all. A grandchild carries about half an ancestor's
positions (a quarter of their DNA, but at each of those places the other
copy comes from the other side), a child all of them; the ceiling is one
minus the product of what each donor does not carry. Positions only:
which of the ancestor's two copies a match sits on is the copy model's
question.

## OPTIONS

`CODE` — the ancestor's lineage code, read from the proband: `FF`, `FM`,
`MF` or `MM`, in either case. Deeper codes wait on deep labels, as the
copy model's blocks do.

`--top` *N* — group the stretches over the largest N matches by cM under
the code (default 30). The boundaries come from the closest kin: on this
family's data the number of stretches is much the same from 20 matches
up, and a wider cut adds members to the stretches already there rather
than cutting new ones. So a narrow cut (5 or 10) gives fewer, longer
stretches of the nearest relatives, and a wide one the same shape with
more names on each.

`--out` *FILE* — where to write; the HTML goes beside it with the same
name. Default `ancestor_CODE.md` in the data folder.

## FILES

Reads `placed_segments.csv`, `copy_model_blocks.csv` and the store (for
the ancestor's name and each donor's own code). Writes
`ancestor_CODE.md` and `ancestor_CODE.html` in the data folder.

## NOTES

The page names matches, who are living people, so it is private and
written to `data/`. It makes no network requests and writes nothing back:
it states what is placed, and asserts nothing.

A donor whose own code does not run through the ancestor is left out of
the ceiling, not of the tables; placement itself only labels the codes for
donors the proband's codes reach (genomeview's `fit`).

## SEE ALSO

match_view(1), locus_view(1), genomeview, [views.md](../views.md),
[design/people.md](../design/people.md)
