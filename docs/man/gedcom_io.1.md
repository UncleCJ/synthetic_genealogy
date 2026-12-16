# GEDCOM_IO(1)

## NAME

sg gedcom_io — read the tree and address people from the donors' point of view

## SYNOPSIS

    sg gedcom_io [summary]
    sg gedcom_io find REGEX
    sg gedcom_io lineage REF
    sg gedcom_io descendants REF [DEPTH]
    sg gedcom_io rel REF REF
    sg gedcom_io matches

## DESCRIPTION

Reads the GEDCOM 5.5.1 tree named by `family.toml` (`[gedcom] file`, as
exported by Gramps or MyHeritage) into a pedigree graph. A person's
lineage code is the path from the proband up to them ("FM" is the
father's mother); only biological links are followed, adoptive and foster
links are kept and flagged. REF is an xref (`@I0042@`) or a FACT value.

- `summary` (the default): people, families, non-biological child links
  and the unlinked people left out.
- `find REGEX`: people whose name matches, with their lineage codes and
  Ahnentafel numbers from the proband.
- `lineage REF`: one person's lineage codes.
- `descendants REF [DEPTH]`: the descendants, indented by generation
  (DEPTH 6 by default).
- `rel REF REF`: the closest shared ancestors, as lineage codes from the
  first, with the generations above the second.
- `matches`: tree people named like placed DNA matches, with whether the
  tree side agrees with the placement.

## FILES

Reads the GEDCOM and `[gedcom]` settings named by `family.toml`; `matches`
also reads `placed_matches.csv` from the output folder.

## EXAMPLES

    $ sg gedcom_io rel @I0001@ @I0042@
    Erik Example (1830–1900): FMFF from @I0001@, 4 generations above @I0042@
    Anna Example (1832–1895): FMFM from @I0001@, 4 generations above @I0042@

A third cousin through the father's mother's father's parents.

## SEE ALSO

pipeline(1), `docs/concepts.md` ("Paths, not people"), `docs/data.md`
