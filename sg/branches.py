"""Every branch and worktree at a glance: what is pushed, landed or open,
and what is not committed.

    sg branches             # as of the last fetch
    sg branches --fetch     # ask GitHub first

Read-only: it never deletes, lands or pushes anything.
"""
from __future__ import annotations

import argparse
import subprocess
import sys
from collections.abc import Iterable, Sequence
from datetime import datetime
from itertools import combinations
from pathlib import Path
from typing import NamedTuple

FOLDS = ("fixup! ", "squash! ", "amend! ")
MAIN, REMOTE = "main", "origin/main"
HEADINGS = {"open": "Open", "landed": "Nothing to land: landed, or no commits yet",
            "unrelated": "Unrelated history: shares no commit with main"}


class Worktree(NamedTuple):
    path: Path
    branch: str | None          # None when detached
    changed: tuple[str, ...]    # files git status lists


class Branch(NamedTuple):
    name: str
    state: str                  # a key of HEADINGS
    ahead: int                  # commits whose change main lacks
    behind: int                 # main's commits it lacks
    only_here: int              # commits on no remote
    folds: int                  # fixup! and the like, to squash before landing
    date: str                   # its last commit's


def _git(*args: str, cwd: Path | None = None, ok: Sequence[int] = (0,)) -> str:
    p = subprocess.run(["git", *args], cwd=cwd, capture_output=True, text=True)
    if p.returncode not in ok:
        raise SystemExit(f"branches: git {args[0]}: {p.stderr.strip()}")
    return p.stdout


def _count(*revs: str) -> int:
    return int(_git("rev-list", "--count", *revs))


def _refs(prefix: str) -> list[str]:
    return _git("for-each-ref", prefix, "--format=%(refname:short)").split()


def _base() -> str:
    """What landing means here: the remote's main, unless the local one has
    commits it lacks or there is no remote."""
    if REMOTE not in _refs("refs/remotes/origin"):
        return MAIN
    return MAIN if _count(f"{REMOTE}..{MAIN}") else REMOTE


def worktrees() -> list[Worktree]:
    found = []
    for block in _git("worktree", "list", "--porcelain").strip().split("\n\n"):
        keys = dict(line.partition(" ")[::2] for line in block.splitlines())
        path = Path(keys["worktree"])
        if "bare" in keys or not path.is_dir():
            continue
        status = _git("status", "--porcelain", cwd=path).splitlines()
        found.append(Worktree(path, keys["branch"].removeprefix("refs/heads/") if "branch" in keys else None,
                              tuple(line[3:] for line in status)))
    return found


def branch(name: str, base: str) -> Branch:
    ref = f"refs/heads/{name}"
    date = _git("log", "-1", "--format=%cs", ref).strip()
    only_here = _count(ref, "--not", "--remotes")
    if not _git("merge-base", base, ref, ok=(0, 1)):
        return Branch(name, "unrelated", _count(ref), _count(base), only_here, 0, date)
    ahead = sum(line.startswith("+") for line in _git("cherry", base, ref).splitlines())
    subjects = _git("log", "--format=%s", f"{base}..{ref}").splitlines()
    return Branch(name, "open" if ahead else "landed", ahead, _count(f"{ref}..{base}"), only_here,
                  sum(s.startswith(FOLDS) for s in subjects), date)


def conflicts(a: str, b: str) -> list[str]:
    """The files a merge of the two would stop at, tried without touching any."""
    out = _git("merge-tree", "--write-tree", "--name-only", "--no-messages", a, b, ok=(0, 1))
    return out.splitlines()[1:]


def _contains(a: str, b: str) -> bool:
    return not _count(f"{a}..{b}")


def notes(found: Iterable[Branch], base: str) -> list[str]:
    """What to know before landing the open branches: which hold another's
    commits, and which conflict with main or each other."""
    names = [b.name for b in found if b.state == "open"]
    out = [f"{b.name}: {b.folds} to squash" for b in found if b.state == "open" and b.folds]
    out += [f"{n} conflicts with {base}: {', '.join(files)}" for n in names if (files := conflicts(base, n))]
    for a, b in combinations(names, 2):
        if _contains(a, b) or _contains(b, a):
            whole, part = (a, b) if _contains(a, b) else (b, a)
            out.append(f"{whole} includes {part}")
        elif files := conflicts(a, b):
            out.append(f"{a} conflicts with {b}: {', '.join(files)}")
    return out


def table(rows: Sequence[Sequence[str]]) -> list[str]:
    widths = [max(map(len, col)) for col in zip(*rows)]
    return ["  " + "  ".join(c.ljust(w) for c, w in zip(row, widths)).rstrip() for row in rows]


def _uncommitted(tree: Worktree | None) -> str:
    if tree is None or not tree.changed:
        return "-"
    n = len(tree.changed)
    return tree.changed[0] if n == 1 else f"{n} files"


def _main_line(trees: Iterable[Worktree]) -> str:
    here = next((t for t in trees if t.branch == MAIN), None)
    if REMOTE in _refs("refs/remotes/origin"):
        ahead, behind = _count(f"{REMOTE}..{MAIN}"), _count(f"{MAIN}..{REMOTE}")
        where = ", ".join(f"{n} to {do}" for n, do in ((ahead, "push"), (behind, "pull")) if n)
        line = f"main: {where or 'same as ' + REMOTE}{_fetched()}"
    else:
        line = "main: no remote"
    return line + (f"; uncommitted: {_uncommitted(here)}" if here and here.changed else "")


def _fetched() -> str:
    p = Path(_git("rev-parse", "--path-format=absolute", "--git-common-dir").strip())
    # each worktree has its own FETCH_HEAD; the remote's refs are shared
    times = [f.stat().st_mtime for f in (p / "FETCH_HEAD", *p.glob("worktrees/*/FETCH_HEAD")) if f.exists()]
    return f" (fetched {datetime.fromtimestamp(max(times)):%Y-%m-%d %H:%M})" if times else ""


def report() -> list[str]:
    base, trees = _base(), worktrees()
    at = {t.branch: t for t in trees if t.branch}
    found = [branch(n, base) for n in _refs("refs/heads") if n != MAIN]
    out = [_main_line(trees)]
    for state, heading in HEADINGS.items():
        rows = [(b.name, str(b.ahead), str(b.only_here), str(b.behind), _uncommitted(at.get(b.name)), b.date,
                 at[b.name].path.name if b.name in at else "-")
                for b in sorted(found, key=lambda b: b.date, reverse=True) if b.state == state]
        if rows:
            head = ("branch", "to land", "only here", "behind", "uncommitted", "last commit", "worktree")
            out += ["", heading, *table([head, *rows])]
    sections = {"Before landing": notes(found, base),
                "Worktrees on no branch": [f"{t.path.name}: {_uncommitted(t)}" for t in trees if not t.branch],
                "On the remote, landed": _landed_remotes(base)}
    for heading, lines in sections.items():
        if lines:
            out += ["", heading, *(f"  {line}" for line in lines)]
    return out


def _landed_remotes(base: str) -> list[str]:
    names = _git("for-each-ref", "refs/remotes/origin", "--format=%(refname:lstrip=2)", f"--merged={base}").split()
    return [n for n in names if n not in (REMOTE, "origin/HEAD")]


def main(argv: Sequence[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="sg branches", description=(__doc__ or "").split("\n\n")[0])
    ap.add_argument("--fetch", action="store_true", help="fetch origin first (without: as of the last fetch)")
    a = ap.parse_args(argv)
    if a.fetch:
        _git("fetch", "--quiet", "origin")
    print("\n".join(report()))
    return 0


if __name__ == "__main__":
    sys.exit(main())
