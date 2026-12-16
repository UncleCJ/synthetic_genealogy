# Geography of matches

A design for joining DNA to places through lineage paths' footprints,
linked from its roadmap items. Moved from the roadmap, findings included.

Next to explore. Joining DNA to places directly: every lineage path
has a **footprint** (the dated places of the ancestors on and above it,
from stays, events and volume citations), so any DNA assertion that names a
path inherits one: a placed match, a cluster, a prospect whose tree-linked
shared matches carry deep codes, a stretch of a copy. "Side F, branch FMFF"
becomes "these three parishes, about 1780–1820, and these volumes to open".
A shared ancestor can sit at or above the node a shared match points to, so
a footprint includes the ancestors above.

Three questions it should answer:

- **Where to look** (match or cluster → parishes): weight each path its
  evidence supports by shared-match support, one match counting once; take
  a time window from the expected generation depth (cM → relationship →
  birth decades); rank parishes, and farms where precise, within it; end in
  the volumes `volumes.py` and `residences.py` say cover them.
- **What points here** (parish → DNA): its ancestors, their lineage paths
  and copies, and the matches and clusters pointing there; places with many
  matches but few cited volumes show where knowledge is thin.
- **Consistency:** a match whose segments say one branch while its shared
  matches point to another branch's parishes is worth opening; cross-side
  shared-match links should sit where two branches' footprints overlap
  (pedigree collapse, local endogamy), or they point at misplacements.

First experiments, a throwaway script over the store (2026-11-12, findings
in the research log): branch footprints differ strongly (Jensen–Shannon
distance near 1 between most great-grandparents), so geography can
discriminate. Parishes ranked from tree-linked shared matches alone hit
the hidden match's ancestral parishes in the top 3 for 71% when no shared
match sits on the same path, against 30% for all ancestors without DNA;
but only 20 matches could be tested, the hit was lenient (any parish of
the couple), and grandparent-level placement ranked nearly as well.
Cross-side links showed no footprint overlap. Before a pipeline step: a
stricter test (one parish, paths of 4+ letters, against the grandparent
ranking, scored by a distance between place distributions such as
Wasserstein) and more than 20 testable matches in the shared-match graph.
Footprint factorisation (NMF over matches) is worth a one-day look only;
reading its components as ancestors is not earned.

Built properly it needs: geographic assertions as assertions (a hand-kept
one, such as a match's own ancestral parish, is weak evidence for placement in turn), footprints as place × fuzzy time
intervals, footprints computed from the store, full-depth lineage paths,
and views (a matches layer in the geography view, a parish-hints column in
prospects, links from `match_view`).

Caveats: parishes as the unit, farms only where precise, at the event's
date (roadmap: places); little resolution if every branch lived in the same few
parishes (experiment 1 says when); soft time windows; matches' own trees
are mostly unavailable. Match-level maps stay private, since matches are
living people.
