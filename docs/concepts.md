# Concepts

Every term in full: [glossary.md](glossary.md); the map of docs: [README](../README.md#documentation).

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
[design/assertions.md](design/assertions.md#epistemic-kind).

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
each carrying its own share. A collateral, a person off the direct line, is
addressed by the ancestral couple plus a downward path. With several donors,
each has its own view of one shared graph.

### 5. Intervals

Segments and life events are both intervals with fuzzy ends, so one
vocabulary (`intervals.py`) serves both: overlap, union, bins, bp↔cM, fuzzy
year spans; stays, record stays and gaps between volumes are runs of year
spans. Bracketing a move between volume years has its own small logic.

### 6. Evidence and hypotheses

A hypothesis is an explicit object that evidence supports or contradicts,
with the reasoning kept. The research log (`research_log.py`,
[schema](../research/README.md)) holds questions, hypotheses and findings
as dated entries citing computed output.

### 7. Consent, privacy and terms

Borrowed data and living relatives need consent that can be withdrawn;
genetic data is a GDPR special category. Family-specific files live on a
private line and in a private cloud folder, never on the public line.
Public screenshots are pseudonymised (`showcase.py`). Health and forensic
use are out of scope without each person's explicit consent. What we
fetch, keep and publish from whom: [source-terms.md](source-terms.md).

## Core terms

One line each; the full entry in [glossary.md](glossary.md).

- **Proband:** a family's default frame, where lineage codes and Ahnentafel numbers start.
- **Frame:** a root person from which codes are read; each donor has one.
- **Donor:** a person whose DNA data we hold, in one **kit** per vendor's test; **matches** are who it is compared with.
- **Custodian:** who holds a donor's data and consent, often not the donor.
- **Accession:** a received file, with its date, source and scope.
- **Segment list, match list:** a vendor export, named by its content.
- **Meiosis, crossover, cM:** how a parent's two copies mix; 1 cM is a 1% crossover chance per meiosis.
- **Descent and lineage assertions:** about people (descends via path P); about a chromosome interval.
- **Placement:** assigning a match segment to a grandparent copy, or only a side.
- **Verdict:** an assertion judged leave-one-out: agrees, dissents or unclear.
- **Confirmed identity:** a match joined to a tree person by hand.
- **Parent slots:** two per person, filled or not; evidence can outline an unnamed ancestor.
- **Kinship class:** blood (**ancestor**, the direct line; **relative**) or not (**spouse of relative**, **connected**, **unlinked**).
- **Life path:** a person's dated points in year order.
- **Volume, reference code, span, coverage:** an archive volume, its archive, its years, its congregations.
- **Focus, lens, page, overlay:** what views show and how ([views.md](views.md)).
- **Commons:** the public layer of signed assertions shared between families; never DNA.
- **Shared store:** the folder outside any family for reference and licensed data.
- **Audience:** who a build of the views is for (me, contributor, public), each with its rules.
- **Erratum:** a correction beside the master data, keyed to survive accessions.
