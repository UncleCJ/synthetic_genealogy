# Decisions

What was chosen and why, dated; read an area's entries before changing it.
A reversed decision gets a new entry, and the old one "superseded by …".

## Genetics

- **HMM phasing** (2026-11-08). A probabilistic HMM, not rule-based visual
  phasing. Why: it weighs near-coincident crossovers instead of failing.
- **Sides stay A/B** (2026-11-08) until known relatives anchor them.
- **Anchoring** (2026-11-08). Grandparent labels are anchored by
  documented relatives and tree links, weighted votes judged leave-one-out;
  DNA Painter paintings are a held-out check unless `[phasing] anchors`
  lists them. Why: a check must not also be an input.
- **A stretch group carries abutment as well as membership** (2026-12-30).
  Who shares a stretch is a weight per member, with no partition and no
  cut-off; who abuts at its spots is kept beside it, because a weight has
  a magnitude and no sign and would lose "these two are on different
  ancestors here". Why: abutment is the signal `edges` is built on and
  `EDGE_FLIP` already puts odds on, and on the simulator it is right far
  more often than membership is. Membership itself has two cases, an end
  at a spot or not: the design's four were not separable against the
  simulator's truth, and the count of ends at spots is kept as a fact
  beside the weight rather than as a second weight. The one-way reading of an end cluster
  moved to `grandparent_copies` with the rest of the end reasoning, so the
  `edges` view and the groups ask one question once.
- **An ancestor's page groups the largest thirty matches** (2026-12-30).
  Every match placed under a grandparent is thousands of people, and a
  stretch carrying hundreds says where the donors have coverage, not who
  shares that ancestor; so the footprint is grouped over a set, `--top`
  (ancestor_view(1)). Thirty because the shape settles before it: from
  about twenty matches up, a wider cut adds members to the stretches
  already there and no new boundaries, so the boundaries are the closest
  kin's and the rest of the list fills them in. A narrower cut is a
  reading, not a loss. The ceiling such a page reads the union against
  counts positions, not shares of DNA: a grandchild covers about half an
  ancestor's positions, a child all of them, which the blocks confirm by
  summing to two genomes per donor across the four codes.
- **Placement** (2026-11-10). A segment's grandparent comes from the
  donor's copy model (placed when at least 0.9 sure), the painting kept
  beside it as the check; the side from the mother's list, else from which
  phased siblings share it, else from relatives at a known path. Absence
  counts only for close relatives with a full list or inside a complete
  panel. Why: distant relatives' absence is ordinary.
- **7 cM** (2026-11-08). Inference uses autosomal segments of at least
  7 cM; the loader keeps everything, flagged.
- **Match-space clustering is exploratory** (2026-11-08), run only after
  side or copy assignment and pile-up masking. Why: unphased overlap
  mixes both parents and pile-ups dominate it.
- **The tree-side cM test drops** (2026-12-15) a name join whose shared cM
  its tree path contradicts, asked of the donor who shares most. The band
  runs from the simulated minimum to the 99th percentile (2026-12-16).
  Why: sharing too much is what the test catches; sharing less is luck,
  and a percentile floor would claim a confidence the long low tail lacks.
  Rejected joins go to `assertions_rejected.csv`; a confirmed
  `[[identity]]` is reported, never dropped.
- **Declared endogamy spares the ceiling only** (2026-12-16). Why:
  unrecorded paths add shared DNA, never remove it. Spared joins are still
  written, with `kept_because`, so the flag can be audited.
- **Endogamy discount is measured** (2026-12-16): the simulated median
  for the path over the observed total, applied to confirmed identities
  too. Why: a chosen constant would be picked by looking at the matches
  it was meant to keep.
- **Frames** (2026-12-14). Lineage codes belong to a frame, a root
  person, never to the system; a code moves between frames only through
  shared ancestors. The proband is the family's default frame; lineage
  colours are keyed to ancestors. Why: one proband broke as soon as the
  mother, and later a second cousin, became donors.
- **The couple ranking restates the branch** (2026-12-27). The four
  couples `deep_labels.rank` names are in bijection with the four
  grandparents, since `_couple` pairs the two codes sharing a prefix; held
  out against the paths we know, it ranks them as
  `match_placement.per_match` does, match by match. Only `lean`, the third
  letter, reaches past the grandparent, so that is what the ranking is
  for. Why: a view must not present a relabelled branch as knowledge
  placement did not already have. `covered` goes with it: the level-3
  blocks partition the genome, so it is near one whatever the evidence is
  worth.

## Evidence and data

- **Assertions, not edits** (2026-11-10), with provenance, never edits
  to the master data ([design/assertions.md](design/assertions.md)).
- **family.toml** (2026-11-08). Family-specific settings come from the
  private `family.toml` (format: `examples/`); code holds no names.
- **Data sources** (2026-11-08). GEDmatch, FTDNA and MyHeritage exports,
  raw data borrowed with recorded consent; MyHeritage's segments as
  captures over a panel. Why: MyHeritage crippled its bulk export.
- **Data by kind** (2026-12-14). Each kind of data has one home:
  reference and licensed data in the shared store, a family's own in its
  folder (data.md). Why: copied shelves, a genetic map in one family's.
- **Nothing private in the repository** (2026-12-14). Family data folders
  and the shared store sit beside it, backed up privately
  (privacy-workflow.md). Why: one history needed a guard on every push.
- **Jordnatur is an attribute** (2026-11-09), dated, not part of a farm's
  name; as a compound ("…Skattegård") it names a farm of its own.
- **Gazetteer parish = congregation** (2026-11-10), identified by its
  Wikidata item for that era; archive, socken and town stay separate
  (design/congregations.md). Why: folding them lost Gränna's two.
- **Knowledge about sources in rule packs** (2026-12-16), refused whole
  when their self-test fails (rules(5)). Why: a renamed column or a new
  language should be a pack, not a release (design/distribution.md).
- **A look is a dated observation** (2026-12-26): source, scope and day,
  not repeated until stale; a death found goes upstream as an erratum
  (deaths(1)). Why: else every session sweeps the same hundreds again.
- **Record sources are opened by hand** (2026-12-26). `sg deaths` builds
  searches and records answers, fetching nothing (robots.txt, hidden
  forms, captchas). Why: the value is the bookkeeping, not the fetching.
- **Readers stay strict; intake makes readable copies** (2026-12-17),
  UTF-8 and comma-separated, in `cache/intake/` (intake(1)). Why: one
  place knows encodings, delimiters and zips; `input/` stays as received.

## Privacy and openness

- **Generic examples** (2026-11-08) only, in every public document.
- **Taint** (2026-12-14). Names and kit ids from a family's data are kept
  out of everything committed by a check (`sg taint`), not by care alone.
- **Open by default** (2026-12-14). Whatever the public build's rules let
  through is meant to be public, people included. The rules: site(1).
- **Research notes in the public build** (2026-12-14), each judged before
  it goes in. Why: free text cannot be filtered mechanically (site(1)).
- **DNA out of the commons** (2026-12-14), and who matches whom, even
  between public trees. Why: transparency is the stance for the records
  of the dead and for methods, not for genomes. An ancestral genome
  rebuilt from descendants' kits stays private until decided otherwise.

## Views

- **Static views** (2026-11-13). Pages carry their own data, gzipped;
  `serve.py` is a static server with conveniences, not a backend. A
  shared data file, backend or melded page is its own decision (data.md).
- **One build per audience** (2026-12-14): the maintainer, a contributor,
  the public, differing by what the build lets in (licence, living, DNA;
  site(1)). Why: no backend, and the rules are filters, not scrubbing.
- **Visual vocabulary** (2026-11-13). One grammar of time, spans and
  certainty for every page (views.md). Trees run older-first: down with
  equal boxes where the focus is walked, right with halving boxes for an
  overview past four generations (2026-12-21); an overlay draws the same
  on both, or it is a lens.
- **Language** (2026-12-25). Swedish or English, the first of the two in
  the computer's or browser's list; the choice made is kept (views.md).
  The page's English text is the key, not a name as in start.toml. Why:
  scripts stay readable, and a missing translation shows English. Chosen
  in the browser, not at the build: pages are read on other computers.

## Ways of working

- **Ways of working** (2026-12-15, working.md). A common core plus the
  session's kind of work; the Wednesday close is a session CJ starts;
  the changelog goes by week from `Changelog:` trailers; jj is dropped
  for git worktrees. Why: each agent carried the whole checklist and
  followed it unevenly. Kill test: the close not run on three of the
  first six Wednesdays, or the gnome not asked for in a month.
