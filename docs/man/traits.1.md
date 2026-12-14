# TRAITS(1)

## NAME

sg traits — trait painting: which grandparent passed each trait allele down

## SYNOPSIS

    sg traits
    sg traits --table my_traits.tsv

## DESCRIPTION

For each SNP in the trait table, reads the genotypes of the siblings' and
the mother's raw kits (`[raw_kits]` in family.toml) and the phasing's
`phasing_grandparent_segments.csv` (run `sg pipeline` or
`sg.genetics.phasing_labels` first). It then works out the allele on each
grandparent's copy (FF, FM, MF, MM): every assignment that fits all the
genotypes and the painting is kept, and an allele is reported where they all
agree. A grandparent whose copy no sibling carries at that SNP is "not
known".

Writes, worded for readers new to genetics and with every value kept:

- `output/traits.csv`: per trait SNP, the trait, gene, SNP, chromosome,
  position and counted variant; per person their letters, copies of the
  variant (0, 1, 2) and what that suggests (the table's `if_0`/`if_1`/
  `if_2`); per grandparent (farfar, farmor, morfar, mormor, with the names
  from `[grandparents]` in family.toml) the letter passed down, or "not
  known"; a note and how sure the table is.
- `output/traits.md`: the same as a page, one section per SNP, for the
  family to read.

Notes: not measured by these tests; read on the other strand and turned;
strand can't be told (A/T or C/G SNPs, taken as read); letters differ from
the table (not used); letters and grandparent map disagree (not used).
Private: both stay in the data folder.

**--table** another trait table, same columns as the default.

## FILES

`sg/genetics/traits.tsv`: the trait table (rsid, gene, trait, effect and
other allele on the GRCh37 forward strand, effect, plain readings by copy
count `if_0`/`if_1`/`if_2`, checked, source). Visible traits only, no
medical variants. `checked`: `yes`, alleles and direction confirmed in
Ensembl's GRCh37 data; `alleles`, alleles only. The readings are unchecked
summaries.

HIrisPlex-S (eye, hair and skin colour from 41 SNPs) is not included: its
model coefficients are unpublished and the webtool is all rights reserved.

## SEE ALSO

vphase(1), vphase-files(5), `docs/genetics.md`
