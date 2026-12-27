# The phasing HMM, read end to end

How three siblings' raw DNA becomes a painting of their four grandparents.
This is the narrative; [genetics.md](../genetics.md), "Phasing", holds the
parameters and the measured results, and
[sg/vphase/README.md](../../sg/vphase/README.md) describes the package.

## What we start with and what we want

Every person carries two copies of each chromosome, one from each parent.
A parent passes on neither copy intact: making an egg or sperm, their two
copies pair up and swap stretches at a few points, the **crossovers**, and
one mixed copy goes on. So each sibling's paternal copy is a mosaic of
their father's two copies, and likewise on the mother's side.

Three full siblings are therefore three different mixes of the same four
grandparental copies. What we want is to read, along each chromosome, which
grandparent each stretch of each sibling came from. Nobody tested the
grandparents; the siblings' own genotypes are all we have.

## The hidden thing

At any one point on a chromosome, the fact that decides everything is:
**which of the two parental copies does each sibling carry here?** That
fact is the **inheritance vector**, and it is hidden — the genotypes show
it only indirectly.

Three siblings and two parents would give many combinations, so the vector
is written *relative to sibling 1*. On one parent's side, two bits are
enough: does sibling 2 carry the same copy as sibling 1 here, and does
sibling 3? Four possibilities per side, two sides, sixteen states in all.

Writing it relatively costs nothing we had, because siblings alone cannot
tell a father's side from a mother's, nor a grandfather's copy from a
grandmother's. The two sides stay anonymous, A and B, until something
outside the siblings names them.

## Reading the genotypes

At each SNP we observe three genotypes, one per sibling. If we also knew
the four parental alleles at that SNP, each of the sixteen states would
predict exactly what the three siblings must show. We do not know those
alleles, so the model sums over all their combinations, weighting each by
how common that allele is in the population.

Two allowances make this survive real data:

- **Genotyping error.** A small per-genotype error rate, so one bad call
  cannot rule a state out outright.
- **Tempering.** Neighbouring SNPs are inherited together, so treating each
  one as independent evidence counts the same information many times over.
  The model therefore raises each SNP's evidence to a power below one.
  Without it the decoder invents crossovers: short double flips that no
  meiosis would make.

## Moving along the chromosome

Between two neighbouring SNPs, the state can change, and it changes exactly
when a meiosis had a crossover there. The chance of that comes from the
genetic map, through Haldane's formula: far apart in centimorgans means a
flip is likely, close together means it is not.

Which bits flip is the rule that visual phasing does by eye:

- a crossover **in sibling 1** flips *both* relative bits, because the
  reference moved, not the others;
- a crossover **in sibling 2 or 3** flips only that sibling's own bit.

The two parental sides recombine independently, so their transitions are
simply combined.

This is also why siblings alone leave an ambiguity: two siblings
recombining at one spot looks exactly like the third doing so. The decoder
picks one reading; which one it picked matters later.

## Deciding the path

With a probability for every state at every SNP and for every change
between them, the decoder takes the **single most likely path** along the
whole chromosome — the Viterbi path. One answer per position, not a spread
of opinion.

That choice fits the question. We want a definite statement of who carries
what, to build everything else on.

## What comes out

From the decoded path:

- each sibling's copy, per side, at every SNP;
- the crossovers, attributed to the sibling whose meiosis made them;
- a painting of the two grandparental copies per sibling and side.

The sides are still anonymous. Naming them — which side is paternal, which
copy is the grandfather's — is a separate step that uses a parent's kit
where there is one, and otherwise relatives at known paths.

## Where this hands over

The painting names each copy by a vote, once per chromosome and block. It
is a firm answer, and firmness is its limit: where the decoder resolved
the two-or-one ambiguity the other way, the vote carries that reading
through without a trace of doubt.

The [copy model](copy-model.md) takes the same copy labels as *soft*
evidence instead, which is how a later, better-supported claim can
outweigh them.
