# Concepts

The ideas the code is built on and the words for them, in brief. Read on
demand: every term in full, and the retired ones, in
[glossary.md](glossary.md); the decisions taken along the way in
[decisions.md](decisions.md). How the genetics and the records work:
[genetics.md](genetics.md), [records.md](records.md); the code:
[architecture.md](architecture.md); what comes next: [roadmap.md](roadmap.md).
How we work in general: the
[ground rules](https://github.com/UncleCJ/dotfiles/blob/main/home/dot_config/agents/ground-rules.md).

The tools share a small set of concepts (segment, person, match, lineage
path, assertion); the coherence comes from these, not from modules calling
each other. Change a concept deliberately, and everywhere at once.

## Principles

### 1. Three kinds of state

| Kind | Examples | Edited? | Kept where |
| --- | --- | --- | --- |
| **Received** | vendor segment and match lists, GEDCOM, raw genotypes, AutoCluster runs, DNA Painter backups | never | `data/input/`, and the private cloud archive |
| **Kept by hand** | `family.toml`, errata, place map, research entries, store edits (`tree_edits.json`, `tree_notes.md`) | by a person (or a session for them) | `data/notes/`, `data/store/`, `family.toml`; backed up privately |
| **Rebuilt** | placements, paintings, reports, views, logs, `tree.sqlite`, caches | only by code | `data/output/`, `data/cache/`, `data/store/tree.sqlite`; not backed up |

Master data is never edited: a wrong date in the tree gets an erratum
beside it, keyed to survive the next accession, and each run reports every
correction as applied, retired, in conflict or orphaned. Folders:
[data.md](data.md); backups: [privacy-workflow.md](privacy-workflow.md).

### 2. Assertions with provenance

Each statement records what was claimed, by whom, from which source, with
what confidence and when. The tree, paintings and placements are views
derived from them and recomputed when they change; a contested assertion
keeps its rivals beside it, and evaluation is left to separate layers
(after the Underlay: README, Related tools). The genetic assertions share one
record (`assertions.py`); errata, store edits and research entries still
have their own formats. Epistemic kinds (asserted, derived, inferred):
[decisions.md](decisions.md#epistemic-kind).

### 3. Every domain checks the others

DNA, trees, records, places, names and history are each partial; resolved
against one another, a domain added checks all the others: a wrong tree
link puts a segment on the wrong grandparent, a misread farm shows as a
jump on the map. Today they meet through tree links, places and volume
citations. The source is
the record itself, cited by volume and page; a reading of a page, by a
person or a program, is an assertion with its method beside it.

### 4. Paths, not people

DNA travels along paths, so the code addresses paths: a lineage code (`F`,
`M`; `MFF` is the mother's father's father) or an Ahnentafel number
(father 2n, mother 2n+1). Under pedigree collapse one person holds several,
each carrying its own share. Collaterals: the ancestral couple plus a
downward path. With several donors, each has its own view of one shared
graph.

### 5. Intervals

Segments and life events are both intervals with fuzzy ends, so one
vocabulary (`intervals.py`) serves both: overlap, union, bins, bp↔cM, fuzzy
year spans; stays, record stays and gaps between volumes are runs of year
spans. Bracketing a move between volume years has its own small logic;
Allen's algebra with fuzzy ends is not code yet.

### 6. Evidence and hypotheses

A hypothesis is an explicit object that evidence supports or contradicts,
with the reasoning kept. The research log (`research_log.py`,
[schema](../research/README.md)) holds questions, hypotheses and findings
as dated entries citing computed output.

### 7. Consent and privacy

Borrowed data and living relatives need consent that can be withdrawn;
genetic data is a GDPR special category. Family-specific files live on a
private line and in a private cloud folder, never on the public line.
Public screenshots are pseudonymised (`showcase.py`). Health and forensic
use are out of scope without each person's explicit consent. Storing
consent as an assertion, so withdrawal is clean, is an intention.

## Core terms

One line each; the full entry in [glossary.md](glossary.md).

- **Proband:** a family's default frame, where lineage codes and Ahnentafel numbers start.
- **Frame:** a root person from which codes are read; each donor has one.
- **Donor:** a person whose DNA data we hold; **matches** are who it is compared with.
- **Kit:** one person's test at one vendor.
- **Custodian:** who holds a donor's data and consent, often not the donor.
- **Accession:** a received file, with its date, source and scope.
- **Segment list, match list:** a vendor export, named by its content.
- **Match entry:** what match lists say about one match, newest list winning per field.
- **Scope and panel:** what an accession looked up; a panel is a fixed set of matches looked up for every donor.
- **Meiosis, crossover, cM:** how a parent's two copies mix; 1 cM is a 1% crossover chance per meiosis.
- **End, breakpoint:** where an observed segment stops; an inferred crossover position.
- **Inheritance vector:** which grandparental copy each sibling carries, decoded by an HMM.
- **Crossover attribution:** which sibling recombined, from which bits flip.
- **Side A/B, copy 0/1:** unanchored labels until known relatives anchor them.
- **Donor parent:** sorts matches by side directly.
- **`via` node:** the deepest direct ancestor shared DNA passed through.
- **Shared copies:** a label on one sibling's copy applies to every sibling carrying it.
- **Ancestral breakpoint:** adjacent incompatible labels imply a crossover in an ancestor.
- **Residual ends:** segment ends the donor's painting does not explain.
- **Descent and lineage assertions:** about people (descends via path P); about a chromosome interval.
- **Placement:** assigning a match segment to a grandparent copy, or only a side.
- **Support:** how much agrees with a block, a link or an assertion.
- **Verdict:** an assertion judged leave-one-out: agrees, dissents or unclear.
- **Shared-match link:** two matches who both share DNA with one donor.
- **Successor:** a tree person re-entered upstream under a new id.
- **Confirmed identity:** a match joined to a tree person by hand.
- **Relation evidence:** a ladder per parent link: seen, conflict, machine, cited, tree.
- **Review queue, judgement:** claims checked by eye, kept as a labelled set; not a verdict.
- **Verified path:** a confirmed identity plus the line below a tree person.
- **Match identity:** the cross-donor key (MyHeritage ids; FTDNA names only).
- **Identical twins:** one genome, two persons.
- **Parent slots:** two per person, filled or not; evidence can outline an unnamed ancestor.
- **Union, sibling kind:** a GEDCOM family; full, half, at least half or step, derived.
- **Pile-up flag:** the top 5% of 1 Mb bins by match coverage.
- **Triage by information value:** ask about the matches whose answer changes the model most.
- **Other tree, keeper:** another's tree holding some of ours; a pointer, not evidence.
- **Stay:** one person at one place for a period.
- **Life path:** a person's dated points in year order.
- **Step, step label:** a move on a life path; what the family says about it.
- **Loose end:** a life path stopping with no death recorded; a lead.
- **Volume, reference code, span, coverage:** an archive volume, its archive, its years, its congregations.
- **Congregation (församling):** the unit church books were kept by, dated.
- **Jordnatur:** a farm's tenure, a dated attribute, not part of its name.
- **Focus, lens, page, overlay:** what views show and how ([lenses.md](lenses.md)).
- **Selection, mark:** a focus picked by rule; the same rule drawn as a highlight.
- **Context link, plain link:** a link carrying the focus along, or dropping it.
- **Commons:** the public layer of signed assertions shared between families; never DNA.
- **Shared store:** the folder outside any family for reference and licensed data.
- **Audience:** who a build of the views is for (me, contributor, public), each with its rules.
- **Erratum:** a correction beside the master data, keyed to survive accessions.
