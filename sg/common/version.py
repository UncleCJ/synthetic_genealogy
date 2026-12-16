"""Which code made a build.

    v = version.current()            # commit, branch, tag, dirty, pushed
    v.label                          # "week/2026-W51", "b6ca7ce" or "b6ca7ce+dirty"

A link is pinned to the commit when GitHub has it (a remote branch holds
it); otherwise it points to main, which may differ (`v.pinned` says
which). Uncommitted changes do not move a link, since a link can only
name a commit: they show as `+dirty` in the label and in BUILD.json
(changes to CACHES aside).

Outside a git checkout (a release zip) nothing is known: the label is
"unknown" and links point to main.
"""
from __future__ import annotations

import subprocess
from dataclasses import asdict, dataclass
from functools import cache
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]       # the repository


# Tracked caches a run adds answers to (volumes writes Riksarkivet's catalogue
# answers): changes there are data, not code, and must not make a build dirty.
CACHES = ("gazetteer/cache",)


@dataclass(frozen=True)
class Version:
    commit: str | None          # full sha, None outside a git checkout
    branch: str | None          # None when detached
    tag: str | None             # a tag at this commit, e.g. week/2026-W51
    dirty: bool                 # uncommitted changes to tracked files, CACHES aside
    pushed: bool                # a remote branch holds the commit

    @property
    def pinned(self) -> bool:
        """Links can name this commit: GitHub has it."""
        return bool(self.commit and self.pushed)

    @property
    def ref(self) -> str:
        """What links point to: the commit when pinned, else main."""
        return self.commit if self.pinned and self.commit else "main"

    @property
    def label(self) -> str:
        """Short, for a footer or a status line."""
        if not self.commit:
            return "unknown"
        base = self.tag or self.commit[:7]
        return base + ("+dirty" if self.dirty else "")

    def as_dict(self) -> dict[str, Any]:
        return dict(asdict(self), label=self.label, pinned=self.pinned, ref=self.ref)


def _git(*args: str, root: Path = ROOT) -> str | None:
    try:
        p = subprocess.run(["git", *args], cwd=root, capture_output=True, text=True, timeout=20)
    except (OSError, subprocess.TimeoutExpired):
        return None
    return p.stdout.strip() if p.returncode == 0 else None


@cache
def current(root: Path = ROOT) -> Version:
    """The checkout's version, read once per process."""
    commit = _git("rev-parse", "HEAD", root=root)
    if not commit:
        return Version(None, None, None, False, False)
    return Version(
        commit=commit,
        branch=_git("symbolic-ref", "--short", "-q", "HEAD", root=root) or None,
        tag=(_git("tag", "--points-at", "HEAD", root=root) or "").split("\n")[0] or None,
        dirty=bool(_git("status", "--porcelain", "--untracked-files=no", "--", ".",
                        *(f":(exclude){c}" for c in CACHES), root=root)),
        pushed=bool(_git("branch", "-r", "--contains", commit, root=root)),
    )
