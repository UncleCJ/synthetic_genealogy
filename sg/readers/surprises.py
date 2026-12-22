"""Surprises: what a file looks like when no format identifies it, without what it says.

Intake (intake.py) names every file it can. For the rest, this gives two
things (docs/design/distribution.md, section 4, "Surprises"):

- a description that can be sent on: the sort of file, encoding,
  delimiter, rows, column headers and masked values. `mask` turns letters
  into `a` and digits into `9`, so "Erik Example" is "aaaa aaaaaaa". The
  file's name is left out, as it often holds a person's;
- a guess at which known format it resembles and which column is which,
  from headers that are almost those of a rule pack and values that fit.
  A guess is shown, never used: the draft is made without it.

A header is shown as it is only when the table proves the row to be one
(`header_row`), and never when it also stands as a value in the table: a
matrix of matches has people for column headers. A matrix that names them
only above its columns still passes: read a description before sending it.
"""
from __future__ import annotations

import re
import unicodedata
from collections import Counter
from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass
from difflib import SequenceMatcher

from sg.common import rules

HEADER_ROWS = 10         # a header is looked for among a table's first rows
SAMPLE = 200             # rows whose values are looked at
MAX_COLUMNS = 30         # columns shown; a matrix can have hundreds
MAX_MASK = 40            # characters of one masked value
LIKE = 0.75              # how alike two headers must be to suggest a column
_NUMBER = re.compile(r"^-?\d[\d\s.,]*$")
_KIT = re.compile(r"\d{4}")             # a kit number; "90-400 cM" is not one
_DATE = re.compile(r"^\d{1,4}[-/.]\d{1,2}[-/.]\d{1,4}$")


@dataclass(frozen=True)
class Column:
    header: str | None              # None when it can't be told from a value
    masks: tuple[str, ...]          # its commonest masked values


@dataclass(frozen=True)
class Guess:
    """A column that may be a rule's field: `like` is the header the rule
    knows, `score` how alike the two are (1 when the same)."""
    header: str
    field: str
    like: str
    score: float


@dataclass(frozen=True)
class Resemblance:
    """The known format a table is most like, and what of it is missing."""
    rule: rules.Rule
    guesses: tuple[Guess, ...]
    missing: tuple[str, ...]


@dataclass(frozen=True)
class Table:
    rows: int                       # below the header
    columns: tuple[Column, ...]
    resembles: Resemblance | None


# ---- values, masked --------------------------------------------------------


def mask(value: str) -> str:
    """A value's form: letters as `a`, digits as `9`, the rest as it is."""
    def one(c: str) -> str:
        kind = unicodedata.category(c)[0]
        return "a" if kind in "LM" else "9" if kind == "N" else c if c.isprintable() else " "
    out = "".join(map(one, value[:MAX_MASK]))
    return out + "…" if len(value) > MAX_MASK else out


def _masks(values: Iterable[str]) -> tuple[str, ...]:
    return tuple(m for m, _ in Counter(mask(v) for v in values if v).most_common(3))


# ---- the table -------------------------------------------------------------


def table(rows: Sequence[Sequence[str]], known: Iterable[rules.Rule]) -> Table:
    """An unidentified table: its columns, and the format it resembles."""
    rows = [r for r in rows if any(r)]
    at = header_row(rows)
    body = rows if at is None else rows[at + 1:]
    header = [] if at is None else list(rows[at])
    columns = _columns(body[:SAMPLE], max(map(len, rows), default=0))
    shown = _shown(header, body)
    shown += [None] * (len(columns) - len(shown))
    return Table(len(body), tuple(Column(h, _masks(c)) for h, c in zip(shown, columns)),
                 resemblance({h: c for h, c in zip(shown, columns) if h}, known))


def header_row(rows: Sequence[Sequence[str]]) -> int | None:
    """The first row that is surely a header: as wide as the table, without
    numbers, over at least one column of numbers or dates. A table of names
    only has no such row, and its first row is then taken for data."""
    width = Counter(map(len, rows[:SAMPLE])).most_common(1)[0][0] if rows else 0
    for i, row in enumerate(rows[:HEADER_ROWS]):
        if len(row) < width or any(map(_numeric, row)) or sum(map(bool, row)) < 2:
            continue
        below = _columns(rows[i + 1:][:SAMPLE], len(row))
        if any(h and _mostly(_numeric, c) for h, c in zip(row, below)):
            return i
    return None


def _shown(header: Sequence[str], body: Sequence[Sequence[str]]) -> list[str | None]:
    """The headers that may be shown: not one that also stands as a value,
    by its letters alone (a matrix numbers its people, "1_Erik Example"),
    nor one with a number long enough to be a kit's. Two such make it a matrix: nothing from the first of them on is shown."""
    said = {_letters(c) for r in body for c in r} - {""}
    people = [i for i, h in enumerate(header) if _letters(h) in said or _KIT.search(h)]
    end = people[0] if len(people) > 1 else len(header)
    return [h if h and i < end and i not in people else None for i, h in enumerate(header)]


def _letters(text: str) -> str:
    return "".join(filter(str.isalpha, text)).casefold()


def _columns(rows: Sequence[Sequence[str]], width: int) -> list[list[str]]:
    return [[r[i] for r in rows if i < len(r)] for i in range(width)]


def _numeric(value: str) -> bool:
    return bool(_NUMBER.match(value) or _DATE.match(value))


def _mostly(test: Callable[[str], bool], values: Iterable[str]) -> bool:
    """Whether nine in ten of the values that are there pass."""
    there = [v for v in values if v]
    return bool(there) and sum(map(test, there)) >= 0.9 * len(there)


# ---- the format it resembles -----------------------------------------------


def _between(low: float, high: float) -> Callable[[str], bool]:
    def test(value: str) -> bool:
        try:
            return low <= float(re.sub(r"\s", "", value).replace(",", ".")) <= high
        except ValueError:
            return False
    return test


# What a field's values must be, where that is known; other fields go by
# their header alone.
VALUES: Mapping[str, Callable[[str], bool]] = {
    "chrom": lambda v: re.fullmatch(r"(chr)?([1-9]|1\d|2[0-5]|X|Y|MT?)", v, re.I) is not None,
    "start": lambda v: re.fullmatch(r"\d[\d\s.,]*", v) is not None,
    "end": lambda v: re.fullmatch(r"\d[\d\s.,]*", v) is not None,
    "cM": _between(0, 4000),
    "snps": lambda v: re.fullmatch(r"\d[\d\s.,]*", v) is not None,
}


def resemblance(columns: Mapping[str, Sequence[str]],
                known: Iterable[rules.Rule]) -> Resemblance | None:
    """The rule whose required fields the columns (header -> values) cover
    best, when they cover more than half of them; None when none does."""
    best: Resemblance | None = None
    for rule in known:
        if not rule.required:
            continue
        guesses = _guesses(columns, rule)
        got = {g.field for g in guesses}
        r = Resemblance(rule, guesses, tuple(f for f in rule.required if f not in got))
        if 2 * len(r.missing) < len(rule.required) and (best is None or _fit(r) > _fit(best)):
            best = r
    return best


def _fit(r: Resemblance) -> tuple[float, float]:
    return 1 - len(r.missing) / len(r.rule.required), sum(g.score for g in r.guesses)


def _guesses(columns: Mapping[str, Sequence[str]], rule: rules.Rule) -> tuple[Guess, ...]:
    """Each column's likeliest field, the surest first: a column is one
    field and a field one column; in the columns' order."""
    pairs = sorted((Guess(h, f, k, s) for h, values in columns.items()
                    for f, knowns in rule.columns.items()
                    if f not in VALUES or _mostly(VALUES[f], values)
                    for s, k in [max((alike(h, k), k) for k in (*knowns, f))] if s >= LIKE),
                   key=lambda g: -g.score)
    taken: dict[str, Guess] = {}
    for g in pairs:
        if g.header not in taken and all(g.field != t.field for t in taken.values()):
            taken[g.header] = g
    return tuple(taken[h] for h in columns if h in taken)


def alike(a: str, b: str) -> float:
    """How alike two headers are, 0 to 1: the same; one the other's
    abbreviation ("Chr") or all its words among the other's ("SNP count",
    "SNPs"); else by their letters."""
    a, b = rules.fold(a), rules.fold(b)
    if a == b:
        return 1.0
    short, long = sorted((a, b), key=len)
    if len(short) >= 3 and long.startswith(short):
        return 0.9
    wa, wb = _words(a), _words(b)
    if wa and wb and (wa <= wb or wb <= wa):
        return 0.85
    return min(0.84, SequenceMatcher(None, a, b).ratio())


def _words(header: str) -> set[str]:
    return {w.rstrip("s") for w in re.findall(r"\w+", header)} - {""}


# ---- as shown --------------------------------------------------------------


def table_lines(t: Table) -> list[str]:
    """The table in words, for the report."""
    if any(c.header for c in t.columns):
        out = [f"rows below the header: {t.rows}"]
    else:
        out = [f"rows: {t.rows}; none is surely a header, so all are masked"]
    out.append("columns (letters shown as a, digits as 9):")
    for i, c in enumerate(t.columns[:MAX_COLUMNS], 1):
        name = c.header or f"column {i}, header not shown"
        out.append(f"  {name}: {' | '.join(c.masks) or 'empty'}")
    if len(t.columns) > MAX_COLUMNS:
        out.append(f"  and {len(t.columns) - MAX_COLUMNS} more")
    return out + (_resembles(t.resembles) if t.resembles else [])


def _resembles(r: Resemblance) -> list[str]:
    out = [f"perhaps a {r.rule.data_kind} like {r.rule.id} (low confidence, not used):"]
    out += [f"  {g.header} = {g.field}" + ("" if g.score == 1 else "?" if g.like == g.field
                                          else f"? like {g.like!r}") for g in r.guesses]
    if r.missing:
        out.append(f"  not found: {', '.join(r.missing)}")
    return out


def text_lines(lines: Sequence[str]) -> list[str]:
    """A text that is no table: its first lines, masked."""
    first = [mask(ln.strip()) for ln in lines if ln.strip()][:3]
    return ["first lines (letters shown as a, digits as 9):", *(f"  {ln}" for ln in first)] if first else []
