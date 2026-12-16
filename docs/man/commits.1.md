# commits(1)

## NAME

sg commits — commit messages checked against the project's form, and the
changelog read from their trailers

## SYNOPSIS

    sg commits check [RANGE]
    sg commits check --msg FILE
    sg commits changelog [RANGE]
    sg commits changelog --week YYYY-Www

## DESCRIPTION

Commit messages carry the project's memory: the why, the numbers and what
was tried. `check` holds each message in *RANGE* (default
`origin/main..HEAD`, what is not yet pushed) to the project's form:

- a subject of at most 72 characters, without a closing period, followed
  by a blank line;
- a body wrapped at 72 (a line holding a URL may run over);
- exactly one `Work:` trailer naming the kind of work: `feature`,
  `explore`, `sources`, `research` or `tend`;
- at most one `Changelog:` trailer, one line, for a user of the tools;
- no tainted word (taint(1)), when a family is configured; otherwise it
  says the names went unchecked.

`fixup!`, `squash!` and `amend!` commits are skipped: they fold away
before landing. Each problem prints as `commit: problem` on stderr, and
the exit status is 1.

`changelog` prints the `Changelog:` lines in *RANGE* as Markdown, a
heading per ISO week of the author date, oldest first. With `--week` it
takes that week's commits from all of HEAD's history. The Wednesday close
reads the week's changelog from here.

Trailers are read by git (`git interpret-trailers --parse`), so a trailer
is what git takes for one: the last paragraph, `Key: value` lines.

## OPTIONS

`--msg FILE` — check one message file, comment lines stripped, as the
`commit-msg` hook passes it.

`--week YYYY-Www` — only commits authored in that ISO week.

## FILES

`hooks/commit-msg` runs `check --msg` on every commit once the hooks are
enabled (`git config core.hooksPath hooks`).

## EXAMPLE

An illustrative message:

    Places: parish namesakes kept apart by the county beside them

    Two parishes share a name; the county written beside it decides.

    Work: feature
    Changelog: Parish namesakes are told apart by their county

## SEE ALSO

taint(1), docs/privacy-workflow.md, `git help interpret-trailers`.
