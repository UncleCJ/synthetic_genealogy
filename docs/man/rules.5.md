# RULES(5)

## NAME

rules/*.toml — rule packs: knowledge about sources, kept as data

## SYNOPSIS

    rules/*.toml          the packs shipped with the code (public)
    <data>/rules/*.toml   the family's own, used after them (private)

## DESCRIPTION

Code holds mechanisms; a rule pack holds what is known about a source, so
that a new header spelling is a line in a file, not a change to the code.
One kind exists, `format`: how a file is recognised, and which of its
columns is which. The readers (`ftdna_io`, `myheritage_io`) take their
columns from it.

    [pack]
    id = "formats-example"           # a later layer's pack with this id replaces it
    kind = "format"
    version = 1
    requires = ">= week/2026-W52"    # the oldest release whose loader reads it

    [[rule]]
    id = "example-segments"          # what readers ask for; unique across packs
    data_kind = "segment list"       # tree, segment list, match list, shared matches,
                                     # raw kit, cluster export, source citations, archive page
    platform = "Example DNA"         # optional
    required = ["chrom", "start", "end", "cM"]
    examples = [{ headers = ["Chr", "Start", "End", "cM"] }]
    counterexamples = []             # optional: files that must not be this format

    [rule.columns]                   # field = the headers it goes by
    chrom = ["Chr", "Kromosom"]
    start = ["Start", "Startplats"]
    end = ["End"]
    cM = ["cM", "Centimorgan"]

A table rule gives `columns` and `required`. A text rule gives `lines`
instead: patterns (Python regular expressions) that must each match one
of the file's first 40 lines, as a GEDCOM's head:

    lines = ['^0 HEAD\b', '^1 (SOUR|GEDC|CHAR)\b']
    examples = [{ lines = ["0 HEAD", "1 SOUR Example", "1 CHAR UTF-8"] }]

Headers are compared folded: case, a byte order mark and extra
whitespace don't count. Headers the column map doesn't know are kept as
they are. A header may belong to one field only.

## IDENTIFYING A FILE

A file is a format when every required field is found among its headers
(or every pattern among its lines), and its share of headers the format
knows is higher than any other format's that also fits. Two formats with
the same share: neither.

## LAYERS AND THE SELF-TEST

The shipped packs load first, then the family's own, each folder in file
name order. A pack with the id of one already loaded replaces it whole:
to add a spelling to a shipped format, copy its pack into `<data>/rules/`,
raise `version`, and add the header.

A pack is used only if, with it added, every example of every pack in use
is still identified as its own rule, and no counterexample is. A pack that
fails that, breaks the schema (an unknown key, a wrong type, a required
field without a column), reuses another pack's rule id or requires a
newer release is refused with the reason, as a warning from every step
that reads it; the packs before it stay in use. Examples are headers or
lines only, never rows of data, so a pack holds nothing private.

## FILES

`rules/formats-ftdna.toml`, `rules/formats-myheritage.toml`,
`rules/formats-gedcom.toml`: the formats read today.

`output/BUILD.json`, `rules`: the packs in use and those refused
(pipeline(1)).

## SEE ALSO

pipeline(1), backup(1) (backs up `<data>/rules/`);
`sg/common/rules.py`; docs/design/distribution.md, section 6.
