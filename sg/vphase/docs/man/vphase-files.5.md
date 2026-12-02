# VPHASE-FILES(5)

## NAME

vphase-files — the tables the three-sibling phasing reads and returns

## DESCRIPTION

The phasing (`sg/vphase`) reads raw genotype files and, to name the
grandparents, two plain tables: who matches whom where (segments), and how
some matches are related (relatives). Any tool can write them; the readers
in `sg/vphase` (`dnapainter.claims` for DNA Painter backups, whose groups
named with a lineage code become claims directly) are only conveniences.
`anchors.from_relatives(segments, relatives, sibs, parent)` turns the two
tables into claims.
Positions are GRCh37 base pairs; chromosomes are `1`…`22` (X is not
modelled).

Sibling keys are short names chosen by the user ("anna", "bo", "cia"); they
name the siblings in every table, in the order given to `model.run()`.

### Raw genotype files

One per sibling, and optionally one for a parent (the mother), plain or
gzipped, read by `model.load_raw()`. Validated: FTDNA Family Finder
(`RSID,CHROMOSOME,POSITION,RESULT`, build 37). From documentation only:
MyHeritage, 23andMe, AncestryDNA. Only SNPs all files share are used.

### segments.csv

One row per shared segment, as the vendors' chromosome browsers list them.

| column | meaning |
|---|---|
| `subject` | the tester: a sibling key, or the parent's key |
| `match` | the match, one name per person throughout all tables |
| `chrom`, `start`, `end` | the segment |
| `cM` | its length; segments under 10 cM are not used as a reference |

### relatives.csv

Matches of known relationship, one row each.

| column | meaning |
|---|---|
| `match` | as in segments.csv |
| `lineage` | the path from the siblings up to the ancestor (couple) the match descends from, one letter per generation: `F` father, `M` mother. `MF` is the mother's father; for a couple, their child on the siblings' line (a maternal first cousin through the mother's parents: `M`, which names no grandparent and is not used) |
| `weight` | optional; vote weight per SNP, default 10 |
| `note` | optional; free text, carried into the claims as evidence |

Only lineages of two letters or more name a grandparent.

### links.csv

For `vphase relatives`: `match` (as in segments.csv) and `person`, the
matched person's id in the GEDCOM tree (`@I12@` or `I12`).

### Vendor files

`readers.read_segments()` reads FTDNA chromosome-browser exports
(`Match Name`, `Chromosome`, `Start Location`, `End Location`,
`Centimorgans`, `Matching SNPs`) and MyHeritage shared-segment CSVs
(English or Swedish column names); `readers.one_to_one()` a saved GEDmatch
one-to-one page. Names are kept as written, spacing collapsed and titles
("Mr. ") dropped.

### Claims

What anchors are turned into, and what `labels.label()` reads; one row per
statement "this sibling's DNA here came down this lineage".

| column | meaning |
|---|---|
| `assertion_id` | unique; prefix says the source (`relative:`, `dnapainter:`…) |
| `kind` | `lineage` (others are ignored) |
| `subject`, `chrom`, `start`, `end` | the sibling and the stretch |
| `match`, `lineage`, `weight` | the relative behind it |
| `rule` | `child shares it`, or `child lacks it`: the sibling lacks a segment the parent (or another sibling) shares with the relative, so it carries the other grandparent there. The parent's segments judge relatives on her side (lineage starting `M`) where she has any with them; otherwise the siblings judge each other, and only siblings with some segment with the relative are judged |

### What the phasing returns

`model.run()` returns, per chromosome, the decoded path and from it:
`pairwise` (FIR/HIR/NIR per sibling pair and SNP), `crossovers`
(`after_bp`, `before_bp`, `sibling`, `side` A/B) and `painting` (per sibling
and side, which of the two grandparents, 0/1, still anonymous).

`labels.label()` names them and returns three tables:

- the painting per SNP: `chrom`, `pos`, `sibling`, `parent` (F/M),
  `grandparent` (`FF`, `FM`, `MF`, `MM`, or empty where no claim reaches);
- verdicts, one per claim: the claim's columns plus `verdict` (`agrees`,
  `dissents`, `no_other_evidence`, `too_few_snps`), `phasing_says`,
  `support` (share of the other claims' votes) and `note`
  (`spans_crossover`). Each claim is judged by the others only;
- side checks per chromosome: with the mother's kit `informative` SNPs
  and `mother_agreement`, without it `side_from_claims` (the share of the
  claims' vote the chosen side won); `side_swaps`.

`labels.to_segments()` collapses the painting into `subject`, `chrom`,
`start`, `end`, `parent`, `lineage`, `snps`; `labels.copy_label_runs()`
gives the raw copy labels (0/1 per parent) before any claim names them.

### Sorted matches

`place.segments()` (placed_segments.csv): the siblings' rows of
segments.csv plus `side` (F, M or empty), `side_reason`, `grandparent`
(FF…MM, `mixed` where no grandparent covers 80% of it, or empty) and
`purity` (the share on that grandparent). `place.matches()` (matches.csv):
per match `cM` in all, cM on each of `FF` `FM` `MF` `MM`, `unsorted`,
`grandparent` (holding 80% of the sorted cM, else empty) and `siblings`.

### DNA Painter backups

`dnapainter.backup()` writes one profile per sibling: groups "FF phased
copy"… (pale) for the painting and "FF matches"… for sorted segments.
`dnapainter.claims()` reads any backup: groups whose names start with a
lineage code give claims (`kind` lineage); groups ending "phased copy" give
`kind` phased, which no phasing counts as evidence.

### holdout.csv

`validate.holdout()`: per relative `match`, its own `lineage`, its
`claims`, `snps_named` (SNPs inside its claims that the other relatives'
painting names) and `agrees` (the share of those on its grandparent).

## SEE ALSO

docs/genetics.md, "Phasing" (how the model works).
