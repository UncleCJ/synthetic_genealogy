"""Which code made a build, and links to the source at that version.

    v = version.current()            # commit, branch, tag, dirty, pushed
    v.label                          # "week/2026-W51", "b6ca7ce" or "b6ca7ce+dirty"
    version.source_url("docs/man/site.1.md#rules")
    version.source_url("sg/public.py:apply")          # a symbol: the line looked up now
    version.source_url("site(1)")                     # a man page in docs/man/

A link is pinned to the commit when GitHub has it (a remote branch holds
it); otherwise it points to main, which may differ (`v.pinned` says
which). Uncommitted changes do not move a link, since a link can only
name a commit: they show as `+dirty` in the label and in BUILD.json
(changes to CACHES aside). Code is linked by symbol, not line number:
the line is found with `ast` when the link is made, so it stays right for
that version while the code moves on. A target that does not resolve (no
such file, heading or symbol) raises LookupError, so a wrong link fails
the build that writes it.

Outside a git checkout the commit comes from `archive-version.txt`, which
`git archive` fills in as it packs (GitHub's "Download ZIP" does): the
download knows which commit it is, so a report names it and links pin to
it. Without git and without that file nothing is known: the label is
"unknown" and links point to main.
"""
from __future__ import annotations

import ast
import re
import subprocess
from dataclasses import asdict, dataclass
from functools import cache
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]       # the repository
REPO = "https://github.com/UncleCJ/synthetic_genealogy"


# Tracked caches a run adds answers to where there is no shared store
# (webcache.py): changes there are data, not code, and must not make a build dirty.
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
    if not (root / ".git").exists():         # no history: and on a new Mac, asking git opens an install dialog
        return None
    try:
        p = subprocess.run(["git", *args], cwd=root, capture_output=True, text=True, timeout=20)
    except (OSError, subprocess.TimeoutExpired):
        return None
    return p.stdout.strip() if p.returncode == 0 else None


STAMP = "archive-version.txt"
_FILLED = re.compile(r"[0-9a-f]{40}")


def _archived(root: Path = ROOT) -> Version | None:
    """The version a `git archive` stamped into the zip, or None in a
    checkout (where the placeholders stand unfilled) and where the file is
    missing. An archive comes from the repository, so its commit is on
    GitHub: links pin to it, and nothing is dirty."""
    stamp = root / STAMP
    if not stamp.is_file():
        return None
    said = dict(line.split(": ", 1) for line in stamp.read_text(encoding="utf-8").splitlines()
                if ": " in line)
    commit = said.get("commit", "").strip()
    if not _FILLED.fullmatch(commit):
        return None
    refs = [r.strip() for r in said.get("refs", "").split(",")]
    tag = next((r[len("tag: "):] for r in refs if r.startswith("tag: ")), None)
    branch = next((r.rsplit(" -> ", 1)[-1] for r in refs
                   if r and not r.startswith("tag: ")), None)
    return Version(commit=commit, branch=branch, tag=tag, dirty=False, pushed=True)


@cache
def current(root: Path = ROOT) -> Version:
    """The checkout's version, read once per process; in a download, the
    commit `git archive` stamped in."""
    commit = _git("rev-parse", "HEAD", root=root)
    if not commit:
        return _archived(root) or Version(None, None, None, False, False)
    return Version(
        commit=commit,
        branch=_git("symbolic-ref", "--short", "-q", "HEAD", root=root) or None,
        tag=(_git("tag", "--points-at", "HEAD", root=root) or "").split("\n")[0] or None,
        dirty=bool(_git("status", "--porcelain", "--untracked-files=no", "--", ".",
                        *(f":(exclude){c}" for c in CACHES), root=root)),
        pushed=bool(_git("branch", "-r", "--contains", commit, root=root)),
    )


# --- source links -------------------------------------------------------------

MAN = re.compile(r"^([\w.-]+)\((\d)\)$")         # site(1) -> docs/man/site.1.md


def source_url(target: str, v: Version | None = None) -> str:
    """A GitHub URL for a file, `file#anchor` (a Markdown heading), `file.py:Symbol`
    (`Class.method` too) or a man page `name(N)`, at version `v` (default: this
    checkout). Raises LookupError when the target does not resolve."""
    v = v or current()
    path, sep, rest = target.partition("#")
    frag = ""
    if m := MAN.match(path):
        path = f"docs/man/{m[1]}.{m[2]}.md"
    if sep:
        if rest not in _anchors(path):
            raise LookupError(f"{target}: no heading or anchor #{rest} in {path}")
        frag = "#" + rest
    elif ".py:" in path:
        path, symbol = path.rsplit(":", 1)
        frag = f"#L{_line(path, symbol)}"
    full = ROOT / path
    if not full.exists():
        raise LookupError(f"{target}: no {path} in the repository")
    kind = "tree" if full.is_dir() else "blob"
    return f"{REPO}/{kind}/{v.ref}/{path}{frag}"


def man_url(name: str, section: int = 1, v: Version | None = None) -> str | None:
    """The man page's URL, or None when the tool has no page."""
    try:
        return source_url(f"{name}({section})", v)
    except LookupError:
        return None


def _slug(heading: str) -> str:
    """GitHub's anchor for a heading: lower case, punctuation dropped
    (letters, digits, `-` and `_` kept), spaces to hyphens."""
    text = re.sub(r"[`*]|\[([^]]*)\]\([^)]*\)", r"\1", heading.strip().lower())
    return re.sub(r"[^\w\- ]", "", text).replace(" ", "-")


@cache
def _anchors(path: str) -> frozenset[str]:
    full = ROOT / path
    if not full.is_file():
        raise LookupError(f"no {path} in the repository")
    seen: dict[str, int] = {}
    out = set(re.findall(r'<a (?:id|name)="([^"]+)"', full.read_text(encoding="utf-8")))
    fence = False
    for line in full.read_text(encoding="utf-8").splitlines():
        if line.startswith("```"):
            fence = not fence
        elif not fence and (m := re.match(r"#{1,6} (.+)", line)):
            s = _slug(m[1])
            n = seen.get(s, 0)
            seen[s] = n + 1
            out.add(s if n == 0 else f"{s}-{n}")
    return frozenset(out)


@cache
def _tree(path: str) -> ast.Module:
    full = ROOT / path
    if not full.is_file():
        raise LookupError(f"no {path} in the repository")
    return ast.parse(full.read_text(encoding="utf-8"))


def _line(path: str, symbol: str) -> int:
    """The line a top-level def, class or assignment starts on (`A.b` for a
    member of class A)."""
    body: list[ast.stmt] = _tree(path).body
    node: ast.stmt | None = None
    for part in symbol.split("."):
        node = next((n for n in body if _names(n) and part in _names(n)), None)
        if node is None:
            raise LookupError(f"{path}:{symbol}: no {part} there")
        body = node.body if isinstance(node, ast.ClassDef) else []
    assert node is not None
    return node.lineno


def _names(n: ast.stmt) -> tuple[str, ...]:
    if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
        return (n.name,)
    if isinstance(n, ast.Assign):
        return tuple(t.id for t in n.targets if isinstance(t, ast.Name))
    if isinstance(n, ast.AnnAssign) and isinstance(n.target, ast.Name):
        return (n.target.id,)
    return ()
