"""Intake: what is in a family's input/, and a draft of its accession register and family.toml.

Users bring files in every form: renamed, re-saved by Excel, saved as
"Unicode text", zipped (docs/design/distribution.md, section 4). Intake
works out what each one is and drafts the wiring, in steps:

1. unpack: zips, nested ones too, and .gz, in memory, with each file's origin kept;
2. sniff by content: encoding, delimiter, header row, xlsx, GEDCOM;
3. identify through the rule packs' format signatures (rules.py);
   a file no rule identifies is described by its form, with a guess at
   what it resembles that the draft never uses (surprises.py);
4. sort out versions: duplicates by content hash, dates from the content
   or the file name, older exports of a kit as `earlier`, a segment list
   over a panel (MyHeritage's one-to-many download, an FTDNA chromosome-
   browser file named with a label) as `partial`, a filtered match list as `subset`;
   every AutoCluster run is used, its web page kept `beside` it;
5. draft notes/accessions.toml and family.toml, and the readable copies
   (UTF-8, comma-separated) of files the readers can't read as they are.

    sg intake DATA_DIR            # the draft, on screen; writes nothing
    sg intake DATA_DIR --write    # also writes it, but never over a file

Intake never changes input/. Without --write it writes nothing at all;
with it, it writes the readable copies to cache/intake/ and each draft
whose file is not there yet; an existing register or family.toml is left
as it is and the difference shown. The tool's page: intake(1).
"""
from __future__ import annotations

import argparse
import codecs
import csv
import datetime
import difflib
import gzip
import hashlib
import io
import json
import re
import sys
import unicodedata
import zipfile
import zlib
from collections import Counter, defaultdict
from collections.abc import Callable, Iterable, Iterator, Mapping, Sequence
from dataclasses import dataclass, field, replace
from pathlib import Path, PurePosixPath
from typing import Literal, NamedTuple

from sg.common import identity, rules
from sg.readers import surprises
from sg.readers.myheritage_io import xlsx_rows

# Unpacking limits: nesting, one member's size and all members together.
MAX_DEPTH = 3
LABEL = 40                           # characters of a folder's or zip's name shown
MAX_MEMBER = 200 * 2**20
MAX_TOTAL = 1024 * 2**20
_HEADER_ROWS = 10           # a header is looked for among a table's first rows
_HEAD_LINES = 40            # a text's first lines, for a line rule (as rules.match)
# The register's spelling of a pack's platform (accessions.toml, kits.py).
PLATFORM = {"FamilyTreeDNA": "FTDNA", "MyHeritage": "MyHeritage"}
# Rules whose readers take an xlsx as it is (ftdna_io._table, myheritage_io.read_match_list).
XLSX_READ = {"ftdna-segments", "myheritage-match-list"}
_FTDNA_NAME = re.compile(r"^([^_\s]+)_(Chromosome_Browser_Results|Family_Finder_Matches)_")
# a chromosome-browser download over a panel, labelled after its date:
# "B000001_Chromosome_Browser_Results_20260108 - paternal - 3"
_FTDNA_PANEL = re.compile(r"^[^_\s]+_Chromosome_Browser_Results_\d{8}\s+-\s+(.+)$")
_PAGE = re.compile(r"(?:\s+-)?\s+\d{1,3}$")     # "... - 3", "... 6": one page of a panel
# a panel filtered to those a match shares with, as the user labelled it:
# "... - gem med Anna Exempel", "... - in common with Anna Example"
_FILTERED = re.compile(r"\b(?:gem(?:ensam(?:ma|t)?)?\s+med|delade?\s+med|icw"
                       r"|(?:in\s+)?common\s+with|shared\s+with)\s+(.+)$", re.I)
# "Anna Example AutoClusters - MH-AB1234 - March 05 2026": the donor, the day
_AUTOCLUSTER = re.compile(r"^(.+?) AutoClusters?\b(?:.* - (\w+ \d\d? \d{4})\b)?")
_MH_ID = re.compile(r"[0-9A-Z-]{36}", re.I)     # a match in an AutoCluster table (identity.MH_PAIR, less "D-")
_NAME_DATE = re.compile(r"(?<!\d)(20\d\d)-?(\d\d)-?(\d\d)(?!\d)")
_DECIMAL_COMMA = re.compile(r"^-?\d+,\d{1,2}$")    # "12,5"; "1,234" may be thousands

Sort = Literal["text", "xlsx", "pdf", "html", "binary"]
Role = Literal["newest", "earlier", "older", "partial", "subset", "duplicate", "beside", "unread"]


@dataclass
class Found:
    """A file received, perhaps from inside a zip: its bytes and where it came from."""
    origin: str                      # "input/export.zip / DNA/segments.csv"
    name: str                        # the file's own name
    data: bytes
    time: datetime.date | None       # the file's (or zip entry's) time
    top: bool                        # directly in input/

    @property
    def path(self) -> str | None:
        """Its path in input/, by which a reader can name it; None inside a zip."""
        rel = self.origin.removeprefix("input/")
        return None if " / " in rel else rel

    @property
    def around(self) -> list[str]:
        """The folders and zips it lies in, outermost first."""
        *zips, last = self.origin.removeprefix("input/").split(" / ")
        return [part for z in zips for part in PurePosixPath(z).parts] + list(PurePosixPath(last).parts[:-1])

    @property
    def label(self) -> str:
        """Its name after the folder or zip it lies in, which may be all that
        tells it from another ("anna.zip / AncestryDNA.txt"); a long one cut
        in the middle, … for those further out."""
        if not self.around:
            return self.name
        *outer, near = self.around
        near = near if len(near) <= LABEL else f"{near[:LABEL // 2]}…{near[-LABEL // 2 + 1:]}"
        return f"{'… / ' if outer else ''}{near} / {self.name}"


@dataclass
class Shape:
    """What a file is, by its content."""
    sort: Sort
    encoding: str | None = None
    delimiter: str | None = None
    header_row: int = 0
    damaged: bool = False            # bytes that don't decode, read as U+FFFD
    rows: list[list[str]] = field(default_factory=list)   # a table's rows, header first
    lines: list[str] = field(default_factory=list)        # a text's first lines

    @property
    def headers(self) -> list[str]:
        return self.rows[0] if self.rows else []


@dataclass
class Item:
    """A received file, sniffed and identified, with its place in the draft."""
    found: Found
    shape: Shape
    sha: str
    rule: rules.Rule | None = None
    score: float = 0.0
    nearest: str | None = None       # the closest rule, when none identifies the file
    kit: str | None = None           # the donor's kit, as the file says it
    donor: str | None = None         # the donor's name, as the file says it
    date: datetime.date | None = None
    date_from: str = ""
    role: Role = "unread"
    copy_of: str | None = None       # the duplicate's original, the subset's whole list, or
                                     # the run a page lies beside
    target: str = ""                 # the name the draft uses, in the data folder
    copy: str | None = None          # cache/intake/<name>, when the reader needs a copy

    @property
    def kind(self) -> str | None:
        """The kind of data, when a rule identifies the file."""
        return self.rule.data_kind if self.rule else None

    @property
    def partial(self) -> bool:
        """A segment list over a panel: MyHeritage's one-to-many
        download (no match ID column), or an FTDNA chromosome-browser file
        the user labelled after its date."""
        if self.rule is None:
            return False
        if self.rule.id == "myheritage-segments":
            return not any(self.rule.field(h) == "pair_id" for h in self.shape.headers)
        return self.rule.id == "ftdna-segments" and _FTDNA_PANEL.match(self._stem) is not None

    @property
    def panel(self) -> str:
        """A partial file's panel: its label (FTDNA) or name, less a page
        number, so the pages of one panel go together."""
        m = _FTDNA_PANEL.match(self._stem)
        return _PAGE.sub("", m.group(1) if m else self._stem)

    @property
    def filtered_on(self) -> str | None:
        """The match a panel was filtered on, when the user's label says so
        ("- gem med Anna Exempel", "- in common with Anna Example"). Such a
        panel is also a shared-match list: everyone in it shares DNA with
        that person. The name is theirs to confirm (start(1)), since only
        the match list says how the company spells it."""
        m = _FILTERED.search(self.panel) if self.partial else None
        return m.group(1).strip(" -") if m else None

    @property
    def _stem(self) -> str:
        return PurePosixPath(self.found.name).stem


# ---- 1. unpack -------------------------------------------------------------


def unpack(input_dir: Path) -> Iterator[Found]:
    """Every file under input/, zips (nested ones too) and .gz opened, in name order;
    hidden files and macOS's __MACOSX folders left out."""
    total = 0
    for p in sorted(input_dir.rglob("*")):
        rel = p.relative_to(input_dir)
        if not p.is_file() or _hidden(rel.parts):
            continue
        found = Found(f"input/{rel.as_posix()}", p.name, p.read_bytes(),
                      datetime.date.fromtimestamp(p.stat().st_mtime), top=len(rel.parts) == 1)
        for f in _open(found, 0):
            total += len(f.data)
            if total > MAX_TOTAL:
                raise SystemExit(f"intake: more than {MAX_TOTAL >> 20} MB unpacked; "
                                 "unzip the largest archives by hand and try again")
            yield f


def _open(found: Found, depth: int) -> Iterator[Found]:
    """A file, a .gz's content, or the files of a zip (not an xlsx) within the limits."""
    if found.data[:2] == b"\x1f\x8b":
        yield _gunzip(found)
        return
    if not zipfile.is_zipfile(io.BytesIO(found.data)) or _is_xlsx(found.data):
        yield found
        return
    if depth >= MAX_DEPTH:
        raise SystemExit(f"intake: {found.origin}: zips nested deeper than {MAX_DEPTH}")
    with zipfile.ZipFile(io.BytesIO(found.data)) as z:
        for info in z.infolist():
            path = PurePosixPath(info.filename)
            if path.is_absolute() or ".." in path.parts:
                raise SystemExit(f"intake: {found.origin}: refused member {info.filename!r} "
                                 "(a path that leaves the folder)")
            if info.is_dir() or _hidden(path.parts):
                continue
            if info.file_size > MAX_MEMBER:
                raise SystemExit(f"intake: {found.origin} / {info.filename}: larger than "
                                 f"{MAX_MEMBER >> 20} MB")
            member = Found(f"{found.origin} / {info.filename}", path.name, z.read(info),
                           datetime.date(*info.date_time[:3]), top=False)
            yield from _open(member, depth + 1)


def _gunzip(found: Found) -> Found:
    """The file with its content unpacked, under its own name; as it is when damaged."""
    try:
        with gzip.open(io.BytesIO(found.data)) as f:
            data = f.read(MAX_MEMBER + 1)
    except (OSError, EOFError, zlib.error):
        return found
    if len(data) > MAX_MEMBER:
        raise SystemExit(f"intake: {found.origin}: larger than {MAX_MEMBER >> 20} MB")
    return replace(found, data=data)


def _hidden(parts: Sequence[str]) -> bool:
    return any(p.startswith(".") or p == "__MACOSX" for p in parts)


def _is_xlsx(data: bytes) -> bool:
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        return "xl/workbook.xml" in z.namelist()


# ---- 2. sniff --------------------------------------------------------------


def sniff(data: bytes, known: Callable[[list[str]], bool] = lambda head: False) -> Shape:
    """A file's shape from its content: an xlsx's first sheet, a text's
    encoding, and a table's delimiter and rows. known: whether a text's
    first lines say what it is, so that its rows aren't read (a raw kit's
    are over half a million)."""
    if data[:4] == b"PK\x03\x04" and _is_xlsx(data):
        return Shape("xlsx", rows=[[c.strip() for c in r] for r in xlsx_rows(io.BytesIO(data))])
    if data[:5] == b"%PDF-":
        return Shape("pdf")
    encoding = _encoding(data)
    if encoding is None:
        return Shape("binary")
    try:
        text, damaged = data.decode(encoding), False
    except UnicodeDecodeError:          # a BOM, then bytes that don't decode
        text, damaged = data.decode(encoding, errors="replace"), True
    lines = text.splitlines()
    head = text[:2000].lstrip().lower()
    if head.startswith(("<!doctype html", "<html")) or "mime-version:" in head[:200]:
        return Shape("html", encoding)
    shape = Shape("text", encoding, damaged=damaged, lines=lines[:_HEAD_LINES])
    if any(ln.strip() for ln in lines[:1]) and not lines[0].lstrip("﻿").startswith("0 HEAD") \
            and not known(shape.lines):
        shape.delimiter = _delimiter(lines[:_HEADER_ROWS])
        if shape.delimiter:
            try:
                shape.rows = [[c.strip() for c in r]
                              for r in csv.reader(io.StringIO(text), delimiter=shape.delimiter)]
            except csv.Error:            # a field over csv's limit: not a table
                shape.delimiter = None
    return shape


def _encoding(data: bytes) -> str | None:
    """utf-8-sig, utf-16 (with a BOM, or none: every other byte zero and the rest text),
    utf-8 or cp1252; None for a binary file."""
    if data.startswith(codecs.BOM_UTF8):
        return "utf-8-sig"
    if data.startswith((codecs.BOM_UTF16_LE, codecs.BOM_UTF16_BE)):
        return "utf-16"
    sample = data[:4000]
    if sample and sample[1::2].count(0) > 0.9 * len(sample[1::2]) and _utf16_text(sample):
        return "utf-16-le"
    if b"\x00" in sample:
        return None
    try:
        data.decode("utf-8")
        return "utf-8"
    except UnicodeDecodeError:
        return "cp1252"


def _utf16_text(sample: bytes) -> bool:
    """Whether BOM-less bytes read as UTF-16 text: printable but for line ends
    and tabs (an image's zero bytes don't make it text)."""
    text = sample[: len(sample) // 2 * 2].decode("utf-16-le", errors="replace")
    return all(c.isprintable() or c in "\r\n\t" for c in text)


def _delimiter(lines: Sequence[str]) -> str | None:
    """The delimiter its first lines most often agree on: comma, semicolon or tab."""
    best, count = None, 0
    for d in ",;\t":
        n = Counter(len(next(csv.reader([ln[:10000]], delimiter=d))) for ln in lines if ln.strip())
        width, times = n.most_common(1)[0] if n else (1, 0)
        if width > 1 and times > count:
            best, count = d, times
    return best


# ---- 3. identify -----------------------------------------------------------


def identify(item: Item, packs: rules.Packs) -> None:
    """The rule the file is, and its header row: the first of a table's
    first rows that a rule identifies (a title line may come first)."""
    s = item.shape
    if s.sort == "text" and not s.delimiter:
        _take(item, packs.identify(lines=s.lines))
        return
    for i, row in enumerate(s.rows[:_HEADER_ROWS]):
        ms = packs.identify(headers=row)
        if rules.best_of(ms):
            s.rows, s.header_row = s.rows[i:], i
            _take(item, ms)
            return
    if s.rows:
        _take(item, packs.identify(headers=s.rows[0]))


def _take(item: Item, ms: Sequence[rules.Match]) -> None:
    rule = rules.best_of(ms)
    if rule and rule.id == "autocluster" and not _myheritage_run(item.shape.rows):
        item.nearest, item.score = rule.id, ms[0].score
    elif rule:
        item.rule, item.score = rule, ms[0].score
    elif ms:
        item.nearest, item.score = ms[0].rule.id, ms[0].score


def _myheritage_run(rows: Sequence[Sequence[str]]) -> bool:
    """Whether an AutoCluster table's first match has a MyHeritage ID:
    another company's run may have the same headers."""
    at = [h.casefold() for h in rows[0]].index("identifier")
    return len(rows) > 1 and at < len(rows[1]) and _MH_ID.fullmatch(rows[1][at]) is not None


# ---- 4. versions -----------------------------------------------------------


def describe(item: Item) -> None:
    """The donor's kit and name, and the date, from the content or the
    file name, else the file's time."""
    rule, rows = item.rule, item.shape.rows
    if rule is None:
        return
    fields = [rule.field(h) for h in rows[0]] if rows else []
    col = {f: i for i, f in enumerate(fields) if f}

    def values(f: str) -> list[str]:
        return [r[col[f]] for r in rows[1:] if col[f] < len(r) and r[col[f]].strip()] if f in col else []

    if m := _FTDNA_NAME.match(item.found.name):
        item.kit = m.group(1)
    if ids := [d for v in values("pair_id") if (d := identity.mh_pair(v)[0])]:
        item.kit = Counter(ids).most_common(1)[0][0]
    if names := values("name"):
        item.donor = Counter(names).most_common(1)[0][0]
    if rule.id == "autocluster" and (m := _AUTOCLUSTER.match(item.found.name)):
        item.donor = m.group(1)
    for when, where in ((_content_date(item, values), "content"),
                        (_name_date(item.found.name), "file name"),
                        (item.found.time, "file time")):
        if when:
            item.date, item.date_from = when, where
            return


def _content_date(item: Item, values) -> datetime.date | None:
    """The latest match date of a match list, or a GEDCOM head's DATE."""
    if item.rule and item.rule.data_kind == "tree":
        for ln in item.shape.lines[1:]:
            if ln.startswith("0 "):
                break
            if ln.startswith("1 DATE "):
                return _day(ln[7:])
        return None
    days = [d for v in values("Match Date") + values("match_date") if (d := _day(v))]
    return max(days, default=None)


def _day(text: str) -> datetime.date | None:
    text = text.strip()
    for fmt in ("%Y-%m-%d", "%d %b %Y", "%m/%d/%Y", "%d.%m.%Y", "%Y-%m-%d %H:%M:%S", "%B %d %Y"):
        try:
            return datetime.datetime.strptime(text, fmt).date()
        except ValueError:
            pass
    return None


def _name_date(name: str) -> datetime.date | None:
    if (run := _AUTOCLUSTER.match(name)) and run.group(2):
        return _day(run.group(2))
    m = _NAME_DATE.search(name)
    try:
        return datetime.date(*map(int, m.groups())) if m else None
    except ValueError:
        return None


def join_runs(items: Sequence[Item]) -> None:
    """An AutoCluster run says its donor in the file's name only: it goes
    with the one MyHeritage kit whose files name the same donor, under the
    name they give ("Anna* Example")."""
    named: dict[str, dict[str, str]] = defaultdict(dict)      # name -> kit -> the name as given
    for it in items:
        if it.rule and it.rule.platform == "MyHeritage" and it.kit and it.donor:
            named[slug(it.donor)][it.kit] = it.donor
    for it in items:
        if it.kind == "shared matches" and it.donor and len(kit := named[slug(it.donor)]) == 1:
            it.kit, it.donor = next(iter(kit.items()))


def _pages(items: Sequence[Item]) -> None:
    """What came with each AutoCluster run, whose table is enough: its web
    page, by the same name, read only for which cM the run took in
    (icw_io.autocluster_window), and its ReadMe.pdf, not read."""
    runs = {str(PurePosixPath(it.found.origin).with_suffix("")): it for it in items
            if it.kind == "shared matches" and it.role != "duplicate"}
    for it in items:
        run = runs.get(str(PurePosixPath(it.found.origin).with_suffix("")))
        if run and it.shape.sort == "html" and it.role != "duplicate":
            it.role, it.copy_of = "beside", run.found.origin
            it.copy = str(PurePosixPath(run.copy).with_suffix(".html")) if run.copy else None
    folders = {str(PurePosixPath(stem).parent): run for stem, run in runs.items()}
    for it in items:
        path = PurePosixPath(it.found.origin)
        if it.found.name.lower() == "readme.pdf" and str(path.parent) in folders and it.role != "duplicate":
            it.role, it.copy_of = "beside", folders[str(path.parent)].found.origin


def versions(items: Sequence[Item]) -> None:
    """Duplicates by content hash; then, per kit and kind of data, the
    newest export and the ones before it. One-to-many downloads are
    `partial`: each panel an accession of its own. A filtered view of a
    match list downloaded the same day is a `subset` (FTDNA's paternal
    side). Every AutoCluster run counts: the match graph weighs what one
    reports against what the others could see. Of identical files, the one in
    input/ itself with the shortest name is the original."""
    same: dict[str, list[Item]] = defaultdict(list)
    for it in items:
        same[it.sha].append(it)
    for copies in same.values():         # the original: in input/ itself, the shortest name
        first = min(copies, key=lambda it: (not it.found.top, len(it.found.origin), it.found.origin))
        for it in copies:
            if it is not first:
                it.role, it.copy_of = "duplicate", first.found.origin
    for group in kits(items).values():
        _subsets([it for it in group if it.kind == "match list"])
        for kind in ("segment list", "match list", "tree", "raw kit"):
            line = sorted((it for it in group if it.kind == kind and not it.partial
                           and it.role != "subset"),
                          key=lambda it: it.date or datetime.date.min, reverse=True)
            for i, it in enumerate(line):
                it.role = "newest" if i == 0 else "earlier" if i == 1 else "older"
        for it in group:
            if it.partial:
                it.role = "partial"
            elif it.kind == "shared matches":
                it.role = "newest"


def _subsets(lists: Sequence[Item]) -> None:
    """Mark each match list that is a filtered view of another: at most half
    its size, from the same day's download (the day in its name, else its
    file time), and nine in ten of its matches in it. Not every row: a
    match edited or added between the two downloads differs."""
    def day(it: Item) -> datetime.date | None:
        return _name_date(it.found.name) or it.found.time
    names = {id(it): _match_names(it) for it in lists}
    for it in lists:
        mine = names[id(it)]
        whole = [o for o in lists if o is not it and day(o) == day(it)
                 and 2 * len(mine) <= len(names[id(o)]) and len(mine & names[id(o)]) >= 0.9 * len(mine)]
        if whole and mine:
            it.role, it.copy_of = "subset", max(whole, key=lambda o: len(names[id(o)])).found.origin


def _match_names(it: Item) -> set[str]:
    """A match list's matches by its first column: FTDNA's full name,
    MyHeritage's match ID."""
    return {r[0] for r in it.shape.rows[it.shape.header_row + 1:] if r and r[0]}


def kits(items: Iterable[Item]) -> dict[tuple[str, str], list[Item]]:
    """Identified files that aren't duplicates, by (platform, donor): the
    kit, else the donor's name, else the file on its own. Trees go together."""
    out: dict[tuple[str, str], list[Item]] = defaultdict(list)
    for it in items:
        if it.rule is None or it.role == "duplicate":
            continue
        who = "tree" if it.kind == "tree" else it.kit or it.donor or it.found.origin
        out[(it.rule.platform or "", who)].append(it)
    return out


# ---- 5. draft --------------------------------------------------------------


def place(items: Sequence[Item]) -> None:
    """The name each used file goes by in the draft: its own, in input/, when
    the reader takes it as it is; else a readable copy in cache/intake/."""
    taken: set[str] = set()
    for it in items:
        if it.rule is None or it.role in ("duplicate", "subset"):
            continue
        if it.found.path and _readable(it):
            it.target = it.found.path
            continue
        suffix = ".ged" if it.kind == "tree" else ".csv"
        stem, n = PurePosixPath(re.sub(r"(?i)\.gz$", "", it.found.name)).stem, 1
        if it.kind == "raw kit":       # by its zip too: a number would move when another zip comes
            stem = _raw_stem(it)
        name = stem + suffix
        while name in taken:
            n += 1
            name = f"{stem}-{n}{suffix}"
        taken.add(name)
        it.copy, it.target = f"cache/intake/{name}", f"intake/{name}"
    _pages(items)


def _raw_stem(it: Item) -> str:
    """A raw kit's name without endings, after its zip's or folder's:
    AncestryDNA calls every kit AncestryDNA.txt."""
    parts = [*it.found.around[-1:], re.sub(r"(?i)\.gz$", "", it.found.name)]
    return " ".join(re.sub(r"(?i)\.(zip|txt|csv)$", "", p) for p in parts)


def _readable(it: Item) -> bool:
    """Whether the rule's reader takes the file as it is: UTF-8 and comma-
    separated from the first line, or an xlsx its reader reads."""
    s, rule = it.shape, it.rule
    assert rule is not None
    utf8 = s.encoding in ("utf-8", "utf-8-sig")
    if rule.data_kind == "raw kit":
        return utf8                    # load_raw takes any separator, comments and .gz
    if it.found.name.lower().endswith(".gz"):
        return False
    if s.sort == "xlsx":
        return rule.id in XLSX_READ and s.header_row == 0
    if rule.data_kind == "tree":
        return utf8                    # gedcom_io keeps bytes that don't decode
    return utf8 and not s.damaged and s.delimiter == "," and s.header_row == 0 and it.found.name.lower().endswith(".csv")


def readable_copy(it: Item) -> bytes:
    """The file as its reader wants it: UTF-8; a table comma-separated from
    its header on, the header as wide as its widest row (but an AutoCluster
    table's own: the names listed below it are no columns); where commas don't separate, decimal commas (Excel in
    a Swedish locale) with one or two decimals as points."""
    s = it.shape
    if it.role == "beside":
        return it.found.data
    if s.sort == "text" and not s.delimiter:
        return it.found.data.decode(s.encoding or "utf-8", errors="replace").lstrip("﻿").encode("utf-8")
    point = s.delimiter != ","
    out = io.StringIO()
    w = csv.writer(out, lineterminator="\n")
    table = s.rows[:1] if it.kind == "shared matches" else s.rows
    width = max(map(len, table), default=0)         # rows wider than the header (a stray
    header = s.rows[0] + [""] * (width - len(s.rows[0])) if s.rows else []   # field) get blank headers
    for row in [header, *s.rows[1:]]:
        w.writerow([] if not any(row) else [c.replace(",", ".") if point and _DECIMAL_COMMA.match(c) else c for c in row])
    return out.getvalue().encode("utf-8")


def subject(group: Sequence[Item]) -> str:
    """A subject id for a kit, until the user says whose it is: the donor's
    name as a slug, else the kit."""
    donor = next((it.donor for it in group if it.donor), None)
    kit = next((it.kit for it in group if it.kit), None)
    if donor:
        return slug(donor)
    if kit:
        return slug(f"kit-{kit}")
    first = group[0]
    return slug(_raw_stem(first) if first.kind == "raw kit" else PurePosixPath(first.found.name).stem)


def slug(text: str) -> str:
    ascii_ = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode()
    return re.sub(r"[^A-Za-z0-9]+", "-", ascii_).strip("-").lower() or "unknown"


def _q(value: str) -> str:
    """A TOML basic string."""
    return json.dumps(value, ensure_ascii=False)


def draft_register(items: Sequence[Item], today: datetime.date,
                   answers: Answers | None = None) -> str:
    """notes/accessions.toml: one [[segment_exports]] per kit's newest
    segment list (its match list and earlier export beside it), and one per
    panel, its pages as a list of files; one [[icw]] per AutoCluster run
    and per panel filtered to one match."""
    out = [f"# The accession register, drafted by sg intake on {today} (intake(1)).",
           "# Review it: each subject is a guess, named from the file; say whose kit",
           "# it is in family.toml's [people]."]
    partial: list[str] = []
    runs: list[str] = []
    for (platform, _), group in sorted(kits(items).items()):
        if platform not in PLATFORM:
            continue
        subj = subject(group)
        newest = {it.kind: it for it in group if it.role == "newest"}
        earlier = [it for it in group if it.role in ("earlier", "older")
                   and it.kind == "segment list"]
        segs, mlist = newest.get("segment list"), newest.get("match list")
        if segs:
            out += ["", *_entry(platform, subj, segs, mlist, earlier)]
        elif mlist:
            out += ["", f"# {mlist.found.origin}: a {platform} match list without a segment list;",
                    "# the register lists a match list with its segment list (match_list = ...)."]
        out += [f"# not used: {it.found.origin}, part of {it.copy_of} (the same day's download)"
                for it in group if it.role == "subset"]
        for it in sorted((it for it in group if it.kind == "shared matches"),
                         key=lambda it: it.date or datetime.date.min):
            runs += ["", *_run(platform, subj, it)]
        panels: dict[str, list[Item]] = defaultdict(list)
        for it in group:
            if it.partial:
                panels[it.panel].append(it)
        for name, pages in panels.items():
            partial += ["", *_panel(platform, subj, name, pages)]
            focal = _focal(name, pages, answers)
            if focal:
                runs += ["", *_filtered(platform, subj, focal, pages)]
    return "\n".join(out + partial + runs) + "\n"


def _focal(panel: str, pages: Sequence[Item], answers: Answers | None) -> str | None:
    """Whom a panel was filtered on: the name the user confirmed in
    start(1), else the one its label gives. An answer of None is their
    "no, it isn't that"; intake alone (no answers) goes by the label."""
    told = next((it.filtered_on for it in pages if it.filtered_on), None)
    return answers.filters.get(panel, told) if answers else told


def _filtered(platform: str, subj: str, focal: str, pages: Sequence[Item]) -> list[str]:
    """A panel filtered to one match is a shared-match list too: it says
    that everyone in it shares DNA with that match (icw_io, kind
    "segments"). The segments themselves stay in [[segment_exports]]."""
    return ["[[icw]]", 'kind = "segments"', f"platform = {_q(PLATFORM[platform])}",
            f"subject = {_q(subj)}", f"focal = {_q(focal)}",
            f"file = {_files(pages)}",
            "# everyone here shares DNA with that match; the name is as the",
            "# file says it, and must be as the match list spells it"]


def _run(platform: str, subj: str, it: Item) -> list[str]:
    """One AutoCluster run's entry; its day is in the file's name (kits.py)."""
    return ["[[icw]]", 'kind = "autocluster"', f"platform = {_q(PLATFORM[platform])}",
            f"subject = {_q(subj)}", f"file = {_q(it.target)}",
            *([f"# from {it.found.origin}"] if it.copy else [])]


def _panel(platform: str, subj: str, name: str, pages: Sequence[Item]) -> list[str]:
    """One panel's entry: a file, or its pages as a list, in its own
    group so that panels of one kit aren't read as siblings."""
    pages = sorted(pages, key=lambda it: _page_order(it.found.name))
    last = max(pages, key=lambda it: it.date or datetime.date.min)
    out = ["[[segment_exports]]", f"platform = {_q(PLATFORM[platform])}",
           f"subject = {_q(subj)}", f"file = {_files(pages)}",
           f"date = {_q(str(last.date))}{_from(last)}",
           "partial = true              # the matches selected in the browser only",
           f"group = {_q(f'{PLATFORM[platform]} ({name})')}"]
    return out + [f"# from {it.found.origin}" for it in pages if it.found.origin != f"input/{it.target}"]


def _files(pages: Sequence[Item]) -> str:
    """A panel's pages: one file, or a TOML list in page order."""
    pages = sorted(pages, key=lambda it: _page_order(it.found.name))
    return _q(pages[0].target) if len(pages) == 1 else \
        "[\n" + "".join(f"    {_q(it.target)},\n" for it in pages) + "]"


def _page_order(name: str) -> tuple[str, int]:
    """Pages in number order: 2 before 10."""
    m = re.search(r"(\d{1,3})\D*$", name)
    return (name[:m.start()], int(m.group(1))) if m else (name, 0)


def _entry(platform: str, subj: str, segs: Item, mlist: Item | None,
           earlier: Sequence[Item]) -> list[str]:
    who = f"the file names the donor {segs.donor!r}" if segs.donor else \
        f"kit {segs.kit}" if segs.kit else "the file doesn't say whose"
    out = ["[[segment_exports]]", f"platform = {_q(PLATFORM[platform])}",
           f"subject = {_q(subj)}          # whose kit? {who}"]
    if _by_kit(segs, mlist):
        out += [f"kit = {_q(segs.kit or '')}              # the newest {segs.kit}_* exports in input/"]
    else:
        out += [f"file = {_q(segs.target)}", f"date = {_q(str(segs.date))}{_from(segs)}"]
        if mlist:
            out += [f"match_list = {_q(mlist.target)}"]
            if mlist.date != segs.date:
                out += [f"match_list_date = {_q(str(mlist.date))}{_from(mlist)}"]
        if earlier:
            e = earlier[0]
            out += [f"earlier = {{ file = {_q(e.target)}, date = {_q(str(e.date))} }}{_from(e)}"]
            out += [f"# older still, not used: {o.target} ({o.date})" for o in earlier[1:]]
    used = [segs, *([mlist] if mlist else []), *earlier[:1]]
    out += [f"# from {it.found.origin}" for it in used if it.found.origin != f"input/{it.target}"]
    return out


def _by_kit(segs: Item, mlist: Item | None) -> bool:
    """An FTDNA kit the reader finds by its number: both exports under
    their own names in input/, the match list's carrying its date."""
    return (segs.kit is not None and mlist is not None and mlist.kit == segs.kit
            and segs.found.top and mlist.found.top
            and segs.rule is not None and segs.rule.platform == "FamilyTreeDNA"
            and all(it.copy is None and _FTDNA_NAME.match(it.found.name) for it in (segs, mlist))
            and re.search(r"\d{4}-\d\d-\d\d", mlist.found.name) is not None)


def _from(it: Item) -> str:
    if it.date_from == "file time":
        return "   # TODO: check; only the file's time says so"
    return f"   # date from the {it.date_from}" if it.date_from != "content" else ""


class Person(NamedTuple):
    """Someone in a GEDCOM file, as far as telling them apart and finding
    their mother and full siblings takes."""
    id: str
    name: str
    sex: str = ""
    born: str = ""                   # the year
    child_in: str = ""               # the family they were born in
    spouse_in: tuple[str, ...] = ()


@dataclass
class Answers:
    """What only the user knows, when they were asked (sg start): then the
    draft has nothing left to fill in."""
    start: Person | None = None                                      # whom the tree starts from
    linked: dict[str, Person | None] = field(default_factory=dict)   # donor's name -> in the tree
    filters: dict[str, str | None] = field(default_factory=dict)     # panel -> the match it holds, or None


def draft_family(items: Sequence[Item], today: datetime.date, answers: Answers | None = None) -> str:
    """family.toml: the data folder, a person per kit and the newest tree;
    what only the user knows is marked TODO, or is in the answers."""
    out = [f"# family.toml, drafted by sg intake on {today} (intake(1)). Fill in what",
           "# is marked TODO; examples/family.example.toml explains every section."] if answers is None else []
    out += ['data_dir = "."                 # this folder',
            'owner = ""                     # ' + ("TODO: your name" if answers is None else "your name, if you like")]
    donors = donor_items(items)
    roles = family_roles(donors, answers) if answers else {}
    children, mother = sibling_kits(items, roles)
    tree = newest_tree(items)
    in_tree = tree_people(tree) if tree else []
    for subj, it in donors.items():
        out += ["", f"[people.{subj}]",
                f"name = {_q(it.donor or subj)}" + ("" if it.donor or answers else "   # TODO: whose kit?")]
        if answers is not None:
            person = answers.linked.get(it.donor or "")
            out += [f"mh = {_q(person.id)}                  # {person.name}, in the tree"] if person else []
            out += [f"sex = {_q(person.sex)}"] if person and person.sex in ("F", "M") else []
            out += [f"role = {_q(roles[subj])}"] if subj in roles else []
            raw = raw_kit(items, subj)
            if raw and raw is not mother and raw not in children.values():
                out += [f"raw_kit = {_q(raw.target)}   # not used: phasing takes three full siblings, and their mother"]
            continue
        if person := by_name(in_tree, it.donor):
            out += [f"mh = {_q(person.id)}                  # this person in the tree, by name; TODO: check"]
        out += ['# sex = "F"                    # TODO: "F" or "M"',
                '# role = "child"               # TODO: "child" (a sibling set) or "mother"; or leave out']
    if tree:
        out += ["", "[gedcom]", f"file = {_q(tree.target)}" + (f"   # from {tree.found.origin}" if tree.copy else "")]
        out += _proband(in_tree, [it.donor for it in donors.values()]) if answers is None else \
            [f"proband = {_q(answers.start.id)}"] if answers.start else []
        older = [it for it in items if it.kind == "tree" and it.role in ("earlier", "older")]
        out += [f"# an older tree, not used: {it.target or it.found.origin} ({it.date})" for it in older]
    if children:
        out += ["", "[raw_kits]"] + ([f"mother = {_q(mother.target)}"] if mother else [])
        out += ["[raw_kits.children]"] + [f"{subj} = {_q(it.target)}" for subj, it in children.items()]
    elif answers is None and (raw := [it for it in items if it.kind == "raw kit" and it.role == "newest"]):
        out += ["", "# TODO: with raw kits of three full siblings, [raw_kits] says whose each is"]
        out += [f"# {it.target}" for it in raw]
    return "\n".join(out) + "\n"


def family_roles(donors: Iterable[str], answers: Answers) -> dict[str, str]:
    """Which donors are the full siblings the tree starts from ("child",
    the one it starts from first) and their mother, by the tree: subject id
    -> role. None when the tree starts from someone else's family, since
    the grandparents are named from its start."""
    people = {slug(name): p for name, p in answers.linked.items() if p}
    start = answers.start
    if start is None or not start.child_in:
        return {}
    kids = [s for s in donors if s in people and people[s].child_in == start.child_in]
    mothers = [s for s in donors if s in people and people[s].sex == "F" and start.child_in in people[s].spouse_in]
    kids.sort(key=lambda s: people[s].id != start.id)
    return dict.fromkeys(kids, "child") | dict.fromkeys(mothers[:1], "mother")


def raw_kit(items: Iterable[Item], subj: str) -> Item | None:
    """A donor's newest raw kit."""
    return next((it for it in items if it.kind == "raw kit" and it.role == "newest" and subject([it]) == subj), None)


def sibling_kits(items: Sequence[Item], roles: Mapping[str, str]) -> tuple[dict[str, Item], Item | None]:
    """What phasing takes: three full siblings' raw kits (the first three,
    as the model is made for three) and their mother's, if she has one;
    nothing with fewer siblings."""
    raw = {s: it for s in roles if (it := raw_kit(items, s))}
    kids = [s for s in raw if roles[s] == "child"][:3]
    if len(kids) < 3:
        return {}, None
    return {s: raw[s] for s in kids}, next((it for s, it in raw.items() if roles[s] == "mother"), None)


def donor_items(items: Sequence[Item]) -> dict[str, Item]:
    """The people whose DNA is here: subject id -> one of their files."""
    out: dict[str, Item] = {}
    for group in donor_groups(items):
        out.setdefault(subject(group), next((it for it in group if it.donor), group[0]))
    return out


def donor_groups(items: Iterable[Item]) -> list[list[Item]]:
    """One tested person's files from one company, or their raw kits, which
    come last: a raw file says nothing of whose it is."""
    groups = sorted(kits(items).items(), key=lambda g: (g[1][0].kind == "raw kit", g[0]))
    return [group for (platform, _), group in groups if platform in PLATFORM or group[0].kind == "raw kit"]


def newest_tree(items: Iterable[Item]) -> Item | None:
    return next((it for it in items if it.kind == "tree" and it.role == "newest"), None)


def tree_people(tree: Item) -> list[Person]:
    """A tree's people in file order."""
    text = tree.found.data.decode(tree.shape.encoding or "utf-8", errors="replace")
    return list(_people(text.splitlines()))


def by_name(people: Sequence[Person], name: str | None) -> Person | None:
    """The one person with this name; None when none or several have it."""
    hits = [p for p in people if name and p.name.casefold() == " ".join(name.split()).casefold()]
    return hits[0] if len(hits) == 1 else None


def _proband(people: Sequence[Person], donors: Iterable[str | None]) -> list[str]:
    """Whom the tree starts from, a guess to check: the first donor found in
    it by name, else the first person in the file."""
    if not people:
        return ['# proband = "@I1@"            # TODO: whom the tree starts from; no person was found in it']
    donor = next((p for d in donors if (p := by_name(people, d))), None)
    who = donor or people[0]
    why = "has a donor's name" if donor else "is the first person in the file"
    return [f"proband = {_q(who.id)}             # TODO: check whom the tree starts from, best someone tested;",
            f"                              # {who.name or 'this one'} {why}"]


def _people(lines: Iterable[str]) -> Iterator[Person]:
    """A GEDCOM's people in file order, by the first name, sex, birth and
    family of birth given (an adoptive or foster family is none)."""
    who, event = None, ""
    for ln in [*lines, "0 TRLR"]:
        level, _, rest = ln.strip().partition(" ")
        tag, _, value = rest.partition(" ")
        if level == "0":
            if who:
                yield who
            who, event = Person(tag, "") if value.strip() == "INDI" else None, ""
        elif who and level == "1":
            event = tag
            if tag == "NAME" and not who.name:
                who = who._replace(name=" ".join(value.replace("/", " ").split()))
            elif tag == "SEX" and not who.sex:
                who = who._replace(sex=value.strip())
            elif tag == "FAMC":
                event = "" if who.child_in else tag
                who = who._replace(child_in=who.child_in or value.strip())
            elif tag == "FAMS":
                who = who._replace(spouse_in=(*who.spouse_in, value.strip()))
        elif who and level == "2" and event == "FAMC" and tag == "PEDI" and value.strip().lower() in ("adopted", "foster"):
            who = who._replace(child_in="")
        elif who and level == "2" and event == "BIRT" and tag == "DATE" and not who.born:
            year = re.search(r"\b\d{4}\b", value)
            who = who._replace(born=year[0] if year else "")


# ---- the run ---------------------------------------------------------------


@dataclass
class Draft:
    items: list[Item]
    register: str
    family: str
    known: list[rules.Rule]          # the formats of the rule packs in use


def run(data_dir: Path, today: datetime.date | None = None) -> Draft:
    """Intake of a data folder's input/: every file sniffed, identified and
    placed, and the two drafts. Writes nothing."""
    today = today or datetime.date.today()
    packs = rules.load([("shipped", rules.SHIPPED), ("local", data_dir / "rules")])

    def by_lines(head: list[str]) -> bool:
        return rules.best_of(packs.identify(lines=head)) is not None
    items = []
    for f in unpack(data_dir / "input"):
        it = Item(f, sniff(f.data, by_lines), hashlib.sha256(f.data).hexdigest())
        identify(it, packs)
        describe(it)
        items.append(it)
    join_runs(items)
    versions(items)
    place(items)
    return Draft(items, draft_register(items, today), draft_family(items, today), packs.rules)


def writes(data_dir: Path, draft: Draft) -> list[tuple[Path, bytes]]:
    """What --write would write: the readable copies, and each draft whose
    file is not there yet."""
    out = [(data_dir / it.copy, readable_copy(it)) for it in draft.items if it.copy]
    for path, text in ((data_dir / "notes" / "accessions.toml", draft.register),
                       (data_dir / "family.toml", draft.family)):
        if not path.exists():
            out.append((path, text.encode("utf-8")))
    return out


def report(data_dir: Path, draft: Draft, write: bool) -> str:
    """What was found, what it is, what will be written and the drafts."""
    out = ["What is in input/:", ""]
    for it in draft.items:
        out += [f"  {it.found.origin}", f"      {_what(it)}"]
    plan = writes(data_dir, draft)
    out += ["", "Written by --write:" if not write else "Written:", ""]
    out += [f"  {p.relative_to(data_dir)}" for p, _ in plan] or ["  nothing"]
    for path, text in ((data_dir / "notes" / "accessions.toml", draft.register),
                       (data_dir / "family.toml", draft.family)):
        rel = path.relative_to(data_dir)
        if path.exists():
            old = path.read_text(encoding="utf-8").splitlines(keepends=True)
            diff = "".join(difflib.unified_diff(old, text.splitlines(keepends=True),
                                                f"{rel} (yours, left as it is)", f"{rel} (draft)"))
            out += ["", f"{rel} is there already; what the draft would change:", "",
                    diff or "  nothing"]
        else:
            out += ["", f"Draft of {rel}:", "", text]
    out += _unknown(draft)
    return "\n".join(out)


def _what(it: Item) -> str:
    s = it.shape
    shape = s.sort if s.sort != "text" else f"text, {s.encoding}" + (
        f", {DELIM.get(s.delimiter, s.delimiter)}-separated" if s.delimiter else "")
    if s.damaged:
        shape += ", some bytes don't decode"
    if s.header_row:
        shape += f", header on line {s.header_row + 1}"
    if it.role == "duplicate":
        return f"{shape}; the same file as {it.copy_of}"
    if it.role == "subset":
        return f"{shape}; {it.kind}, part of {it.copy_of} (the same day's download); not used"
    if it.role == "beside":
        return f"{shape}; came with {it.copy_of}, whose table is enough" + (f"; copied to {it.copy}" if it.copy else "")
    if it.rule is None:
        near = f"; nearest {it.nearest} ({it.score:.0%})" if it.nearest and it.score else ""
        return f"{shape}; not recognised{near}"
    who = ", ".join(x for x in (it.kit and f"kit {it.kit}", it.donor and f"donor {it.donor!r}") if x)
    copy = f"; read as {it.copy}" if it.copy else ""
    role = f"panel {it.panel!r}" if it.partial else it.role
    return (f"{shape}; {it.kind} ({it.rule.id}, {it.score:.0%}); "
            f"{who + ', ' if who else ''}{it.date} from the {it.date_from}; {role}{copy}")


def _unknown(draft: Draft) -> list[str]:
    """What the tables and texts no format identifies look like, their values
    masked; files of one form together."""
    forms: dict[tuple[str, ...], list[str]] = defaultdict(list)
    for it in draft.items:
        if it.rule is None and it.role == "unread" and (it.shape.rows or it.shape.lines):
            form = surprises.table_lines(surprises.table(it.shape.rows, draft.known)) \
                if it.shape.rows else surprises.text_lines(it.shape.lines)
            forms[tuple(form)].append(it.found.origin)
    out = ["", "Not recognised, and what each looks like:"] if forms else []
    for form, origins in forms.items():
        out += ["", *(f"  {o}" for o in origins), *(f"      {ln}" for ln in form)]
    if forms:
        out += ["", "To have them read by a later version, `sg report` writes a description you can",
                "email, without names or values. Nothing is sent by itself."]
    return out


DELIM = {",": "comma", ";": "semicolon", "\t": "tab"}


def write_out(data_dir: Path, draft: Draft) -> None:
    for path, data in writes(data_dir, draft):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(prog="sg intake", description=__doc__.split("\n\n")[0])
    ap.add_argument("data_dir", type=Path, help="the family's data folder, holding input/")
    ap.add_argument("--write", action="store_true",
                    help="write the readable copies and each draft not there yet")
    a = ap.parse_args(argv)
    if not (a.data_dir / "input").is_dir():
        raise SystemExit(f"intake: no input/ in {a.data_dir}; put the files received there")
    draft = run(a.data_dir)
    print(report(a.data_dir, draft, a.write))
    if a.write:
        write_out(a.data_dir, draft)


if __name__ == "__main__":
    main(sys.argv[1:])
