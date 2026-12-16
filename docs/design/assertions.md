# Assertions: retraction, accessions, epistemic kinds

Designs for how assertions are retracted, compared between accessions and
judged, moved here from decisions.md, with roadmap section 12's
provisional Wikibase mapping. The decision they rest on (assertions with
provenance, never edits) is in [decisions.md](../decisions.md).

## Retraction per assertion

Retraction is per assertion, never a cascade (proposed 2026-11-12, not
code yet). A new accession retracts each assertion of the last one it no
longer makes, a person's citations each on their own; a person gone
from the tree is often merged, and the identity module joins the ids.
Entities in the world (archives, volumes) are not retracted, only left
uncited. Rebuilt state follows by rebuilding. Queries read live
assertions by default (live: not retracted), without joins to check
their subject is live; retracted ones stay readable for history. Hand-kept assertions naming
a retracted subject are listed for review. Deletion is only erasure on
withdrawn consent ([concepts.md](../concepts.md), principle 7).

## Accessions compared by meaning

A new accession is compared with the last by meaning (proposed
2026-11-12, not code yet): assertions keyed by canonical content, never
by position or internal ids, so tidied text or a new order with the same
reading changes nothing. Order counts only where GEDCOM gives it meaning
(children's birth order, a person's families, the first name).

## Epistemic kind

Each assertion also has an **epistemic kind**, a different axis from the
kind of state: *asserted* (from a source or a person), *derived*
(calculated without judgement: an age at marriage, an expected cM) or
*inferred* (a judgement: a copy-model belief, "these two records are one
man"). Proposed (2026-11-12), not code yet: rebuilt output never re-enters
as evidence for itself; derived values carry their inputs and are
recalculated; inferred ones carry their method (module, version,
parameters), so an improved model supersedes its old beliefs while history
keeps them. The copy model's beliefs, which placement then reads, are a
view judged leave-one-out, not evidence. Two further intentions: *valid
time* and *recorded time* apart, to ask what the model believed on a past
date; and a small versioned schema per assertion type (a predicate
registry), checked against today's record before anything is added.

## A provisional Wikibase mapping

A provisional Wikibase mapping (2026-11-12; a separate Wikibase thread's
conclusions, when written up, take precedence): entity → item; assertion
type → property, whose datatype is the value schema (so the property list
is the predicate registry); assertion → statement; provenance → references;
weight and rivals → ranks and qualifiers; valid time → start, end or point
in time; recorded time → revision history; an empty parent slot → father or
mother with "unknown value"; derived values → computed at query time;
gazetteer → links to Wikidata. Bulk genetic data would stay typed rows
outside Wikibase, with statements only about it (placements, identities,
hypotheses). Crack to check first: how the assertion's interval and
independence group map (qualifiers, a reference property?).
