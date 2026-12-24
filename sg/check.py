"""The unlock map: what a family's files let it see, and the next file worth getting.

Read both ways (docs/design/distribution.md, section 4): with what you
have, which views and pipeline steps apply; and which one missing kind of
file would add the most. What a step needs is the pipeline's own list
(pipeline.NEEDS), and how it went last time its build record
(output/BUILD.json), so the map cannot disagree with a run.

    sg check              # the configured family (family.toml, FAMILY_CONFIG)
    sg check DATA_DIR     # a data folder, with or without a family.toml yet

Changes nothing. Files in input/ that family.toml does not name yet are
found by intake and shown as received. The tool's page: check(1).
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import tomllib
from collections import defaultdict
from collections.abc import Collection, Iterator, Mapping, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Literal, NamedTuple

from sg import pipeline
from sg.common import config, version
from sg.readers import intake
from sg.views import homeview, viewkit


class Kind(NamedTuple):
    """A kind of data, in the user's words."""
    what: str
    get: str                       # what to get, and where
    guide: str | None = None       # its download guide in docs/


# One per part of family.toml in pipeline.NEEDS: words only, no requirements.
KINDS = {
    pipeline.TREE: Kind("a family tree", "export your tree as a GEDCOM file (.ged) from the site "
                        "or program where you keep it"),
    pipeline.SEG: Kind("a segment list", "one tested person's shared DNA segments, exported from "
                       "MyHeritage or FamilyTreeDNA", "docs/myheritage-download.md"),
    pipeline.RAW: Kind("raw DNA kits", "the raw data files of three full siblings, and of their "
                       "mother if she has tested, from the companies that tested them"),
    pipeline.ICW: Kind("shared matches", "a Genetic Affairs AutoCluster of one tested person, or "
                       "FamilyTreeDNA's match list filtered \"in common with\" one match"),
}
# wired: named in family.toml or the register, every file there; lost: named,
# a file not there; received: in input/, not named yet; none: not there.
State = Literal["wired", "lost", "received", "none"]


@dataclass
class Holding:
    """What the folder has of one kind of data."""
    state: State
    files: list[str] = field(default_factory=list)    # as named; when lost, those not found


@dataclass
class Folder:
    """A data folder: its holdings by part of family.toml, and its last build."""
    path: Path
    holdings: dict[str, Holding]
    build: dict[str, Any] | None
    unknown: int = 0                # files in input/ intake did not recognise (when it ran)

    def having(self, *states: State) -> set[str]:
        return {k for k, h in self.holdings.items() if h.state in states}


class Gain(NamedTuple):
    """What one more kind of data would add."""
    key: str
    views: list[str]
    steps: list[str]


# ---- what the folder holds -------------------------------------------------


def look(data_dir: Path | None) -> Folder:
    """The holdings of a data folder, or of the configured family (None)."""
    own = data_dir / "family.toml" if data_dir else None
    cfg = config.load(own) if own is None or own.exists() else {}
    folder = Path(cfg.get("data_dir") or data_dir or ".")
    holdings = {k: _wired(folder, k, cfg[k]) if cfg.get(k) else Holding("none") for k in KINDS}
    unknown = 0
    if any(h.state == "none" for h in holdings.values()) and (folder / "input").is_dir():
        draft = intake.run(folder)
        unknown = sum(it.rule is None and it.role == "unread" for it in draft.items)
        drafted = tomllib.loads(draft.family) | tomllib.loads(draft.register)
        for k, h in holdings.items():
            if h.state == "none" and drafted.get(k):
                holdings[k] = Holding("received", list(_named(k, drafted[k])))
        raw = [it.target for it in draft.items if it.kind == "raw kit" and it.role == "newest"]
        if len(raw) >= 3 and holdings[pipeline.RAW].state == "none":      # whose they are, only the user knows
            holdings[pipeline.RAW] = Holding("received", raw)
    return Folder(folder, holdings, _build(folder), unknown)


def _wired(folder: Path, key: str, section: Any) -> Holding:
    names = list(_named(key, section))
    lost = [n for n in names if not _there(folder, n)]
    return Holding("lost", lost) if lost else Holding("wired", names)


def _named(key: str, section: Any) -> Iterator[str]:
    """The files a part of family.toml names, those its steps cannot do
    without; an FTDNA kit by the pattern its reader looks for."""
    if key == pipeline.RAW:
        yield from [*section.get("children", {}).values(), *filter(None, [section.get("mother")])]
        return
    for entry in section if isinstance(section, list) else [section]:
        if "kit" in entry and "file" not in entry:
            yield f"{entry['kit']}_Chromosome_Browser_Results_*.csv"
        for k in ("file", "nodes", "edges"):
            v = entry.get(k, [])
            yield from [v] if isinstance(v, str) else v       # one file, or an export in several
        if isinstance(entry.get("earlier"), dict):
            yield entry["earlier"]["file"]


def _there(folder: Path, name: str) -> bool:
    """Whether a named file is in the data folder, in any layer. Not through
    DataDir's `/`, which makes the output folder for a name it can't find."""
    if "*" in name:
        return any(config.DataDir(folder).glob(name))
    return any((folder / layer / name).exists() for layer in ("", *config.LAYERS))


def _build(folder: Path) -> dict[str, Any] | None:
    """The last build's record (pipeline(1)), or None."""
    p = folder / "output" / "BUILD.json"
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else None


# ---- the map ---------------------------------------------------------------


def steps(have: Collection[str]) -> list[str]:
    """The steps that apply with these parts of family.toml, of those that
    need any (the others run for every family)."""
    held = dict.fromkeys(have, True)
    return [name for name, *_ in pipeline.STEPS
            if name in pipeline.NEEDS and not pipeline.lacking(name, held)]


def views(names: Collection[str]) -> dict[str, tuple[str, str]]:
    """The views these steps write, in the nav's order: name -> (step, page).
    A step's line in pipeline.STEPS says which pages it writes."""
    writer = {page: name for name, _, what in pipeline.STEPS if name in names
              for page in re.findall(r"\w+\.html", what)}
    return {title: (writer[page], page) for page, title in viewkit.VIEWS if page in writer}


def gains(have: Collection[str]) -> list[Gain]:
    """What each kind of data not in `have` would add by itself, the most
    first: by views, then by steps."""
    now = steps(have)
    out = []
    for key in KINDS:
        if key not in have:
            new = [s for s in steps({*have, key}) if s not in now]
            out.append(Gain(key, list(views(new)), new))
    return sorted((g for g in out if g.steps), key=lambda g: (-len(g.views), -len(g.steps)))


# ---- the report ------------------------------------------------------------


def report(f: Folder) -> str:
    have = f.having("wired", "received")
    parts = [_holdings(f), _seen(f, steps(have)), _locked(have), _next(f)]
    return "\n\n".join("\n".join(p) for p in parts if p)


def _holdings(f: Folder) -> list[str]:
    out = [f"What {f.path} holds:", ""]
    for key, h in f.holdings.items():
        said = {"wired": _some(h.files), "none": "none",
                "received": f"{_some(h.files)} (received; not in {_register(key)} yet)",
                "lost": f"named in {_register(key)}, but not found: {_some(h.files)}"}[h.state]
        out.append(f"  {KINDS[key].what:15} {said}")
    if f.unknown:
        out += ["", f"  {f.unknown} more in input/ not recognised: `sg intake` says which."]
    return out


def _seen(f: Folder, names: Sequence[str]) -> list[str]:
    """With what you have: the views, then the steps behind them."""
    if not names:
        return ["With what you have, you can't see anything yet."]
    ready = steps(f.having("wired"))
    last = _last(f.build)
    said = {n: last(n) if n in ready else "once wired" for n in names}
    out = ["With what you have, you can see:", ""]
    out += [f"  {title:12} {said[step]:14} {homeview.ABOUT[page]}"
            for title, (step, page) in views(names).items()] or ["  no view yet, only these steps' tables"]
    out += ["", "through these steps:", ""]
    out += [f"  {name:12} {said[name]:14} {what}" for name, _, what in pipeline.STEPS if name in names]
    troubles = _troubles(f.build, ready)
    return out + (["", "In the last build:", "", *troubles] if troubles else [])


def _last(build: Mapping[str, Any] | None):
    """How a step stands after the last build, in a word or two."""
    record = {s["name"]: s for s in (build or {}).get("steps", [])}

    def said(name: str) -> str:
        s = record.get(name)
        if s is None:
            return "not in last build" if build else "not built yet"
        if s["status"] == "skipped":
            return "built" if s.get("reason", "").startswith(pipeline.UNCHANGED) else "not built yet"
        return "built" if s["status"] == "ok" else s["status"]
    return said


def _troubles(build: Mapping[str, Any] | None, names: Collection[str]) -> list[str]:
    """The last build's errors and warnings among these steps."""
    out = []
    for s in (build or {}).get("steps", []):
        text = s.get("error") or next(iter(s.get("warnings", [])), "")
        if s["name"] in names and text:
            out.append(f"  {s['name']:12} {s['status']}: {text}")
    return out


def _locked(have: Collection[str]) -> list[str]:
    """What is not there yet, by what it takes."""
    held = dict.fromkeys(have, True)
    by: dict[tuple[str, ...], list[str]] = defaultdict(list)
    for name, *_ in pipeline.STEPS:
        if lacking := pipeline.lacking(name, held):
            by[tuple(lacking)].append(name)
    if not by:
        return []
    out = ["Not yet:", ""]
    order = list(KINDS)
    for keys, names in sorted(by.items(), key=lambda kv: (len(kv[0]), [order.index(k) for k in kv[0]])):
        out.append(f"  with {' and '.join(KINDS[k].what for k in keys)}: {_listed(list(views(names)), names)}")
    return out


def _next(f: Folder) -> list[str]:
    """What to do: put back what is lost, wire what is received, then the
    next file worth getting."""
    out = []
    for key in sorted(f.having("lost")):
        out.append(f"First, put back {_some(f.holdings[key].files)}, or correct {_register(key)}: "
                   "the steps that read it fail without it.")
    if received := f.having("received"):
        what = " and ".join(KINDS[k].what for k in KINDS if k in received)
        there = any((f.path / _register(k)).exists() for k in received)    # intake never writes over one
        out.append(f"First, wire up {what}: `sg intake {f.path}` drafts it"
                   + (", to merge by hand." if there else "; --write saves the draft."))
    best = gains(f.having("wired", "received", "lost"))
    if not best:
        return [*out, "Nothing more to get: every step has what it needs."] if not out else out
    kind = KINDS[best[0].key]
    out += [*([""] if out else []), f"The next file worth getting: {kind.what}.",
            f"  It adds {_listed(best[0].views, best[0].steps)}.", f"  Get: {kind.get}."]
    if kind.guide:
        out.append(f"  Guide: {version.source_url(kind.guide)}")
    out += [f"  Then {KINDS[g.key].what}: {_listed(g.views, g.steps)}." for g in best[1:]]
    return out


def _listed(titles: Sequence[str], names: Sequence[str]) -> str:
    """"Genome (steps placement, genome)": the views, and the steps."""
    word = "step" if len(names) == 1 else "steps"
    inner = f"{word} {', '.join(names)}"
    return f"{', '.join(titles)} ({inner})" if titles else inner


def _some(files: Sequence[str], n: int = 3) -> str:
    return ", ".join(files[:n]) + (f" and {len(files) - n} more" if len(files) > n else "")


def _register(key: str) -> str:
    return "notes/accessions.toml" if key in config.ACCESSIONS else "family.toml"


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(prog="sg check", description=(__doc__ or "").split("\n\n")[0])
    ap.add_argument("data_dir", type=Path, nargs="?",
                    help="a family's data folder (default: the configured family's)")
    a = ap.parse_args(argv)
    if a.data_dir and not a.data_dir.is_dir():
        raise SystemExit(f"check: no folder {a.data_dir}")
    print(report(look(a.data_dir)))


if __name__ == "__main__":
    main(sys.argv[1:])
