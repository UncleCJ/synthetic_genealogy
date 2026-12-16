"""Commit messages as the project's memory: checked, and read for their trailers.

    sg commits check [RANGE]        # the messages in RANGE (default: origin/main..HEAD)
    sg commits check --msg FILE     # one message file (the commit-msg hook)
    sg commits changelog [RANGE]    # Changelog: trailers in RANGE, by ISO week
    sg commits changelog --week 2026-W51

A message has a subject of at most 72 characters with no closing period, a
blank line after it, a body wrapped at 72 (a line holding a URL may run
over), exactly one `Work:` trailer naming a kind of work, and at most one
`Changelog:` trailer. `fixup!`, `squash!` and `amend!` commits are skipped:
they fold away before landing. The words `sg taint` knows are looked for
too, when a family is configured. Trailers are read by git itself
(`git interpret-trailers --parse`), so a trailer means what git means by it.
"""
from __future__ import annotations

import argparse
import subprocess
import sys
from collections.abc import Iterable, Iterator, Sequence
from datetime import datetime
from typing import NamedTuple

KINDS = ("feature", "explore", "sources", "research", "tend")
WIDTH = 72
FOLDS = ("fixup! ", "squash! ", "amend! ")
DEFAULT_RANGE = "origin/main..HEAD"


class Commit(NamedTuple):
    sha: str
    week: str            # ISO week of the author date, as 2026-W51
    message: str


def _git(*args: str, stdin: str | None = None) -> str:
    return subprocess.run(["git", *args], input=stdin, capture_output=True,
                          text=True, check=True).stdout


def trailers(message: str) -> list[tuple[str, str]]:
    """(key, value) of each trailer, as git parses them, continuation lines unfolded."""
    out = _git("interpret-trailers", "--parse", "--unfold", "--no-divider", stdin=message)
    return [(k.strip(), v.strip()) for k, _, v in
            (line.partition(":") for line in out.splitlines() if ":" in line)]


def values(message: str | list[tuple[str, str]], key: str) -> list[str]:
    """A key's values, from a message or from its already parsed trailers."""
    pairs = trailers(message) if isinstance(message, str) else message
    return [v for k, v in pairs if k.lower() == key.lower()]


def problems(message: str, tainted: Iterable[str] = ()) -> list[str]:
    """What keeps a message from the project's form (docs/man/commits.1.md)."""
    lines = message.rstrip("\n").splitlines()
    subject = lines[0] if lines else ""
    if subject.startswith(FOLDS):
        return []
    parsed = trailers(message)
    found = _subject_problems(subject, lines)
    found += _body_problems(lines[2:], {f"{k}: {v}" for k, v in parsed})
    found += _trailer_problems(parsed)
    found += _taint_problems(message, tainted)
    return found


def _subject_problems(subject: str, lines: Sequence[str]) -> list[str]:
    found = []
    if not subject.strip():
        found.append("empty subject")
    if len(subject) > WIDTH:
        found.append(f"subject is {len(subject)} characters, over {WIDTH}")
    if subject.endswith("."):
        found.append("subject ends with a period")
    if len(lines) > 1 and lines[1].strip():
        found.append("no blank line after the subject")
    return found


def _body_problems(body: Sequence[str], trailer_lines: set[str]) -> list[str]:
    wide = [n for n, line in enumerate(body, 3)
            if len(line) > WIDTH and "://" not in line and line not in trailer_lines]
    return [f"line {n} is over {WIDTH} characters" for n in wide]


def _trailer_problems(parsed: list[tuple[str, str]]) -> list[str]:
    work, changelog = values(parsed, "Work"), values(parsed, "Changelog")
    found = []
    if len(work) != 1:
        found.append(f"needs one Work: trailer ({', '.join(KINDS)}), has {len(work)}")
    elif work[0] not in KINDS:
        found.append(f"Work: {work[0]} is not a kind of work ({', '.join(KINDS)})")
    if len(changelog) > 1:
        found.append(f"has {len(changelog)} Changelog: trailers, at most one")
    return found


def _taint_problems(message: str, tainted: Iterable[str]) -> list[str]:
    words = set(tainted)
    if not words:
        return []
    from sg.taint import hits   # imports the config, and with it pandas: only when needed
    lines = (("message", n, line) for n, line in enumerate(message.splitlines(), 1))
    return [f"line {n} names a private person or kit (taint(1))"
            for _, n, _ in hits(lines, words)]


def tainted_words() -> set[str]:
    """sg taint's words, or none where no family is configured (CI, a fresh clone)."""
    try:
        from sg import taint
        from sg.common import config
        return taint.terms(config.load())
    except (OSError, KeyError, ValueError, SystemExit):
        print("commits: no family configured, so names were not checked (taint(1))",
              file=sys.stderr)
        return set()


def commits(rev_range: str) -> Iterator[Commit]:
    """The non-merge commits in rev_range, oldest first."""
    out = _git("log", "--reverse", "--no-merges", "--format=%H%x00%aI%x00%B%x01", rev_range)
    for record in out.split("\x01"):
        if record.strip():
            sha, date, message = record.strip("\n").split("\x00", 2)
            year, week, _ = datetime.fromisoformat(date).isocalendar()
            yield Commit(sha, f"{year}-W{week:02d}", message)


def changelog(found: Iterable[Commit]) -> str:
    """The Changelog: lines as Markdown, a heading per ISO week, oldest first."""
    weeks: dict[str, list[str]] = {}
    for c in found:
        for line in values(c.message, "Changelog"):
            weeks.setdefault(c.week, []).append(f"- {line}")
    return "\n\n".join(f"## {w}\n\n" + "\n".join(items) for w, items in weeks.items())


def _check(args: argparse.Namespace) -> int:
    words = tainted_words()
    if args.msg:
        with open(args.msg, encoding="utf-8") as f:
            text = _git("stripspace", "--strip-comments", stdin=f.read())
        found = [("message", p) for p in problems(text, words)]
    else:
        found = [(f"{c.sha[:7]} {c.message.splitlines()[0][:50]}", p)
                 for c in commits(args.range) for p in problems(c.message, words)]
    for where, p in found:
        print(f"{where}: {p}", file=sys.stderr)
    return 1 if found else 0


def _changelog(args: argparse.Namespace) -> int:
    rev = "HEAD" if args.week and args.range == DEFAULT_RANGE else args.range
    found = [c for c in commits(rev) if not args.week or c.week == args.week]
    print(changelog(found))
    return 0


def main(argv: Sequence[str] | None = None) -> None:
    ap = argparse.ArgumentParser(prog="sg commits", description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    check = sub.add_parser("check", help="messages against the project's form")
    check.add_argument("range", nargs="?", default=DEFAULT_RANGE)
    check.add_argument("--msg", help="a message file, as the commit-msg hook passes it")
    log = sub.add_parser("changelog", help="Changelog: trailers by ISO week")
    log.add_argument("range", nargs="?", default=DEFAULT_RANGE)
    log.add_argument("--week", help="only this ISO week, e.g. 2026-W51 (over HEAD)")
    args = ap.parse_args(argv)
    sys.exit(_check(args) if args.cmd == "check" else _changelog(args))


if __name__ == "__main__":
    main()
