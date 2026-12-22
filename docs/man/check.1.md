# check(1)

## NAME

sg check — the unlock map: what a family's files let it see, and the next file worth getting

## SYNOPSIS

    sg check
    sg check DATA_DIR

## DESCRIPTION

Without *DATA_DIR* it looks at the configured family (`family.toml`, or
`FAMILY_CONFIG`); with it, at that data folder, which need not have a
`family.toml` yet. It changes nothing, and prints:

1. **What the folder holds**, of the four kinds of data a pipeline step
   can need: a family tree (`[gedcom]`), segment lists
   (`[segment_exports]`), raw DNA kits (`[raw_kits]`) and shared matches
   (`[icw]`). Each is one of:
   - the files named in `family.toml` or `notes/accessions.toml`, all there;
   - **received:** in `input/`, but not named there; what intake(1)
     would draft;
   - **not found:** named there, but a file is missing. The steps that
     read it would fail, so it does not count as held;
   - none.
2. **With what you have, you can see:** the views, then the pipeline
   steps behind them, each with how it stands (below).
3. **Not yet:** the other views and steps, by what they take.
4. **What to do:** put back a missing file, wire up what is received,
   then **the next file worth getting:** the kind of data that by itself
   would add the most views, then the most steps. The other kinds
   follow in the same order; one that adds nothing by itself is left out.

What a step needs is the pipeline's own list (`NEEDS` in
`sg/pipeline.py`), which also decides what a run skips. Steps that need
none of the four run for every family and are not shown. The map says
that a step applies, not how much it finds: placement without raw kits
reads an empty painting (pipeline(1)).

How a step stands comes from the last build's record,
`output/BUILD.json`:

- `built`: it ran, or was skipped since its inputs are unchanged;
- `warned`, `failed`: as in pipeline(1), the message printed below;
- `not built yet`: there is no build, or the last one skipped the step
  for lack of something;
- `not in last build`: the last run did not take the step (`--only`, a
  start further on, or a stop at a failure);
- `once wired`: it needs a file that is received but not named yet.

Intake reads all of `input/` when one of the four kinds is missing, which
takes some seconds for a large folder. Files it does not recognise are
counted. It has no format for raw kits or shared matches, so
those show as none until `family.toml` or the register names them.

## FILES

`family.toml`, *DATA_DIR*`/notes/accessions.toml`, *DATA_DIR*`/input/`,
*DATA_DIR*`/rules/`, *DATA_DIR*`/output/BUILD.json` (all read only).

## ENVIRONMENT

`FAMILY_CONFIG` — another family's `family.toml`, when no *DATA_DIR* is given.

## EXAMPLES

A family with only a tree:

    $ sg check ../Data/Example
    …
    Not yet:

      with a segment list: Genome (steps placement, …, genome)
      with raw DNA kits: steps phasing, consistency, placement2, gedmatch
      with a segment list and shared matches: step icw

    The next file worth getting: a segment list.

`tests/test_check.py` builds an empty, a partial and a full synthetic
family.

## SEE ALSO

intake(1), pipeline(1), `docs/myheritage-download.md`,
docs/design/distribution.md (section 4).
