# vphase

[![tests](https://github.com/UncleCJ/vphase/actions/workflows/tests.yml/badge.svg)](https://github.com/UncleCJ/vphase/actions/workflows/tests.yml)

Which grandparent three full siblings inherited, where, from their raw DNA
files. Automated visual phasing: the siblings' genotypes in (and a
parent's, if one has tested), a painting of each sibling's DNA by grandparent out, with
the matches sorted by the grandparent they came through.

Everything runs locally. Nothing is uploaded.

![Three siblings' chromosomes 1-3, each painted in four colours by the grandparent it came from](https://raw.githubusercontent.com/UncleCJ/vphase/main/docs/img/painting.png)

*Chromosomes 1–3 of the demo's made-up siblings anna, bo and cia: for each,
the upper bar is the copy from their father, coloured by which of his
parents it came from, the lower bar the copy from their mother. Where a
colour changes, a crossover. The demo's whole report, with the sibling
comparisons, each relative's claims and the sorted matches, is one
self-contained page: [docs/demo/report.html](https://github.com/UncleCJ/vphase/blob/main/docs/demo/report.html)
(download it and open it in a browser).*

## What you need

- Raw DNA files (autosomal genotypes) of **three full siblings**.
  Validated on FTDNA Family Finder; MyHeritage, 23andMe and AncestryDNA
  files are read from their documented formats.
- To name the grandparents: a few **relatives of known lineage**, their
  shared segments with the siblings (chromosome-browser exports from FTDNA
  or MyHeritage, or DNA Painter profiles), and where they sit in a family
  tree (GEDCOM). Without them the painting has the right shape but
  anonymous colours.
- Optional, and worth a lot: **the mother's** raw file and match list.
  Her kit sharpens the decoding and says which side is hers; her list
  sorts matches to a side.
- Python 3.11 or newer.

## Install and try it

    pip install vphase        # or: uv tool install vphase
    vphase demo

The demo makes up a family (three siblings, their mother, a relative
through each grandparent, a dozen other matches, a small family tree),
phases it in under a minute and compares the result with the made-up
truth: about 97% of the painting has the right grandparent. Open
`vphase-demo/report.html`. `vphase demo --no-mother` does the same as if
the mother had never tested: about 89%, and no match sorted.

With your own files:

    vphase check anna.csv.gz bo.csv.gz cia.csv.gz [--mother mum.csv.gz]
    vphase segments anna=anna_segments.csv bo=bo_segments.csv [mum=mum_segments.csv]
    vphase relatives --gedcom tree.ged --proband @I1@ --links links.csv
    vphase run anna.csv.gz bo.csv.gz cia.csv.gz [--mother mum.csv.gz] \
        --segments segments.csv --relatives relatives.csv --map hapmap2_grch37/ --out phased/

`check` comes first for a reason: a half-sibling or a swapped file gives a
confident, wrong answer, not an error. Commands and files:
[vphase(1)](https://github.com/UncleCJ/vphase/blob/main/docs/man/vphase.1.md),
[vphase-files(5)](https://github.com/UncleCJ/vphase/blob/main/docs/man/vphase-files.5.md).
In a notebook: [notebooks/phase_three_siblings.py](https://github.com/UncleCJ/vphase/blob/main/notebooks/phase_three_siblings.py)
(a jupytext notebook, `pip install "vphase[notebook]"`; outputs are never
saved). `run` also writes a DNA Painter profile backup per sibling.

For real kits, give `run --map` a genetic map: HapMap II on GRCh37
(genetic_map_HapMapII_GRCh37.tar.gz from NCBI's HapMap FTP,
hapmap/recombination/2011-01_phaseII_B37). Without one, 1 cM per Mb.

## Words

- **Copy:** each of us carries two copies of every chromosome, one from
  each parent; each parent's copy is a mosaic of that parent's two
  copies, i.e. of two grandparents.
- **Crossover:** where a sibling's copy from one parent switches from one
  grandparent to the other.
- **Side:** a parent's copies as the model sees them, A and B: anonymous
  until the mother's kit, or the relatives, say which is hers.
- **Lineage code:** a path up the tree from the siblings, one letter per
  generation, F father, M mother: `MF` is the mother's father.
- **Anchor, claim:** a relative of known lineage, and what each of their
  segments says: "this sibling's DNA here came down `MF`".
- **FIR, HIR, NIR:** fully, half and not identical regions between two
  siblings: both copies the same, one, none.

## How it works

At every position each sibling carries one of the father's two copies and
one of the mother's. Manual visual phasing compares the sibling pairs
(FIR/HIR/NIR) and reasons that a crossover in sibling X changes both
comparisons involving X and leaves the third. That reasoning is a hidden
Markov model over inheritance vectors (the Lander–Green algorithm), so
`model.py` lets Viterbi do the bookkeeping: for three siblings the state
has 16 values, whether sibling 2 and sibling 3 carry the other copy than
sibling 1, on side A and on side B. The mother's genotypes, when given,
enter the emissions; segments two siblings share end to end with a match are soft
evidence that they carry the same copy there. Emissions are tempered
(`TEMPER`), as neighbouring SNPs are not independent.

The sides are A/B, not paternal/maternal, and the 0/1 grandparent labels
are arbitrary. `labels.py` names them from two kinds of outside evidence:

1. **The mother's kit**, if there is one. Her genotype must equal the sum
   of the two reconstructed alleles on her side. A rolling vote says which
   side is hers; runs with the same answer are blocks, inside which the
   labels mean the same copy for every sibling. Without her kit, each
   chromosome is one block and the claims choose the side: the one under
   which they agree most (under the wrong one, a maternal relative votes
   on the father's copies and the votes cancel).
2. **Claims** (`anchors.py`, `dnapainter.py`). A sibling who shares a
   segment with a relative of lineage `MF` carries the mother's father's
   copy there; one who lacks a segment the mother (or another sibling)
   shares with that relative, at 10 cM and up, carries the other
   grandparent's. Inside a block, each claim votes, weighted, for what
   the labels mean; each is judged by the others only, and dissent is
   reported, not dropped.

`place.py` then sorts matches: a segment is on the mother's side where she
shares it, on the father's where a long one is missing from her list, and
on the grandparent whose painted copy covers it. Without her list, the
side stays open and matches are not sorted.

## How far to trust it

- `check`: relationships from genotypes (KING-robust kinship; opposite
  homozygotes tell parent and child from siblings).
- `run --holdout`: each relative left out and judged by the others'
  painting.
- `run --gedmatch`: GEDmatch's own one-to-one comparisons against the
  decoded sibling pairs.

On one real family (three siblings and their mother, FTDNA kits):
GEDmatch agrees with the decoded pairs on 93% of the genome; 78 relatives
linked through a family tree, each held out, agree with the others on 87%
of their SNPs (95% at grandparent depth). The demo's synthetic families
are easier than real chips (no genotyping errors, no linkage
disequilibrium): they show the method working, not its accuracy.

Without the mother the demo drops from 97.5% to 89%: a chromosome with
few claims is close to a coin toss, the decoding can swap the sides partway
along a chromosome where nothing marks it, and close crossovers merge.
On the real family, the mother's kit and her match list held back: the
painting agrees with the one made with her on 89% (17 of 22 chromosomes
at 98% or more, five near 50%), and the 77 held-out relatives agree with
the others on 88% of their SNPs, as with her (87%). Which of the two
paintings is right on those five chromosomes is open.

Not done: the X chromosome; the father's kit in place of the mother's;
sorting matches without the mother's list.

## Layout

`model` (decoding), `labels` (naming), `anchors`, `dnapainter`, `gedcom`,
`readers` (inputs), `place`, `report`, `plot` (outputs), `check`,
`validate` (trust), `synth` (synthetic families), `cli`. The modules import
only numpy, pandas, matplotlib and each other; `tests/` checks it.

## Developing

    pip install -e ".[dev]"
    python -m unittest vphase.tests.test_vphase
    ruff check . && ty check .
    python docs/showcase.py      # after a change to the model, plot or report

`docs/showcase.py` rebuilds the picture above and the demo report from the
synthetic family, so both may be committed. Real DNA never is:
`git config core.hooksPath hooks` turns on a pre-push guard that refuses
raw kits, segment lists, trees and notebooks with outputs.

A release: raise `version` in `pyproject.toml`, then from a clean clone
`uv build`, `uvx twine check dist/*`, `uv publish`, and tag the commit
`v` and the version. Links here are absolute, as PyPI shows this page too.

Developed inside [synthetic_genealogy](https://github.com/UncleCJ/synthetic_genealogy)
as `sg/vphase` and split out from there with `git subtree split`; changes
go there first. MIT licensed.
