"""A report to send when something didn't work, or a file wasn't recognised.

    sg report                 # the configured family's
    sg report DATA_DIR        # that data folder's
    sg report --headers       # with the unknown files' column headers in full

It writes one plain-text file, output/report.txt, and prints it. Nothing
is sent: the user reads it and emails it (ADDRESS), or doesn't. The tool's
page: report(1); the design: docs/design/distribution.md, section 5.

It holds the code's version and the system, how the pipeline's steps went
(BUILD.json, pipeline(1)) and what the files in input/ are, each problem
with a fingerprint: a short hash of what is wrong, the same for everyone
who has it, so many reports of one problem count as one.

A word goes into the report only when it is known not to be the family's:
one of the code's own messages (`plain`), or of the shipped rule packs'
headers (`known_header`). Any other is masked, letters as a and digits as
9 (surprises.mask). Fingerprints are made from the masked text, so they
can't be used to test for a name either.
"""
from __future__ import annotations

import argparse
import ast
import errno
import hashlib
import json
import mimetypes
import os
import platform
import re
import sys
import textwrap
from collections import Counter, defaultdict
from collections.abc import Iterable, Iterator, Mapping, Sequence
from dataclasses import dataclass, field
from functools import cache
from pathlib import Path
from typing import Any

from sg import pipeline
from sg.common import config, rules, version
from sg.readers import intake, surprises

ADDRESS = "cj.sveningsson+synthetic@gmail.com"
DESCRIBED = 15            # forms of unknown file described; the rest by fingerprint
_WORD = re.compile(r"[a-z][a-z._-]*[a-z]")
_ERROR = re.compile(r"[A-Z][A-Za-z]*(?:Error|Exception|Interrupt|Exit)")
_QUOTED = re.compile(r"'[^']*'|\"[^\"]*\"|`[^`]*`|«[^»]*»")
# a file or folder of the program's own, named in its messages: "family.toml",
# "notes/accessions.toml", "cache/intake/". Never deep, never absolute.
_OURS = re.compile(r"(?:[a-z][a-z_]*/){0,2}[a-z][a-z_]*(?:\.(?:toml|json|csv|tsv|md|html|ged|txt)|/)")
# A count, not an identity: up to three digits, so a year, a kit and a
# segment's position are masked while "12 places" and "60 cM" are read.
_COUNT = re.compile(r"\d{1,3}")
# Ordinary words that carry no one's data, so that a message reads as a
# sentence; the code's own vocabulary holds the rest. Not names: no word
# here is a name, a place or anything a family writes in a file.
_ORDINARY = frozenset("""
a an the this that these those and or but nor if then else when while for of in on at to from by with
without within into out over under after before between about against during until since than as is are was
were be been being am do does did done has have had having can could may might must shall should will would
not no none nothing any some all both each every other another same such only just also too very more most
less least few many much any_more here there where which who whom whose what why how it its they them their
one two three four five six seven eight nine ten first second third last next new old same again still yet
left right up down near far long short big small high low same_as per cm mb kb gb ms sec min hour day week
month year years row rows line lines file files folder folders page pages name names number numbers
""".split())


@dataclass(frozen=True)
class Problem:
    """Something to fix: its fingerprint, a line that names it, how many
    files or steps have it, and what it looks like."""
    kind: str                            # "step" or "file"
    what: str
    fingerprint: str
    count: int = 1
    looks: tuple[str, ...] = field(default=(), compare=False)


def fingerprint(*parts: str) -> str:
    """Eight characters that stand for a problem: the same parts, the same
    fingerprint, on any computer."""
    return hashlib.sha256("\n".join(parts).encode("utf-8")).hexdigest()[:8]


# ---- only words that are ours ----------------------------------------------


@cache
def vocabulary() -> frozenset[str]:
    """The lower-case words of what the code says of itself (_said)."""
    return frozenset(w for text in _said() for t in text.split() if _WORD.fullmatch(w := _bare(t)))


@cache
def _said() -> tuple[str, ...]:
    """What the code says of itself: the messages it raises or gives as a
    status, the system's errors, and the parts of family.toml a step needs.
    Not every string in the code: it holds tables of first names and places."""
    said = [os.strerror(n) for n in errno.errorcode] + list(pipeline.NEEDS) + \
        [p for parts in pipeline.NEEDS.values() for p in parts]
    for path in sorted((version.ROOT / "sg").rglob("*.py")):
        for n in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            if isinstance(n, ast.Raise) or isinstance(n, ast.Call) and _is_status(n.func):
                said += [c.value for c in ast.walk(n)
                         if isinstance(c, ast.Constant) and isinstance(c.value, str)]
    return tuple(said)


@cache
def our_files() -> frozenset[str]:
    """The program's own files and folders as its messages name them, which
    say nothing of the family: `family.toml`, `notes/accessions.toml`."""
    return frozenset(w for text in _said() for t in text.split()
                     if _OURS.fullmatch(w := _bare(t)))


def _is_status(func: ast.expr) -> bool:
    """status.warn(...), status.skip(...) or status.fail(...)."""
    return (isinstance(func, ast.Attribute) and func.attr in ("warn", "skip", "fail")
            and isinstance(func.value, ast.Name) and func.value.id == "status")


def _bare(token: str) -> str:
    return token.strip(".,;:!?()[]{}<>-'\"`")


def plain(message: str) -> str:
    """A message with only the code's own words, ordinary words and counts
    left: a name, a path, a number of four digits or more and anything
    quoted are masked. The user reads the report before sending it, so a
    message that reads as a sentence is worth more than masking words that
    say nothing of them; what identifies anyone is still masked."""
    def one(m: re.Match[str]) -> str:
        bare = _bare(m[0])
        ours = _ERROR.fullmatch(bare) or _COUNT.fullmatch(bare) or bare.casefold() in _ORDINARY \
            or (_WORD.fullmatch(bare) and bare in vocabulary()) \
            or (_OURS.fullmatch(bare) and bare in our_files())
        return m[0] if ours else _short(m[0])
    return re.sub(r"\S+", one, _QUOTED.sub(lambda m: re.sub(r"\s+", "_", _short(m[0])), message))


def _short(text: str) -> str:
    """Masked, with runs as one: a name's length says nothing here. A path
    is only `<path>`: how deep it lies differs between computers."""
    if re.search(r"^\W*(?:[A-Za-z]:)?[/\\]\w|\w[/\\]\w+[/\\]", text) and "://" not in text:
        return "<path>"
    return re.sub(r"a+", "a", re.sub(r"9+", "9", surprises.mask(text)))


@cache
def _header_words() -> frozenset[str]:
    shipped = rules.load([("shipped", rules.SHIPPED)]).rules
    return frozenset(w for r in shipped for f, hs in r.columns.items()
                     for h in (f, *hs) for w in re.findall(r"\w+", rules.fold(h)))


def known_header(header: str) -> str:
    """A header with only the shipped formats' own words left; the others
    keep their length, so that two formats' unknown headers differ."""
    return re.sub(r"\w+", lambda m: m[0] if rules.fold(m[0]) in _header_words()
                  else surprises.mask(m[0]), " ".join(header.split()))


# ---- the steps -------------------------------------------------------------


def step_problems(build: Mapping[str, Any]) -> list[Problem]:
    """The steps that failed, then the warnings, as BUILD.json has them."""
    failed, warned = [], []
    for s in build.get("steps", ()):
        if s["status"] == "failed":
            said = plain(s.get("error", ""))
            failed.append(Problem("step", f"{s['name']} failed: {said}",
                                  fingerprint("failed", s["name"], said)))
        for said in dict.fromkeys(plain(w) for w in s.get("warnings", ())):
            warned.append(Problem("step", f"{s['name']} warned: {said}",
                                  fingerprint("warned", s["name"], said)))
    return failed + warned


# ---- the files -------------------------------------------------------------


def file_problems(items: Iterable[intake.Item], known: Sequence[rules.Rule],
                  headers: bool = False) -> list[Problem]:
    """The tables and texts no format identifies, those of one form together,
    the commonest first."""
    seen: dict[str, Problem] = {}
    counts: Counter[str] = Counter()
    for it in _unknown(items):
        p = _file_problem(it.shape, known, headers)
        seen.setdefault(p.fingerprint, p)
        counts[p.fingerprint] += 1
    return [Problem("file", seen[f].what, f, n, seen[f].looks) for f, n in counts.most_common()]


def _unknown(items: Iterable[intake.Item]) -> Iterator[intake.Item]:
    return (it for it in items if it.rule is None and it.role == "unread"
            and (it.shape.rows or it.shape.lines))


def _file_problem(s: intake.Shape, known: Sequence[rules.Rule], headers: bool) -> Problem:
    """An unknown file's fingerprint is its sort and its set of headers, the
    signature a rule for it would have; without headers, its columns' forms."""
    if not s.rows:
        first = [_short(ln.strip()) for ln in s.lines if ln.strip()][:1]
        return Problem("file", f"text, {s.encoding}", fingerprint("text", *first), looks=tuple(first))
    t = surprises.table(s.rows, known)
    names = [known_header(c.header) for c in t.columns if c.header]
    said = [c.header for c in t.columns if c.header] if headers else names
    forms = [" | ".join(dict.fromkeys(map(_short, c.masks))) or "empty" for c in t.columns
             if c.header or not names]
    mark = sorted({n.casefold() for n in names}) or [_short(c.masks[0]) if c.masks else "" for c in t.columns]
    looks = [f"{n}: {f}" for n, f in zip(said or [f"column {i}" for i in range(1, len(forms) + 1)], forms)]
    looks = looks[:surprises.MAX_COLUMNS]
    if len(t.columns) > len(looks):
        looks.append(f"and {len(t.columns) - len(looks)} more columns, their headers not shown")
    if t.resembles:
        looks.append(f"like {t.resembles.rule.id}"
                     + (f", without {', '.join(t.resembles.missing)}" if t.resembles.missing else ""))
    delimiter = f", {intake.DELIM[s.delimiter]}-separated" if s.delimiter else ""
    return Problem("file", f"{s.sort}{', ' + s.encoding if s.encoding else ''}{delimiter}, "
                           f"{len(t.columns)} columns", fingerprint(s.sort, *mark), looks=tuple(looks))


def received(items: Sequence[intake.Item]) -> list[str]:
    """How many files each shipped format identifies, and how many of each
    other sort were not described."""
    shipped = {r.id for r in rules.load([("shipped", rules.SHIPPED)]).rules}
    known = Counter(it.rule.id if it.rule.id in shipped else "a rule pack of your own"
                    for it in items if it.rule)
    other = Counter(_suffix(it.found.name) for it in items
                    if it.rule is None and it.role == "unread" and not (it.shape.rows or it.shape.lines))
    return [f"{rule}: {n}" for rule, n in known.most_common()] + \
           [f"not looked into, {suffix}: {n}" for suffix, n in other.most_common()]


def _suffix(name: str) -> str:
    """A file's type by its name, when it is a common one: anything else
    after a dot may be part of a name."""
    suffix = Path(name).suffix.lower()
    return suffix if suffix in mimetypes.types_map else "other"


# ---- the report ------------------------------------------------------------


def write(folder: Path, headers: bool = False) -> str:
    """The report on a data folder, as text."""
    path = folder / "output" / "BUILD.json"
    build = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
    draft = intake.run(folder) if (folder / "input").is_dir() else None
    items = draft.items if draft else []
    steps = step_problems(build)
    files = file_problems(items, draft.known if draft else (), headers)
    subject = _subject(build, [*steps, *files])
    parts = [_head(subject), _built(build), _section("Steps", _step_lines(build, steps)),
             _section("Files received", received(items) + _wired(folder)),
             _section("Files not recognised", _file_lines(files))]
    return "\n\n".join("\n".join(p) for p in parts) + "\n"


def _subject(build: Mapping[str, Any], problems: Sequence[Problem]) -> str:
    first = problems[0].fingerprint if problems else "none"
    label = build["code"]["label"] if build else version.current().label
    return f"sg report {label} {build.get('status', 'not-run')} {first}"


def _head(subject: str) -> list[str]:
    return [f"To: {ADDRESS}", "    (yes, the plus and what follows it are part of the address)",
            f"Subject: {subject}", "",
            "Nothing has been sent. Read this through, then email it if you like, as text",
            "or as an attachment. Letters shown as a and digits as 9 stand for something of",
            "yours that was left out. Anything you add yourself, such as what you were",
            "trying to do, helps; leave out other people's names and DNA. Reports are deleted",
            "once the problem is fixed, and after 90 days at most."]


def _built(build: Mapping[str, Any]) -> list[str]:
    now = {"os": platform.platform(), "python": platform.python_version()}
    system = build.get("system", now)
    code = build["code"] if build else version.current().as_dict()
    when = [f"  built: {build['started']} in {build.get('seconds', 0)} s"] if build.get("started") else []
    if build.get("status") == "running":
        when += ["  the build did not finish: it was stopped, or it is still going"]
    return ["Version", "", f"  code: {code['label']}" + ("" if code["pinned"] else " (not on GitHub)"),
            *(f"  {k}: {v}" for k, v in system.items()), *when]


def _wired(folder: Path) -> list[str]:
    """What the family has of each kind of data, which says why steps were
    skipped: how many files family.toml names, or that they are only
    received or not there, and then what that kind takes. No name of a
    file: that is the family's."""
    from sg import check
    out = []
    for key, holding in check.look(folder).holdings.items():
        said = {"wired": f"{len(holding.files)} wired", "none": "none",
                "received": f"{len(holding.files)} received, not wired yet",
                "lost": f"{len(holding.files)} named in the settings, not found"}[holding.state]
        # What the kind takes, where it is not wired: three raw kits of two
        # sisters are not what phasing wants, and "not wired yet" alone
        # reads as a fault in the setup rather than as what it is.
        want = "" if holding.state == "wired" else f" — {check.KINDS[key].get}"
        out.append(f"{check.KINDS[key].what}: {said}{want}")
    return out


WIDTH = 78                # the report is read as an email, often on a phone


def _section(title: str, lines: Sequence[str]) -> list[str]:
    """The section, each line wrapped, a continuation indented under it."""
    wrapped = [out for ln in lines or ["none"]
               for out in textwrap.fill(ln, WIDTH, initial_indent="  ",
                                        subsequent_indent="      ").split("\n")]
    return [title, "", *wrapped]


def _step_lines(build: Mapping[str, Any], problems: Sequence[Problem]) -> list[str]:
    if not build:
        return ["the pipeline has not been run here"]
    by: dict[str, list[str]] = defaultdict(list)
    for s in build["steps"]:
        by[s["status"]].append(s["name"])
    return [f"{status}: {', '.join(names)}" for status, names in by.items()] + \
           _why_skipped(build) + \
           [f"[{p.fingerprint}] {p.what}" for p in problems]


def _skipped(build: Mapping[str, Any]) -> dict[str, list[str]]:
    """The steps skipped for want of something, by the reason each gives: a
    step's own words (status.skip) or the pipeline's, both the code's, so
    they are kept as they are but for a name or a number in them (plain).
    Those skipped because their output still holds say nothing here."""
    out: dict[str, list[str]] = defaultdict(list)
    for s in build["steps"]:
        said = s.get("reason", "")
        if s["status"] == "skipped" and said and not said.startswith(pipeline.UNCHANGED):
            out[plain(said).rstrip(".")].append(s["name"])
    return out


def _why_skipped(build: Mapping[str, Any]) -> list[str]:
    """Why each step was skipped: what it lacks, not only that it did not
    run. Nothing for those skipped because their output still holds."""
    return [f"  {', '.join(names)}: {why}" for why, names in _skipped(build).items()]


def _file_lines(problems: Sequence[Problem]) -> list[str]:
    """Each form of file; those after the first DESCRIBED by one line."""
    out = []
    for i, p in enumerate(problems):
        out += [f"[{p.fingerprint}] {p.what}" + (f" ({p.count} files)" if p.count > 1 else ""),
                *(f"    {ln}" for ln in p.looks if i < DESCRIBED)]
    return out


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(prog="sg report", description=(__doc__ or "").split("\n\n")[0])
    ap.add_argument("data_dir", type=Path, nargs="?",
                    help="a family's data folder (default: the configured family's)")
    ap.add_argument("--headers", action="store_true",
                    help="show unknown files' column headers in full; read them before sending")
    a = ap.parse_args(argv)
    folder = a.data_dir or Path(config.load()["data_dir"])
    if not folder.is_dir():
        raise SystemExit(f"report: no folder {folder}")
    text = write(folder, a.headers)
    path = folder / "output" / "report.txt"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    print(text)
    print(f"Written to {path}")


if __name__ == "__main__":
    main(sys.argv[1:])
