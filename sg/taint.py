"""Tainted words: private names and kit ids that must not reach the public repo.

    sg taint                 # lines added since origin/main, working tree included
    sg taint BASE [TIP]      # lines added between two revisions (the pre-push hook)
    sg taint --all           # every tracked file, to audit what is already public

A word is tainted when a family's data folder names it: the whole names and
kits in family.toml's [match_filter] (family_names, close_family,
family_kits), each person's `display` name and vendor kit (`ftdna`), and any
line of `notes/taint.txt` (one name or word per line, `#` comments; add
living relatives and other private names there; `!Name` marks a name public
on purpose, such as the author's in LICENSE). Every family in the shared
store's families.txt is read, so one family's names stay out of all code.
Matching ignores case, GEDCOM slashes and spacing, and is by whole words, so
a common surname alone (Andersson) is not flagged; a name with its context
is. Exit 1 on a hit, with file:line and the word; nothing is printed of the
private lists otherwise.
"""
from __future__ import annotations

import re
import subprocess
import sys
import tomllib
from collections.abc import Iterable, Iterator
from pathlib import Path

from sg.common import config

KEYS = ("family_names", "close_family", "family_kits")
MIN_LEN = 4   # shorter words (initials) are too common to taint


def _norm(s: str) -> str:
    return " ".join(s.replace("/", " ").split()).lower()


def families(cfg) -> list[Path]:
    """The data folders sharing this store (families.txt), else this one."""
    listed = config.shelf(cfg) / "families.txt"
    dirs = [Path(x.strip()) for x in listed.read_text(encoding="utf-8").splitlines()
            if x.strip()] if listed.exists() else []
    return dirs or [Path(cfg["data_dir"])]


def _family_terms(folder: Path) -> Iterator[str]:
    fam = folder / "family.toml"
    if fam.exists():
        d = tomllib.loads(fam.read_text(encoding="utf-8"))
        for k in KEYS:
            yield from d.get("match_filter", {}).get(k, [])
        for p in d.get("people", {}).values():
            yield from (p[k] for k in ("display", "ftdna") if isinstance(p.get(k), str))
    extra = folder / "notes" / "taint.txt"
    if extra.exists():
        for line in extra.read_text(encoding="utf-8").splitlines():
            line = line.split("#", 1)[0].strip()
            if line:
                yield line


def terms(cfg) -> set[str]:
    out, public = set(), set()
    for folder in families(cfg):
        for t in _family_terms(folder):
            keep = not t.startswith("!")
            # vendor spellings carry "(...)" and "c/o ..." asides: the name before them
            t = _norm(re.split(r"\(|\bc/o\b", t.lstrip("!"))[0])
            if len(t) >= MIN_LEN:
                (out if keep else public).add(t)
    return out - public


def _git(*args: str) -> str:
    return subprocess.run(["git", *args], capture_output=True, text=True,
                          check=True, cwd=config.ROOT).stdout


def added_lines(base: str, tip: str | None) -> Iterator[tuple[str, int, str]]:
    """(path, line number, text) of each line added from base to tip (or the
    working tree, untracked files included)."""
    diff = _git("diff", "--unified=0", "--no-color", base, *([tip] if tip else []))
    path, n = "", 0
    for line in diff.splitlines():
        if line.startswith("+++ "):
            path = line[6:] if line.startswith("+++ b/") else ""
        elif line.startswith("@@"):
            n = int(re.search(r"\+(\d+)", line).group(1)) - 1
        elif line.startswith("+") and path:
            n += 1
            yield path, n, line[1:]
    if tip is None:
        for path in _git("ls-files", "--others", "--exclude-standard").splitlines():
            yield from _file_lines(path)


def _file_lines(path: str) -> Iterator[tuple[str, int, str]]:
    try:
        text = (config.ROOT / path).read_text(encoding="utf-8")
    except (UnicodeDecodeError, OSError):
        return
    for n, line in enumerate(text.splitlines(), 1):
        yield path, n, line


def hits(lines: Iterable[tuple[str, int, str]], words: set[str]) -> Iterator[tuple[str, int, str]]:
    pats = [(w, re.compile(r"(?<!\w)" + r"\s+".join(map(re.escape, w.split())) + r"(?!\w)"))
            for w in sorted(words)]
    for path, n, line in lines:
        low = line.replace("/", " ").lower()
        for w, pat in pats:
            if pat.search(low):
                yield path, n, w


def main(argv: list[str] | None = None) -> None:
    args = sys.argv[1:] if argv is None else argv
    cfg = config.load()
    words = terms(cfg)
    if args[:1] == ["--all"]:
        lines = (x for p in _git("ls-files").splitlines() for x in _file_lines(p))
    else:
        lines = added_lines(args[0] if args else "origin/main", args[1] if len(args) > 1 else None)
    found = list(hits(lines, words))
    for path, n, w in found:
        print(f"{path}:{n}: tainted: {w}")
    if found:
        sys.exit(f"taint: {len(found)} line(s) name private people or kits; use a generic example (Anna Example)")
    print(f"taint: clean ({len(words)} words from {len(families(cfg))} families)")


if __name__ == "__main__":
    main()
