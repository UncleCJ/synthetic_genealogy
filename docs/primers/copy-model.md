# The copy model, read end to end

How a donor's genome comes to carry an opinion, with a probability, about
which ancestor each stretch came from. This is the narrative;
[genetics.md](../genetics.md), "The copy model", holds the parameters and
the measured results.

## What it is asked

Every person carries two copies of each chromosome, one from each parent.
The copy model treats them separately, and asks the same question of each:

> Walking from one end of this copy to the other, which ancestral line is
> it under at each point?

It does not answer once per chromosome. It holds a running belief the whole
way, and can say how sure it is anywhere.

## The state

A **lineage code** names a path up the tree: F for father, M for mother, so
FFM is the father's father's mother. The model's state at a point is the
code at a chosen depth. At depth three the paternal copy has four possible
states — FFF, FFM, FMF, FMM — and the maternal copy its own four.

So "the state" means: *this stretch of this copy came down through that
great-grandparent*.

## The transitions

Moving along the chromosome, the code can change, and each letter changes
for its own reason: letter *j* changes where the ancestor at level *j* − 1
had a crossover in the meiosis that passed this DNA on. The chance of that
comes from the genetic map, as in the phasing.

Two consequences worth holding on to:

- When a letter changes, the letters below it now describe **a different
  person's** genome, so they are drawn afresh. They carry nothing across
  the change.
- A change deep in the code with no change above it is an **ancestral
  breakpoint**: a crossover in that ancestor's own meiosis, visible to us
  generations later.

## The evidence

Everything the model knows enters as a **factor** on the state — a nudge
for some codes and against others, at the places it applies. All of it is
optional; the model runs on little or much.

| Evidence | What it says |
| --- | --- |
| A match whose path we know | this copy is under that path, across the shared segment |
| A segment end | a soft vote for a crossover nearby, on our side's meioses |
| Phased siblings' copy labels | one shared state per parent, named for every sibling carrying that copy |
| A hand painting | a claim like any other, weighed by its quality |

The last row is a principle rather than a detail: **a hand painting does
not weigh more for having a person behind it.** It is weighed by how sure
the link is, exactly as a tree claim would be.

## How much a claim weighs

Each claim gets a weight: the chance it is right, which is the confidence
of the link to the tree multiplied by the chance a segment that long is
real at all. The second factor matters more than it looks — short segments
from the vendors are often false, so a short segment says little even when
the genealogy behind it is certain.

The weight enters as a mixture: *with probability w I claim this, with
probability 1 − w I say nothing.* Two further adjustments keep the
arithmetic honest:

- the claim is **tempered** so that a whole segment counts as one
  observation, rather than as one vote per position along it;
- overlapping segments from the same match are merged first.

One limit to know about: every claim carries an independence group, so that
a match named by several sources could be counted once, but nothing weighs
by it yet. A match that several sources name counts once per source.

## Segment ends

The end of a shared segment marks a crossover — but in whose meiosis? Of
the meioses that could have cut it, about half are on our side. So an end
counts as a crossover on our copy with probability one half times the
claim's weight, spread across our side's meioses.

This is a small addition with a measurable effect: it makes a disagreement
a more reliable sign that the segment was false, at the cost of fewer
confident answers elsewhere.

## When there are phased siblings

Given a phased sibling set, the copy labels let *every* sibling's claims
name one belief per parental copy. What a cousin establishes about one
sibling is thereby established for every sibling carrying that copy, and
the model becomes far surer across far more of the genome.

It also repairs the phasing's one firm guess. Where the painting votes a
copy's name once per chromosome, the copy model can follow the claims
through a place where the phasing's labels flip meaning.

## Calibration

A posterior of 0.9 should mean right nine times in ten, and that does not
come for free.

The single-donor model loses part of a segment's evidence to the crossovers
it allows inside that very segment, and compensates by counting each
segment twice. The sibling model does not need that; it counts each segment
once and instead allows a small chance that a phasing label is wrong, which
holds its confidence down where it should be.

## What comes out

Three things, from the forward–backward pass — which, unlike the phasing's
single best path, gives a full distribution at every point:

1. **Posteriors** along the chromosome: the whole spread over ancestral
   lines.
2. **Blocks** of the most likely state, each with its mean posterior.
3. **A verdict on every claim**, computed leave-one-out.

## The verdict

For each claim, the model recomputes the posterior over that segment *with
that claim removed*, and asks whether it still reads the copy as being
under that claim's code. The question is "do I agree with you when I am not
listening to you?"

The three outcomes are measured against the prior — the share of states
that sit under the code anyway, so that a vague claim is not congratulated
for being right by construction:

- **agrees** — the posterior is well above the prior;
- **dissents** — the posterior is well below it;
- **unclear** — in between, which is a verdict of its own, not a weak
  dissent.

A dissent usually means, in order of how often: the segment was never real;
the match was joined to the wrong person; the tree path above that person
is wrong; or the model has little to go on there.

## Its relation to the phasing HMM

Both are hidden Markov models along a chromosome, and they stack rather
than compete: the phasing's output is one of the copy model's inputs.

| | [phasing HMM](phasing-hmm.md) | copy model |
| --- | --- | --- |
| Hidden state | which parental copy each sibling carries | which ancestral line this copy is under |
| Observed | raw genotypes, SNP by SNP | claims: matches, ends, labels, paintings |
| A transition | a sibling's meiosis crossed over | an ancestor's meiosis crossed over |
| Decoding | one most likely path | a distribution at every point |
| Answers | who carries what, sides unnamed | which ancestor, and how sure |

The decoding row is the one with consequences. A single best path cannot
say how much it would change if one claim were removed, so the verdicts
above are possible only because this model keeps the whole distribution.
