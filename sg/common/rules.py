"""Rule packs: knowledge about sources, kept as data rather than code.

Code holds mechanisms; a rule pack holds what is known about a source.
The first kind, `format`, says how a file is recognised (its signature)
and which of its columns is which (its column map); citation forms, place
rules and thresholds come later (design-distribution.md, section 6).
A pack is one TOML file:

    [pack]
    id = "formats-example"          # a later layer's pack with this id replaces it
    kind = "format"                 # the schema its rules follow
    version = 1
    requires = ">= week/2026-W52"   # the oldest release whose loader reads it

    [[rule]]
    id = "example-segments"
    data_kind = "segment list"      # DATA_KINDS
    platform = "Example DNA"
    required = ["chrom", "start", "end", "cM"]
    examples = [{ headers = ["Chr", "Start", "End", "cM"] }]
    [rule.columns]                  # field = the headers it goes by
    chrom = ["Chr", "Kromosom"]

A rule reads either a table (`columns` and `required`: every required
field must be found among the headers) or a text file (`lines`: patterns
that must each match one of its first lines, as a GEDCOM's head).

    rules.rule("example-segments").field("Kromosom")   # "chrom"
    df.rename(columns=rules.renamer("example-segments"))   # a table in fields
    rules.identify(headers=["Chr", "Start", ...])      # matches, best first
    rules.active().record()                            # packs in use, for BUILD.json

Layers: the packs shipped in the repository's `rules/`, then the family's
own in its data folder's `rules/` (config.load names it with `use_local`). A
pack in a later layer with the same id replaces the earlier one whole.

Self-test: a pack is accepted only if, with it added, every example of
every pack in use still identifies as its own rule, and no counterexample
does. A pack that fails, breaks the schema, repeats another pack's rule id
or requires a newer release than this loader is refused with a reason;
the packs before it stay in use. Refusals are said once per process as
warnings, and BUILD.json lists them.

Headers are compared folded: case, a byte order mark, and surrounding or
repeated whitespace don't count.
"""
from __future__ import annotations

import re
import tomllib
from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Literal

from sg.common import status

ROOT = Path(__file__).resolve().parents[2]       # the repository
SHIPPED = ROOT / "rules"

# The release whose loader this is. Raise it when the loader learns a pack
# kind or a key, so that packs using them say `requires` it.
LOADER = "week/2026-W52"
KINDS = ("format",)
# Kinds of data a file can hold (the design's section 4, "Classify").
DATA_KINDS = ("tree", "segment list", "match list", "shared matches", "raw kit",
              "cluster export", "source citations", "archive page")

Layer = Literal["shipped", "local"]
_REQUIRES = re.compile(r"^>=\s*(week/\d{4}-W\d{2})$")
_HEAD = 40               # a text rule's lines are looked for among the first lines


class PackError(ValueError):
    """Why a pack was refused."""


def fold(header: str) -> str:
    """A header as compared: no BOM, case or extra whitespace."""
    return " ".join(header.replace("﻿", "").split()).casefold()


@dataclass(frozen=True)
class Example:
    """What a file of a rule's kind starts with: its headers or its lines."""
    headers: tuple[str, ...] = ()
    lines: tuple[str, ...] = ()


@dataclass(frozen=True)
class Rule:
    """A format: how a file is recognised and which column is which."""
    id: str
    pack: str
    data_kind: str
    platform: str | None
    columns: Mapping[str, tuple[str, ...]]     # field -> headers, as the pack writes them
    required: tuple[str, ...]
    lines: tuple[str, ...]                     # patterns, for a text file
    examples: tuple[Example, ...]
    counterexamples: tuple[Example, ...]
    headers: Mapping[str, str] = field(init=False, repr=False)   # folded header -> field

    def __post_init__(self) -> None:
        object.__setattr__(self, "headers", {fold(h): f for f, hs in self.columns.items() for h in hs})

    def field(self, header: str) -> str | None:
        """The field a header is, or None when the rule doesn't know it."""
        return self.headers.get(fold(header))

    @property
    def fields(self) -> list[str]:
        """The fields, in the pack's order."""
        return list(self.columns)


@dataclass(frozen=True)
class Pack:
    id: str
    kind: str
    version: int
    requires: str
    layer: Layer
    path: Path
    rules: tuple[Rule, ...]


@dataclass(frozen=True)
class Match:
    """How well a rule fits a file: `score` is the share of its headers (or
    of the rule's lines) the rule knows; it identifies only when nothing
    required is `missing`."""
    rule: Rule
    score: float
    missing: tuple[str, ...]

    @property
    def full(self) -> bool:
        return not self.missing


def match(rule: Rule, headers: Sequence[str] = (), lines: Sequence[str] = ()) -> Match | None:
    """How a rule fits a file's headers or first lines; None when the rule
    reads the other sort of file, or there is nothing to compare."""
    if rule.lines:
        head = [ln.replace("﻿", "").strip() for ln in lines[:_HEAD]]
        if not head:
            return None
        missing = tuple(p for p in rule.lines if not any(re.search(p, ln) for ln in head))
        return Match(rule, 1 - len(missing) / len(rule.lines), missing)
    names = [fold(h) for h in headers if fold(h)]
    if not names:
        return None
    found = {rule.headers[h] for h in names if h in rule.headers}
    known = sum(h in rule.headers for h in names)
    return Match(rule, known / len(names), tuple(f for f in rule.required if f not in found))


def identify_with(rules: Iterable[Rule], headers: Sequence[str] = (),
                  lines: Sequence[str] = ()) -> list[Match]:
    """Every rule's fit, those that identify first, then by score."""
    ms = [m for r in rules if (m := match(r, headers, lines))]
    return sorted(ms, key=lambda m: (not m.full, -m.score))


def best_of(matches: Sequence[Match]) -> Rule | None:
    """The rule a file is, when one identifies it with a better score than
    any other; None when none does, or two tie."""
    full = [m for m in matches if m.full]
    if not full or (len(full) > 1 and full[1].score >= full[0].score):
        return None
    return full[0].rule


@dataclass
class Packs:
    """The packs in use, in layer order, and those refused."""
    packs: list[Pack] = field(default_factory=list)
    refused: list[tuple[Path, Layer, str]] = field(default_factory=list)

    @property
    def rules(self) -> list[Rule]:
        return [r for p in self.packs for r in p.rules]

    def rule(self, rule_id: str) -> Rule:
        r = next((r for r in self.rules if r.id == rule_id), None)
        if r is None:
            raise KeyError(f"no rule {rule_id!r} in the rule packs in use "
                           f"({', '.join(p.id for p in self.packs) or 'none'})")
        return r

    def identify(self, headers: Sequence[str] = (), lines: Sequence[str] = ()) -> list[Match]:
        return identify_with(self.rules, headers, lines)

    def record(self) -> dict[str, Any]:
        """For BUILD.json: which packs and versions were in use, and which
        were refused and why."""
        return {"packs": [{"id": p.id, "version": p.version, "layer": p.layer, "file": p.path.name}
                          for p in self.packs],
                "refused": [{"file": path.name, "layer": layer, "reason": why}
                            for path, layer, why in self.refused]}


def load(layers: Iterable[tuple[Layer, Path | None]]) -> Packs:
    """The packs of each layer's folder (*.toml, by name), each accepted or
    refused in turn."""
    out = Packs()
    for layer, folder in layers:
        for path in sorted(folder.glob("*.toml")) if folder and folder.is_dir() else ():
            try:
                pack = read(path, layer)
                out.packs = _admit(out.packs, pack)
            except PackError as e:
                out.refused.append((path, layer, str(e)))
    return out


def _admit(packs: list[Pack], pack: Pack) -> list[Pack]:
    """The packs with this one added, replacing one of the same id; raises
    PackError when its rule ids clash or the self-test fails."""
    kept = [p for p in packs if p.id != pack.id]
    taken = {r.id: p.id for p in kept for r in p.rules}
    clash = [f"{r.id} (in {taken[r.id]})" for r in pack.rules if r.id in taken]
    if clash:
        raise PackError(f"rule ids already in use: {', '.join(clash)}")
    trial = kept + [pack]
    failures = self_test(trial)
    if failures:
        raise PackError("self-test: " + "; ".join(failures))
    return trial


def self_test(packs: Sequence[Pack]) -> list[str]:
    """What fails when these packs are used together: each example must
    identify as its own rule, and no counterexample as its rule."""
    rules = [r for p in packs for r in p.rules]
    failures = []
    for r in rules:
        for i, ex in enumerate(r.examples, 1):
            got = best_of(identify_with(rules, ex.headers, ex.lines))
            if got is not r:
                failures.append(f"{r.id} example {i} is identified as "
                                f"{got.id if got else 'nothing'}{_why(r, ex)}")
        for i, ex in enumerate(r.counterexamples, 1):
            if best_of(identify_with(rules, ex.headers, ex.lines)) is r:
                failures.append(f"{r.id} counterexample {i} is identified as {r.id}")
    return failures


def _why(rule: Rule, ex: Example) -> str:
    m = match(rule, ex.headers, ex.lines)
    return f" (it lacks {', '.join(m.missing)})" if m and m.missing else ""


# --- reading a pack: the schema ---------------------------------------------

def read(path: Path, layer: Layer = "shipped") -> Pack:
    """One pack file, checked against its kind's schema (not yet tested
    against other packs: load does that)."""
    try:
        doc = tomllib.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, tomllib.TOMLDecodeError) as e:
        raise PackError(f"not readable as TOML: {e}") from None
    _keys(doc, "the file", required={"pack"}, allowed={"pack", "rule"})
    head = doc["pack"]
    _keys(head, "[pack]", required={"id", "kind", "version", "requires"},
          allowed={"id", "kind", "version", "requires"})
    pid, kind = _str(head, "id", "[pack]"), _str(head, "kind", "[pack]")
    if kind not in KINDS:
        raise PackError(f"[pack] kind {kind!r}: this loader reads {', '.join(KINDS)}")
    version = head["version"]
    if not isinstance(version, int) or isinstance(version, bool):
        raise PackError("[pack] version must be a whole number")
    requires = _str(head, "requires", "[pack]")
    m = _REQUIRES.match(requires)
    if not m:
        raise PackError(f"[pack] requires {requires!r}: write it as \">= week/YYYY-Www\"")
    if m.group(1) > LOADER:
        raise PackError(f"it requires {m.group(1)} or later; this release's loader is {LOADER}")
    rows = doc.get("rule", [])
    if not isinstance(rows, list) or not rows:
        raise PackError("no [[rule]]")
    rules = tuple(_format_rule(r, pid, i) for i, r in enumerate(rows, 1))
    dup = sorted({r.id for r in rules if sum(x.id == r.id for x in rules) > 1})
    if dup:
        raise PackError(f"rule ids used twice: {', '.join(dup)}")
    return Pack(pid, kind, version, requires, layer, path, rules)


_RULE_KEYS = {"id", "data_kind", "platform", "columns", "required", "lines",
              "examples", "counterexamples"}


def _format_rule(d: Any, pack: str, i: int) -> Rule:
    where = f"rule {i}"
    if not isinstance(d, dict):
        raise PackError(f"{where} is not a table")
    _keys(d, where, required={"id", "data_kind", "examples"}, allowed=_RULE_KEYS)
    rid = _str(d, "id", where)
    where = f"rule {rid}"
    kind = _str(d, "data_kind", where)
    if kind not in DATA_KINDS:
        raise PackError(f"{where}: data_kind {kind!r} is none of {', '.join(DATA_KINDS)}")
    platform = _str(d, "platform", where) if "platform" in d else None
    lines = tuple(_strs(d, "lines", where))
    columns = d.get("columns", {})
    if not isinstance(columns, dict):
        raise PackError(f"{where}: columns must be a table of field = [headers]")
    cols = {f: tuple(_strs(columns, f, f"{where} columns")) for f in columns}
    required = tuple(_strs(d, "required", where))
    if bool(lines) == bool(cols):
        raise PackError(f"{where}: give either columns (a table) or lines (a text file)")
    if cols and not required:
        raise PackError(f"{where}: name the required fields")
    unknown = [f for f in required if f not in cols]
    if unknown:
        raise PackError(f"{where}: required fields not in columns: {', '.join(unknown)}")
    seen: dict[str, str] = {}
    for f, hs in cols.items():
        for h in hs:
            other = seen.setdefault(fold(h), f)
            if other != f:
                raise PackError(f"{where}: header {h!r} is both {other} and {f}")
    for p in lines:
        try:
            re.compile(p)
        except re.error as e:
            raise PackError(f"{where}: line pattern {p!r}: {e}") from None
    examples = _examples(d, "examples", where)
    if not examples:
        raise PackError(f"{where}: give at least one example")
    return Rule(rid, pack, kind, platform, cols, required, lines, examples,
                _examples(d, "counterexamples", where))


def _examples(d: Mapping[str, Any], key: str, where: str) -> tuple[Example, ...]:
    rows = d.get(key, [])
    if not isinstance(rows, list):
        raise PackError(f"{where}: {key} must be a list")
    out = []
    for j, e in enumerate(rows, 1):
        w = f"{where} {key[:-1]} {j}"
        if not isinstance(e, dict):
            raise PackError(f"{w} is not a table")
        _keys(e, w, required=set(), allowed={"headers", "lines"})
        ex = Example(tuple(_strs(e, "headers", w)), tuple(_strs(e, "lines", w)))
        if bool(ex.headers) == bool(ex.lines):
            raise PackError(f"{w}: give headers or lines")
        out.append(ex)
    return tuple(out)


def _keys(d: Mapping[str, Any], where: str, required: set[str], allowed: set[str]) -> None:
    if not isinstance(d, dict):
        raise PackError(f"{where} is not a table")
    missing, extra = sorted(required - set(d)), sorted(set(d) - allowed)
    if missing:
        raise PackError(f"{where} lacks {', '.join(missing)}")
    if extra:
        raise PackError(f"{where}: unknown keys {', '.join(extra)} (known: {', '.join(sorted(allowed))})")


def _str(d: Mapping[str, Any], key: str, where: str) -> str:
    v = d[key]
    if not isinstance(v, str) or not v.strip():
        raise PackError(f"{where}: {key} must be a non-empty string")
    return v


def _strs(d: Mapping[str, Any], key: str, where: str) -> list[str]:
    v = d.get(key, [])
    if not isinstance(v, list) or not all(isinstance(x, str) and x.strip() for x in v):
        raise PackError(f"{where}: {key} must be a list of non-empty strings")
    return v


# --- the packs in use ---------------------------------------------------------

_local: Path | None = None
_active: dict[Path | None, Packs] = {}


def use_local(folder: Path | None) -> None:
    """The family's own packs (config.load names the data folder's `rules/`)."""
    global _local
    _local = folder


def active() -> Packs:
    """The shipped packs, then the family's; loaded once per process, when
    refusals are said as warnings."""
    if _local not in _active:
        packs = load([("shipped", SHIPPED), ("local", _local)])
        for path, layer, why in packs.refused:
            status.warn(f"rule pack {path.name} ({layer}) refused: {why}",
                        f"fix or remove {path}")
        _active[_local] = packs
    return _active[_local]


def rule(rule_id: str) -> Rule:
    """A rule of the packs in use."""
    return active().rule(rule_id)


def renamer(rule_id: str) -> Callable[[str], str]:
    """For a table's `rename(columns=...)`: a header to the rule's field;
    headers the rule doesn't know are kept as they are."""
    r = rule(rule_id)
    return lambda header: r.field(header) or header


def identify(headers: Sequence[str] = (), lines: Sequence[str] = ()) -> list[Match]:
    """How the rules in use fit a file's headers or first lines, best first;
    `best_of` says which one it is, if any."""
    return active().identify(headers, lines)
