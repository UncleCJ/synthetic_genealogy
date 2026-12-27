"""The docs kept to their shape: status only in the roadmap, dates only where they belong.

    sg doclint            # check the repository's docs; exit 1 on a problem

Four checks over the Markdown docs (README.md, CLAUDE.md and docs/), each
problem printed as `file:line: problem`:

- status words ("not built yet", "proposed", "sketch", "unvalidated", …)
  outside docs/roadmap.md and docs/design/: other docs describe what exists;
- ISO dates outside CHANGELOG.md, docs/decisions.md, docs/source-terms.md,
  docs/glossary.md, docs/roadmap.md and docs/design/: numbers and dates
  from runs belong in commit messages;
- line budgets per doc (BUDGETS), so pruning happens when writing; a doc
  that is a record rather than a description has none;
- relative Markdown links whose file does not exist (anchors unchecked).

Fenced code blocks, indented code and inline code spans are skipped for the
status and date checks: examples there are not claims.
"""
from __future__ import annotations

import re
import subprocess
import sys
from collections.abc import Iterable, Iterator
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

STATUS = re.compile(
    r"not (?:implemented|code|built) yet|\bproposed\b|\badopted 20\d\d|\bsketch"
    r"|\bunvalidated\b|\bintention\b|a direction, not|code later", re.I)
DATE = re.compile(r"\b(?:19|20)\d\d-[01]\d-[0-3]\d\b")
LINK = re.compile(r"\[[^\]]*\]\(([^)\s]+)\)")

STATUS_OK = ("docs/roadmap.md", "docs/design/")
DATES_OK = ("CHANGELOG.md", "docs/decisions.md", "docs/source-terms.md",
            "docs/glossary.md", "docs/roadmap.md", "docs/design/")
# Line budgets: the docs cleanup's targets, or today's length where a doc is
# still over its target (a ceiling that only goes down).
#
# A doc that describes what exists has a budget, because a new paragraph
# there means an old one has gone stale. docs/decisions.md has none
# (2026-12-26): it is an append-only record, where a budget makes every new
# decision kill an old one, and the oldest are the ones whose reasons are
# hardest to reconstruct. It is pruned when a decision is superseded, not
# when another is made.
BUDGETS = {
    "CLAUDE.md": 70,
    "docs/concepts.md": 100,
    "docs/roadmap.md": 300,
    "docs/views.md": 200,
    "docs/records.md": 400,       # target about 300
    "docs/pipeline.md": 360,      # target about 250
    "docs/genetics.md": 490,
    # The primers read end to end, so they are longer than the reference
    # docs and still budgeted: a primer grows by replacing, not appending.
    "docs/primers/copy-model.md": 160,
    "docs/primers/phasing-hmm.md": 110,
    "docs/architecture.md": 380,
    "docs/working.md": 210,
}


def docs(root: Path = ROOT) -> list[str]:
    """The Markdown files git tracks among README.md, CLAUDE.md and docs/."""
    out = subprocess.run(["git", "ls-files", "*.md"], cwd=root, capture_output=True,
                         text=True, check=True).stdout.split()
    return [f for f in out if f in ("README.md", "CLAUDE.md", "CHANGELOG.md")
            or f.startswith("docs/")]


def prose(lines: Iterable[str]) -> Iterator[tuple[int, str]]:
    """Numbered lines outside code: fences, indented blocks and `spans` removed."""
    fenced = False
    for n, line in enumerate(lines, 1):
        if line.lstrip().startswith("```"):
            fenced = not fenced
            continue
        if fenced or line.startswith("    ") and not line.lstrip().startswith(("-", "*")):
            continue
        yield n, re.sub(r"`[^`]*`", "", line)


def _allowed(path: str, prefixes: tuple[str, ...]) -> bool:
    return any(path == p or (p.endswith("/") and path.startswith(p)) for p in prefixes)


def problems(path: str, text: str, root: Path = ROOT) -> list[str]:
    """Every problem in one doc, as `path:line: problem`."""
    lines = text.splitlines()
    found = []
    for n, line in prose(lines):
        if not _allowed(path, STATUS_OK) and (m := STATUS.search(line)):
            found.append(f"{path}:{n}: status word {m.group(0)!r} (status lives in the roadmap)")
        if not _allowed(path, DATES_OK) and (m := DATE.search(line)):
            found.append(f"{path}:{n}: date {m.group(0)} (dates from runs go in commit messages)")
    for n, line in enumerate(lines, 1):
        for target in LINK.findall(line):
            if not _resolves(path, target, root):
                found.append(f"{path}:{n}: link {target} does not resolve")
    budget = BUDGETS.get(path)
    if budget is not None and len(lines) > budget:
        found.append(f"{path}: {len(lines)} lines, over its budget of {budget}")
    return found


def _resolves(path: str, target: str, root: Path) -> bool:
    if re.match(r"[a-z][a-z0-9+.-]*:", target, re.I) or target.startswith("#"):
        return True
    file = target.split("#", 1)[0]
    return (root / path).parent.joinpath(file).exists()


def main(argv: list[str] | None = None) -> int:
    if argv:
        print(__doc__.split("\n\n")[1], file=sys.stderr)
        return 2
    found = [p for path in docs() for p in problems(path, (ROOT / path).read_text())]
    for p in found:
        print(p, file=sys.stderr)
    print(f"doclint: {len(found)} problem(s)" if found else "doclint: clean")
    return 1 if found else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
