# The genome lens

A design on paper for the genome page's focus kinds beyond the donor,
linked from its roadmap item (waypoint 2). What the page shows today is in
[views.md](../views.md).

One segments lens; the painting made interactive, and the place where the
copy model's findings are seen.

**Focus kinds.**

- *Donor:* 22 chromosomes, two copies each, blocks in lineage colours.
- *Ancestor* (a lineage code): where that ancestor's DNA lies in every
  donor, siblings stacked so their crossovers line up; the matches placed
  under the code beside it. New: nothing shows this today.
- *Match:* its shared segments against the donor's blocks (today the
  browser in `match_view`).
- *Locus:* everyone sharing at one interval, with the pile-up check (today
  `locus_view`).

**Draws.** Position along the chromosome is the axis (in cM, bp on
hover). A block is a bar in its code's colour, faded by posterior; segment
ends and siblings' crossovers are ticks; a donor or copy with no data is
blank, not grey. Depth is a control: grandparents (level 2) or
great-grandparents (level 3), a deeper code drawn inside its parent's hue.

**Counts first.** Per donor and code, the share of the genome placed
against the expected (a grandparent about a quarter); per ancestor, the
cM found across donors and the matches placed under the code.

**Interactions.**

- Hover a block: code, ancestor's name, posterior, model, the assertions
  that support it and their leave-one-out verdicts.
- Click a block: that ancestor becomes the focus; a context link opens
  the family page on them.
- Brush a stretch: that locus becomes the focus.
- A list of disagreements: assertions whose verdict goes against them,
  and stretches where the models or the painting disagree. For the DNA
  what errata are for the tree: the work to do.

**Reads** (all rebuilt state):

| What | From |
| --- | --- |
| blocks | `copy_model_blocks.csv`: chrom, side, cM and bp span, lineage, posterior, subject, level, model |
| crossovers | `phasing_crossovers.csv` |
| verdicts | `copy_model_verdicts.csv` |
| placed matches and segments | `copy_model_placed_matches.csv`, `copy_model_placed_segments.csv` |
| code → person, names | the store, codes computed as `familyview.lineage_codes` does |

**Writes.** Nothing at first. Later a descent assertion confirming or
rejecting a placement, which needs the decision on how views get their
data ([roadmap](../roadmap.md)): a static page cannot write.

**Questions for the store and the models.**

- Blocks exist at levels 2 and 3 only; deeper codes wait on deep labels.
- Single-donor and sibling models both write blocks; the lens shows the
  one placement reads (`[placement] method`) and marks where they differ.
- Pedigree collapse gives one ancestor several codes; the ancestor focus
  takes the union.
- Partial MyHeritage panels: absence of a match there means little, so
  coverage is drawn per platform.
- The X chromosome has no model yet; it is drawn as absent.
- Size: blocks and crossovers are small enough to embed; placed segments
  (tens of thousands of rows) are loaded per focus or summarised.

**Steps.** Donor focus (built 2026-11-14: blocks, fade, dissents,
counts; no segment ends or crossovers drawn yet; since 2026-11-15 led by
the donor's match list, whose listed or selected matches' segments are
drawn under the copies, so it serves donors the model cannot paint);
then the ancestor focus and an "in the genome" link from
the family page; then match and locus as focus kinds, folding in
`match_view`'s browser and `locus_view`.
