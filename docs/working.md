# Ways of working

How sessions work on this project. It complements the general ground rules
with the project's specifics; the short form is in CLAUDE.md, the choices
and their reasons in [decisions.md](decisions.md), and what is still to
build in the [roadmap](roadmap.md) (section 1, "Ways of working").

A short common core applies always; the rest depends on the kind of work.

## 1. The common core

1. **Know your kind of work** (section 2) and say it at the start of the
   session. It decides where you work, what you may write, and when you
   are done.
2. **One way per task (the golden path).** Before adding a tool, module,
   file, term or guard, answer three questions in its commit or decision:
   - Is there already a way? If so, extend it, or retire one of the two.
   - Which waypoint does it serve?
   - How will we know it's worth keeping? A kill test: what to measure, by
     when.
3. **Status lives only in the roadmap.** Other docs describe what exists.
4. **A commit carries its own docs.** That means the man page, the roadmap
   item closed, and the findings in its message (section 6).
5. **Private stays private.** Nothing from a family's data goes into code,
   docs or commit messages (section 7). `sg taint` and `sg commits check`
   check.

## 2. Kinds of work

A session has one kind. Work that changes kind (an exploration that proves
itself) ends, and a new session of the new kind starts from its result. The
kind goes in the commit as a trailer: `Work: feature`.

| Kind | For | Where | May write | Done when | Owes |
| --- | --- | --- | --- | --- | --- |
| **feature** | a tool, reader, view or model change meant to stay | own worktree and branch | its worktree; its branch output | tests pass and the roadmap item's aim is met; it lands at a Wednesday close | man page and docs; roadmap item closed; `Changelog:` trailer; the three questions for anything new |
| **explore** | UI ideas, a model spike, a "would this work?" | own worktree and branch, never landed as is | its worktree; its branch output | the kill test is answered, yes or no | the kill test before starting; the finding in a commit message or a design doc; "promote" becomes a new feature session |
| **sources** | understanding an archive or provider: Finnish church books, SCB census, court records | any worktree; little code | docs/archive-sources.md, design docs, public reference files | the facts are checked (addresses fetched, terms read) | facts with their date of checking; code only as a later feature |
| **research** | the family's genealogy: questions, records, the tree | main's checkout only | the family's data folder: research entries, errata, notes, store edits | the research entry says what was found | nothing committed; a tool that falls short becomes a roadmap item, not a quick fix |
| **tend** | the gnome: consistency and simplicity | own worktree and branch | its worktree | its run's area is done, outputs unchanged | small commits; a report; outputs proven unchanged (section 5) |

Research runs on main so that private data is only ever changed by code
that has landed. It also ends "patching the tool while using it".

## 3. Worktrees, branches and the Wednesday close

**Every topic works in its own worktree and branch.** Feature, explore and
tend sessions each get one, at `.claude/worktrees/<topic>` for agents. Git
worktrees only.

- Commit often, including WIP commits; use `fixup!`/`squash!` freely. The
  branch is yours to rewrite.
- Rebase on main whenever convenient.
- Main is not rewritten. It moves only by `merge --ff-only` after a
  rebase.

**Landing.** On the branch: `git rebase -i --autosquash main`, leaving
atomic commits with good messages, and `sg commits check`. Then on main:
`git merge --ff-only <topic>`, and push.

**The Wednesday close.** A session CJ starts on Wednesday in the main
checkout. Topic branches live in local worktrees, often unpushed, so it is
not a scheduled cloud task. The session drafts in the conversation, CJ
decides there, and the session carries it out. The draft has:

1. **Ready to land:** branches whose work is done, each with its squash
   plan and commit messages.
2. **The week's changelog:** one line per topic, from the `Changelog:`
   trailers of what lands (`sg commits changelog`).
3. **The week's additions:** new `sg` commands, modules, files, glossary
   terms and decisions, each with its three answers. CJ keeps, folds or
   retires each one.
4. **Open branches:** for each, land it, keep it open another week, or drop
   it. A branch open three weeks needs a reason. A dropped explore branch
   keeps its finding (in a design doc or the commit that closes it).
5. **One number per week:** lines of docs, `sg` commands and modules,
   against last week. If it only ever goes up, the close is failing.
6. **Cleanup:** branch outputs of landed or dropped branches are deleted.

After landing, the week's changelog is committed; its message records the
additions review (kept, folded, retired, and why) and the open branches'
fate; main is tagged `week/YYYY-Www`. A week may be skipped: the next close
covers both, under the later week's heading.

## 4. Files in and out

| What | Where | Copies | Written by |
| --- | --- | --- | --- |
| received (`input/`) | the family's data folder | one, shared | you, by hand; never code |
| hand-kept (`notes/`, the store's edit files) | the family's data folder | one, shared | research sessions on main, and documented tools |
| caches (`cache/`, the shared store) | data folder; shared store | one, shared | any code |
| rebuilt (`output/`, `tree.sqlite`) | the data folder's `output/` | one, shared; one pipeline at a time (a lock) | the code that builds it |

One output per branch, with a `BUILD.json` and one server listing them, is
designed in [design-branch-outputs.md](design-branch-outputs.md).

**Seeing another session's unmerged work:** worktrees share one
repository, so `git diff main...topic` and `git show topic:path` work as
soon as the work is committed. Looking is read-only, so always safe.

**Setup per worktree:** the git-ignored `family.toml` link isn't there;
set `FAMILY_CONFIG` to the family's `family.toml` (privacy-workflow.md).
Run `uv sync` for the worktree's own `.venv`.

## 5. The gnome (tend)

A tend session that CJ starts when he wants one. It roams the code for
consistency and simplicity, one area per run, in its own worktree.

**May change:** internal consistency, error handling, duplication, types,
dead code, naming, and moving code onto the golden path (one helper
instead of several).

**May not change:** features, behaviour, CLI flags, file formats,
dependencies, anything in a data folder, or docs beyond what its change
makes wrong.

**Proves safety:**
- tests and ruff, vulture and ty pass;
- `sg baseline` (freeze before, compare after) shows rebuilt outputs
  unchanged on synthetic data;
- where a change touches web services, a recorded or cached answer shows
  the same result.

**Reports:** a short note per run: area, what changed, what it found but
left (as a roadmap proposal), and what it would do next. It lands only at a
Wednesday close.

**Areas, rotating** (the list grows from its own findings):
1. One web client in `sg/common`: User-Agent, per-host pacing, timeouts,
   retries, caching, with SPARQL and the Wikidata action API behind it, in
   place of each file calling web services with its own User-Agent and
   pacing.
2. Atomic writes for shared caches (temp file, then rename).
3. Long functions as outlines (Composed Method; `homes.homes` is the
   model).
4. Type hints where the code is next touched; `ty` clean per package.
5. Errors: no bare `except`, no silently swallowed failures, messages that
   say what to do.
6. Duplicate parsing of the same thing, such as the two parish rules (once
   the roadmap allows).
7. Links onto `version.source_url`: GitHub URLs written out by hand
   (README, CONTRIBUTING, the roadmap, code) pinned to the version, or
   made relative.

## 6. Commit messages

Commit messages are where the project's memory lives: the why, the numbers
and what was tried. The changelog and docs stay short because of that.
`sg commits check` holds them to this form (commits(1)), and the
commit-msg hook runs it on each commit.

**Subject:** what is now true, at most 72 characters, no period.
- Lead with the area when it helps: a tool, view or module (`Shelf:`,
  `Geography:`, `oldmaps:`).
- Say the outcome, not the activity: "Parish namesakes kept apart by the
  county or town written beside them", not "Fix parish lookup".

**Body**, wrapped at 72:
1. **The problem or the reason,** with a real case when it explains it.
   Public places and archives are fine; see section 7.
2. **What changed,** in terms of behaviour.
3. **What was checked, with numbers:** "a sweep of every PLAC in three
   trees changed only …". Say what was checked against (synthetic data,
   one family's tree) without naming anyone.
4. **What was tried and dropped,** and why.
5. **What is left or unvalidated,** with a pointer to the roadmap item.

Not every commit needs all five. A one-line fix needs one sentence of why.

**Trailers**, after a blank line:
- `Work: feature | explore | sources | research | tend`: always.
- `Changelog: one line`: when a user of the tools or views would notice.
  Written for them: what they can now do or see.
- `Co-Authored-By:`: as today.

**On a branch:**
- `git commit --fixup=<sha>` for a correction with nothing to say.
- `--fixup=amend:<sha>` or `--squash=<sha>` when the message must change or
  gains a finding.
- At landing, autosquash and read the result. A squashed message keeps the
  findings and drops "typo"-style lines.

**Never in a message:** names of people or kit ids from a family's data,
segment data, or credentials. Use generic examples, or "one family's tree".

## 7. Example data in docs and messages

**Always generic for people and DNA:** Anna Example, Erik Example, kit
X12345, `@I0042@`, `q-some-question`. No names of living people, no kit
ids, no segment data, not even in a docstring. A name met in a family's
data is tainted.

**Real places and archives are fine when a real case explains a rule
better than an invented one.** Gränna's two congregations in one archive
(SE/VALA/00106) is the example to follow: public record, and it is the
reason for the rule. Prefer cases that are well known or already public in
the gazetteer; one is enough.

**No measurements in docs:**
- run results ("on one family: 185 of 744"), counts that change with the
  next export, and before/after figures go in the commit message;
- a doc states the rule and, at most, the stable reason for it.

**Numbers that are part of a rule belong in docs:** thresholds and
parameters such as 7 cM, 0.9, the 110-year cutoff, about 25 years a
generation. If a measured figure is the reason for a decision, it goes
once in that decision's "Why", with its date.

**Sample output** in man pages and pipeline.md comes from synthetic data or
is anonymised, and it is labelled illustrative. Its numbers are never
updated to match the latest run.

**No dates in docs** except in decisions, design docs, the roadmap and the
changelog.
