# VPHASE(1)

## NAME

vphase — which grandparent three full siblings inherited, where, from their raw DNA files

## SYNOPSIS

    python3 -m sg.vphase demo [--out DIR] [--seed N] [--no-mother]
    python3 -m sg.vphase synth DIR [--seed N]
    python3 -m sg.vphase check KIT KIT KIT [--mother KIT] [--names A,B,C]
    python3 -m sg.vphase segments NAME=FILE ... [--out CSV]
    python3 -m sg.vphase relatives --gedcom FILE --proband ID --links CSV [--out CSV]
    python3 -m sg.vphase run KIT KIT KIT [--mother KIT] [--names A,B,C]
                         [--segments CSV --relatives CSV] [--dnapainter NAME=FILE ...]
                         [--map FILE_OR_DIR] [--holdout] [--gedmatch A,B,IBD,FIR ...]
                         [--out DIR] [--force]

Standalone (`pip install .` in the split-out repository): `vphase …` or
`python3 -m vphase …`, the same commands.

## DESCRIPTION

Automated visual phasing. From three full siblings' raw genotype files
(and their mother's, if she has tested), a hidden Markov model decodes, along each chromosome, which
of each parent's two copies every sibling carries and where those switch
(crossovers). Relatives of known lineage then name the copies: which
stretches came from the paternal grandfather (FF), paternal grandmother
(FM), maternal grandfather (MF) or maternal grandmother (MM). Each
relative's claims are judged by the others, and dissent is reported, not
dropped.

Everything runs locally; nothing is uploaded. Files: vphase-files(5).

**demo** writes a synthetic family (three siblings, their mother, one
relative per grandparent) to `DIR/family/`, phases it into `DIR/` and
compares the result with the simulated truth, the painting and the sorting
of twelve matches it was not told about. No DNA of anyone needed; about 15
seconds. `--no-mother` runs it as if she had never tested: no kit, no
match list.

**synth** only writes the synthetic family: kits, `segments.csv`,
`relatives.csv`, `truth.csv`, and the family tree as `tree.ged` with
`links.csv`.

**segments** gathers the testers' chromosome-browser exports (FTDNA,
MyHeritage) into one `segments.csv`; `NAME` is the tester (a sibling's
name, or `mum` for the mother).

**relatives** reads a family tree (GEDCOM) and `links.csv` (which match is
which person in it) and writes `relatives.csv`: for each match the path
from the proband (one of the siblings) up to the closest ancestors they
share. Matches related through both grandparents of a side, or not at all,
are listed but name no grandparent.

**check** tells, from the genotypes alone, how the kits are related (same
person, parent and child, full siblings, second degree…) and says what is
wrong for phasing: a half-sibling, a duplicated or swapped file, a mother
who is not one. Also how many SNPs all kits share: kits from different
chips overlap thinly.

**run** checks, phases and names the grandparents. It stops if the check
finds a problem (`--force` runs anyway). With the mother's kit, her kit
says which side is hers; without it, the relatives' claims choose, a whole
chromosome at a time. Without relatives the grandparents stay unnamed.
With `--segments` and the mother's segments among them it also sorts every
match: each sibling's segment goes to
the mother's side where she shares it, to the father's where a segment of
15 cM or more is missing from her list, and then to the grandparent whose
painted copy covers at least 80% of it; a match goes to the grandparent
holding 80% of its sorted cM. It writes `report.html` (open it first) and a
DNA Painter profile backup per sibling, to view and correct the painting
there; read back with `--dnapainter`, only the segments you placed count as
claims, not the phased blocks.

`--map FILE_OR_DIR` gives the genetic map that turns positions into cM
for the model: a HapMap II GRCh37 file or folder of per-chromosome files
(genetic_map_HapMapII_GRCh37.tar.gz from NCBI's HapMap FTP,
hapmap/recombination/2011-01_phaseII_B37, the map MyHeritage's cM follow),
a Bherer et al. map or a PLINK `.map`. Without it, 1 cM per Mb, which
places crossovers more coarsely and underestimates how many to expect.

`--holdout` judges each relative against the painting the others give
(one pass per relative, so slow with many): a relative the others
contradict is misplaced in the tree, or marks where the phasing is wrong.
`--gedmatch A,B,IBD,FIR` compares the decoded pair A–B with GEDmatch's
one-to-one comparison, saved as HTML twice: the default and the
fully-identical-only one.

## OPTIONS

`KIT` — a raw DNA file (FTDNA, MyHeritage, 23andMe, AncestryDNA; plain or
gzipped). Exactly three siblings.

`--mother KIT` — the siblings' mother's raw file (optional; it sharpens
the decoding and says which side is hers).

`--names A,B,C` — the siblings' names in the outputs (default: the file
names up to the first dot).

`--segments CSV`, `--relatives CSV` — shared segments and matches of known
lineage (vphase-files(5)); together they become claims.

`--dnapainter NAME=FILE` — a sibling's DNA Painter profile backup; groups
whose names start with a lineage code ("MF …") become claims. Repeatable.

`--out DIR` — where `run` and `demo` write (`vphase-out`, `vphase-demo`);
for `segments` and `relatives`, the CSV.

`--seed N` — which synthetic family.

## FILES

Written by `run` into `--out`: `report.html` (one page, no network
requests), `grandparent_segments.csv`, `painting.png`, `crossovers.csv`,
`copy_labels.csv`, `claims.csv`, `verdicts.csv`, `dnapainter_<name>.txt`
per sibling, with `--segments` also `placed_segments.csv` and
`matches.csv`, with `--holdout` `holdout.csv`, and a `README.txt` listing
them. `demo` also writes the
synthetic family to `DIR/family/`, with `truth.csv` and
`truth_matches.csv`.

## EXAMPLES

    python3 -m sg.vphase demo
    python3 -m sg.vphase segments anna=anna_Chromosome_Browser_Results.csv \
        bo=bo_Chromosome_Browser_Results.csv mum=mum_Chromosome_Browser_Results.csv
    python3 -m sg.vphase relatives --gedcom tree.ged --proband @I1@ --links links.csv
    python3 -m sg.vphase check anna.csv.gz bo.csv.gz cia.csv.gz --mother mum.csv.gz
    python3 -m sg.vphase run anna.csv.gz bo.csv.gz cia.csv.gz --mother mum.csv.gz \
        --segments segments.csv --relatives relatives.csv --out phased/

## CAVEATS

X is not modelled. Without `--map` positions use a flat 1 cM per Mb; on
one real family the HapMap map moved half the crossovers, by a median of
40 kb, and none appeared or vanished. Without the mother's kit the demo
drops from 97.5% to 89% right (sides chosen by few claims, side swaps
inside a chromosome unseen, close crossovers merged); on the real family
the painting agrees with the one made with her on 89%, and held-out
relatives agree with the others as often as with her (88%, 87%).
The
synthetic families are easier than real data (no genotyping errors or
linkage disequilibrium): the demo shows the method working, not how well
it does on real chips. On one real family (FTDNA kits) GEDmatch's
one-to-one comparisons agree with the decoded sibling pairs on 93% of the
genome, and 78 tree-linked relatives, each held out, agree with the others'
painting on 87% of their SNPs (95% for relatives at grandparent depth;
the ones that disagree are mostly deep name-joined links).

## SEE ALSO

vphase-files(5); docs/genetics.md, "Phasing".
