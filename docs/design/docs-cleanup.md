# Docs cleanup

Agreed 2026-12-15 by CJ and Claude; brought into the repo 2026-12-16, after
the history rewrite, with what had landed by then taken out. Its roadmap
item is under section 1, "Ways of working". Read the whole of it, and
[working.md](../working.md), before starting. Ask CJ the open questions
(end) before the commits that need them. The last commit of the cleanup
deletes this file, once everything in it is done or moved to the roadmap.

## Why

Every session adds docs (a changelog entry, roadmap, glossary and decisions
deltas) and nothing prunes. Symptoms:

- **Status in many places.** The congregation split (Gränna) is "not
  implemented" in four: the decisions.md entry, the records.md banner,
  roadmap §7, roadmap §1 (refactoring: "one parish rule … section 7").
  Status words also sit in the glossary, concepts, lenses and man pages.
  Stale already: `hooks/pre-push` still guards `PRIVATE:` commits, retired
  in decisions.md on 2026-12-14.
- **Docs describing what doesn't exist.** records.md opens with a long
  design for unbuilt work, has a "Not built yet" paragraph, and carries
  one-family measurements.
- **decisions.md holds five kinds of text:** decisions, proposals,
  directions (the commons), positioning, and specs (the public-build rule).
- **The roadmap is a lab notebook:** findings, tried-and-dropped runs,
  experiment results and design essays, ordered by area (§1–12), not by
  waypoint.
- **Duplication:** four doc maps (CLAUDE.md, README, concepts.md's opening,
  intro(1)); pipeline.md's hand-run tool sections repeat the man pages; the
  `volume_refs.csv` schema sits in records.md; views are described in
  records.md, lenses.md and architecture.md.
- **The changelog is a second, hand-edited history:** a day's entry up to
  120 lines, later "MM-DD:" notes added to old entries.

## Decisions taken (2026-12-15)

1. **Golden path** means Spotify's sense: for each common task, one
   supported, documented way, kept smooth. The roadmap's opening section
   was misnamed; it becomes "Direction and waypoints". The old sense is
   listed as a retired term.
2. **Status has one home: the roadmap.** If an item is there, it is open.
   Other docs describe what exists. A decision says what and why, never
   whether it is built. Links run one way: roadmap item → decision or
   design.
3. **Designs for unbuilt work** go in `docs/design/NAME.md`, linked from
   their roadmap item. When built, the lasting text moves into the area's
   doc and the design file is deleted (git keeps it).
4. **Numbers from runs, tried-and-dropped, and the why** go in commit
   messages, not docs.
5. **Changelog:** per ISO week, one line per topic that landed, written
   once and never amended. The commit that lands a topic carries a
   `Changelog: one line` trailer.
6. **Workflow:** as in [working.md](../working.md) (a worktree and branch
   per topic, landing ff-only at the Wednesday close, tag `week/YYYY-Www`).
7. **Every addition answers three questions** (new tool, module, file,
   term, guard): is there already a way (golden path)? which waypoint? how
   will we know it's worth keeping (a kill test)? The weekly close reviews
   the week's additions: keep, fold or retire.
8. **History rewrite** was a separate job. It ran first (main replaced
   2026-12-16): every commit has a `Work:` trailer and those a user would
   notice a `Changelog:` one, so the changelog can be generated whole
   (commit 9).

## Already landed

- Decision 6: [working.md](../working.md) and the short form in CLAUDE.md.
- `sg commits check` and `sg commits changelog` (commits(1)), and the
  commit-msg hook: the trailer convention and the script commit 9 needed.
- jj's parts of privacy-workflow.md, architecture.md and the README.
- This file and the `docs/design/` folder (decision 3).
- Commit 1's roadmap and glossary half (golden path).

## Target shape

| Doc | Holds | Budget (lines) |
| --- | --- | --- |
| CLAUDE.md | rules and the map of docs, for agents | ≤ 70 |
| README.md | the public face; the only full doc map for people | as now |
| docs/concepts.md (always loaded) | principles, ~20 core terms | ≤ 100 |
| docs/glossary.md | definitions and retired terms; no status | as now, minus status |
| docs/decisions.md | dated entries: decision + why, ≤ 6 lines each | ≤ 120 |
| docs/roadmap.md | direction and waypoints; open items by waypoint, 1–3 lines each; parked | ≤ 300 |
| docs/design/*.md | designs for unbuilt work, deleted when built | no budget; short-lived |
| docs/records.md, genetics.md | how it works now | records ≈ 300; genetics ≤ current |
| docs/views.md (was lenses.md) | the view model and what each page shows now | ≈ 200 |
| docs/architecture.md | modules by layer | ≤ current |
| docs/pipeline.md | run order and a sample run only | ≈ 250 |
| docs/working.md | how we work | ≤ current |
| docs/man/ | every tool run by hand and every hand-kept or read file format (section 5) | — |
| CHANGELOG.md | weekly, one line per topic | ≈ 1 screen per week |

## The commits

Atomic, in this order, each with behaviour and tests unchanged. Every
commit that removes text says in its message where the text went, or that
it was dropped and why. Dropped findings stay findable with `git log -S`.
Kind of work: feature, in its own worktree and branch.

### 2. Status out of every doc but the roadmap

For each status note outside roadmap.md and docs/design/, check that a
roadmap item carries the open work (add a one-line item if not), then
delete the note. Known instances:

- records.md: the banner of "Parishes, congregations and towns"; "Not built
  yet: …" in the archive shelf; "a sketch"/"sketches" and "Unvalidated…"
  lines. Keep a caveat only when it describes a known limit of what exists,
  in one line, without a date.
- decisions.md: "not code yet", "proposed", "adopted … not implemented
  yet", "a direction, not code", "in code step by step", "code later"
  (handled fully in 7).
- glossary.md: "Not code yet", "Not built yet", "Proposed …".
- concepts.md: "Allen's algebra … is not code yet"; "… is an intention".
- lenses.md, and the man pages shelf(1), tree-edits(7), table(1), sweep(1),
  store_query(1), rows(1), residences(1), places(1), maplayers(1),
  intro(1), gazetteer(1), fetch(1). Find them with
  `grep -niE 'not (implemented|code|built) yet|not yet|proposed|adopted|sketch|unvalidated|intention|a direction|code later'`.
- Not docs, but the same kind of stale fact: `hooks/pre-push` still checks
  for `PRIVATE:` commits and carries a jj note. Drop both (with CJ's OK,
  question 5).

### 3. records.md: move out what isn't "how it works now"

- "Parishes, congregations and towns" (the design) →
  `docs/design/congregations.md`. records.md keeps a two-line note of what
  the gazetteer does today (it folds Gränna's lands- and stadsförsamling
  into one parish).
- The `volume_refs.csv` field table → `docs/man/volume_refs.5.md`, like
  errata(5); volumes(1) links to it.
- "Views" → docs/views.md (commit 5), trimmed to what each page shows. The
  UI detail (hover texts, glyphs, fold behaviour) belongs in the page's
  code and, where a person needs it, serve(1).
- Measurements ("On one family …", "on two families … fell from … to …",
  hit counts) → removed. The commit message keeps them.

### 4. pipeline.md: run order only

- Delete "Tools used by hand" and "Records: tools run by hand". Every tool
  there has a man page except `gedcom_io`: write `gedcom_io.1.md` from
  pipeline.md's text, and add it to intro(1).
- Keep "What a run on new data needs" if pipeline(1) doesn't cover it;
  otherwise merge it there.

### 5. Views in one place

- Rename lenses.md → views.md (question 4). It holds the model (focus,
  lens, page, overlay), the visual vocabulary (moved from decisions.md),
  and one short section per existing page (Family, Geography, Archives,
  Work list, Genome, match report, locus view).
- "Design on paper: the genome lens" → `docs/design/genome-lens.md`.
- Roadmap §2's design prose (focus selection, linking, …) →
  `docs/design/views.md`; §2 keeps only the open items.
- architecture.md's views section stays a list of modules, one line each,
  linking to views.md.

### 6. Doc maps and openings

- README's table is the doc map for people; CLAUDE.md's list is the one for
  agents. Update both for the new and moved files.
- concepts.md's opening paragraph becomes one line ("Every term in full:
  glossary.md; the map of docs: README").
- Each doc's opening paragraph of links shrinks to one line, or goes.
- Core terms in concepts.md: about 20, chosen by "used across two or more
  areas" (question 2). The rest stay in the glossary only.

### 7. decisions.md rewritten

Format per entry: `- **Title** (YYYY-MM-DD). Decision, in one or two
sentences. Why: …` Supersede rather than edit: a reversed decision gets a
new entry and the old one a "superseded by …" note.

Sort the current entries:

- **Decisions:** keep, rewrite to the format (HMM over rule-based phasing;
  sides stay A/B; placement; anchoring; assertions not edits; autosomal
  only; 7 cM; GRCh37 and the genetic map; family.toml; data sources;
  generic examples; static views; data by kind; nothing private in the
  repo; taint; open by default; frames; DNA out of the commons; match-space
  clustering exploratory; jordnatur; gazetteer parish = congregation; the
  tree-side rule and the cM test; ways of working).
- **Specs** → their doc, leaving a one-line decision behind: the public
  build's rule and the three audience rules → site(1) (or data.md,
  "Audiences"); research notes in the public build → site(1); data by kind
  detail → data.md; visual vocabulary → views.md; the genetic-map
  measurements → genetics.md.
- **Proposals** (retraction per assertion, accession compared by meaning,
  the "Epistemic kind" section, valid/recorded time, predicate registry) →
  `docs/design/assertions.md`, together with roadmap §12's provisional
  Wikibase mapping. The roadmap links to it from the relevant items.
- **Directions** (the commons) → `docs/design/commons.md`, or the roadmap's
  direction section if short (question 3).
- **Positioning** ("the integrating layer") → README, "What it is".

### 8. The roadmap rewritten

Needs CJ (question 1). Shape:

1. **Direction and waypoints** (as now).
2. **Now:** the current waypoint's items, ordered.
3. **Next, per later waypoint:** items, 1–3 lines each, each linking a
   design doc, decision or issue where one exists.
4. **Parked:** one line each, with why (doesn't serve a waypoint yet). The
   parked branch `claude/town-parts-wip` is listed here.

Remove findings and measurements (tried-and-dropped TrOCR variants,
citation-check rates, footprint experiment results, page-table parse
counts); the commit message keeps a short list and `git log -S` finds the
rest. Design prose goes to docs/design/ (commits 5 and 7). Area items that
serve no waypoint go to Parked, after CJ confirms.

### 9. The changelog by week

- Generate CHANGELOG.md whole from `sg commits changelog`: ISO weeks,
  newest first, one line per topic. The intro says it is never amended and
  points to `git log` for detail. Read the result: where one topic has
  several lines in a week, keep the one that says what a user can now do.
- From then on the Wednesday close appends the week from the trailers.

### 10. The two skills

`.claude/skills/close-week/SKILL.md` and `.claude/skills/tend/SKILL.md`,
each short and pointing to working.md (sections 3 and 5) rather than
repeating it.

- close-week lists the steps of the draft, what CJ decides, and what the
  session does after (`sg commits changelog` for the week's lines).
- tend reads its area from the list in working.md section 5, and works in
  a new worktree.

### 11. doclint

A small check (`sg doclint`, called from `hooks/pre-push` and CI):

- status words (the grep in commit 2) outside roadmap.md and docs/design/;
- ISO dates outside CHANGELOG.md, decisions.md, glossary.md, docs/design/
  and the roadmap;
- line budgets from the table above, kept in the script;
- relative Markdown links that don't resolve.

It lands last, so it passes on the cleaned tree; CLAUDE.md's "Before
committing" line then gains `sg doclint`. Kill test: if in two months it
has only ever flagged its own budgets, drop the budgets.

## Acceptance

- doclint passes; tests and `ruff`/`vulture`/`ty` unchanged.
- The status grep matches only roadmap.md and docs/design/.
- Each removed passage is either found in its new home or named as
  dropped in its commit's message.
- Line counts against the budgets: report before and after per file.

## Open questions for CJ (ask before commits 2, 5 and 6–8)

1. Roadmap: which open items still serve a waypoint, and which are parked?
   (The agent drafts the sorting; CJ decides.) In particular §7 places: the
   old maps, Finnish church books, register OCR, archives that are not
   parishes.
2. Which ~20 terms are core enough for concepts.md?
3. The commons: a design doc, or a paragraph under the direction?
4. lenses.md → views.md: is "views" the right word for the doc, given the
   model's own terms (lens, page)?
5. `hooks/pre-push`: drop the retired `PRIVATE:` check and the jj note?

## How to start

A Claude Code session in the main checkout:

> Kind of work: feature, in a new worktree and branch `docs-cleanup`. Read
> docs/design/docs-cleanup.md and docs/working.md, then CLAUDE.md. Carry
> out the plan's commits in order, one atomic commit each, with messages
> as working.md section 6 describes, and say where removed text went. Ask
> me the plan's open questions before the commits that need them. Report
> line counts per doc before and after. Don't land on main: I'll review
> the branch.

## Out of scope

- The ground-rules file in dotfiles: CJ replaces its golden-path bullet by
  hand with: "The golden path (Spotify's sense; Netflix calls it the paved
  road): for each common task, one supported and documented way, kept
  smooth. Where two ways exist, pick one and retire the other; adding a
  second way says why. Direction: a project's roadmap opens with its
  direction and ordered waypoints. A task that brings no waypoint closer is
  parked, not dropped."
- Taint's hit log and kill test (a later feature, or the first close's
  additions review).
- Branch outputs, BUILD.json per branch and serve's index
  ([branch-outputs.md](branch-outputs.md)): a feature of its own.
- Reading and trimming genetics.md, architecture.md, data.md beyond the
  moves above: a later pass, under the budgets.
