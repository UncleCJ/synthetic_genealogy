# DOCLINT(1)

## NAME

sg doclint — keep the docs to their shape: status, dates, budgets, links

## SYNOPSIS

    sg doclint

## DESCRIPTION

Checks the Markdown docs git tracks (README.md, CLAUDE.md, CHANGELOG.md
and docs/) and prints each problem as `file:line: problem` on stderr:

- **Status words** (`not built yet`, `proposed`, `sketch`,
  `unvalidated`, `intention`, `code later`, …) outside docs/roadmap.md
  and docs/design/. Status lives in the roadmap; other docs describe what
  exists, and a known limit is said as one (`Known limit:`, `Untested:`).
- **ISO dates** outside CHANGELOG.md, decisions.md, source-terms.md,
  glossary.md, the roadmap and docs/design/. Dates and numbers from runs
  go in commit messages.
- **Line budgets** per doc, kept in `BUDGETS` in `sg/doclint.py`: the
  targets of the docs cleanup, or a doc's length when it is still over
  its target. A budget only goes down. A doc that records rather than
  describes has none — `docs/decisions.md` is append-only, and a budget
  there would make each new decision kill an old one; it is pruned when a
  decision is superseded, not when another is made.
- **Relative links** whose file does not exist (anchors are not checked).

Fenced and indented code and inline code spans are skipped for status
words and dates: examples there are not claims. The exit status is 1 when
anything is found.

`hooks/pre-push` and CI run it; run it before committing a doc.

## SEE ALSO

commits(1), taint(1), `docs/working.md`
