"""Family-specific settings live in family.toml (private; never on the
public line). examples/family.example.toml documents the format with made-up
values. Set FAMILY_CONFIG to use another file.

family.toml says what was received and how to read it (donors, kits, export
files, tree, settings). Hand-found research (documented relatives, confirmed
match -> tree person links, identical twins) is kept in
`data/notes/assertions.toml` (examples/assertions.example.toml); load() merges
it in: cfg["anchors"], cfg["identity"] and cfg["mz_twins"] hold the entries of
both files (family.toml first, for older setups). The accession register
(the files received: segment_exports, icw, gedmatch_pair) is kept the same
way in `data/notes/accessions.toml`.

The data folder (`data_dir`, default `data/`) is split by what a file is
(docs/data.md): input/, notes/, store/, cache/, output/. Code needs no
knowledge of this: `cfg["data_dir"] / "name"` (and config.path) finds an
existing file in whichever folder holds it, and sends a new file to output/
unless it is a known notes, store or cache file; `.glob()` searches all folders.

The shared store (`[shared] dir`, docs/data.md) is the folder outside any
family for reference and licensed data: the archive shelf (`shelf(cfg)`)
and reference files such as the genetic map (`reference(cfg, rel)`).
Without it both fall back to the data folder, as before.

The family's own rule packs are in the data folder's `rules/`; load() hands
that folder to rules.py, so the readers use them after the shipped ones.
"""
from __future__ import annotations

import os
import tomllib
from collections.abc import Iterator, Mapping
from pathlib import Path
from typing import Any, TypeAlias

from sg.common import assertions, rules, status

ROOT = Path(__file__).resolve().parents[2]       # the repository

LAYERS = ("notes", "store", "cache", "input", "output")
HOME = {"errata.toml": "notes", "plac_map.toml": "notes", "research": "notes",
        "assertions.toml": "notes", "deaths.toml": "notes",
        "tree.sqlite": "store", "tree_edits.json": "store", "tree_notes.md": "store",
        "geocode_private.json": "cache", "relationship_cm.csv": "cache"}

# family.toml as read, plus what load() adds: config_file, data_dir (a
# DataDir), assertions_file, accessions_file, children, mother and the
# hand-kept and accession sections merged in
Config: TypeAlias = dict[str, Any]


# From 3.12 on Path subclasses directly (class DataDir(Path)); 3.11 needs
# the concrete PosixPath/WindowsPath, which a type checker cannot follow.
class DataDir(type(Path())):  # ty: ignore[unsupported-base]

    """The data folder; `/` and glob() look across its layers."""

    def with_segments(self, *parts: str | os.PathLike[str]) -> Path:   # derived paths are plain
        return Path(*parts)

    def layer(self, name: str) -> Path:
        return Path(self) / name

    def __truediv__(self, name: str | os.PathLike[str]) -> Path:
        root = Path(self)
        name = str(name)
        first = Path(name).parts[0] if name else ""
        if first in LAYERS:
            return root / name
        for layer in LAYERS:
            if (root / layer / name).exists():
                return root / layer / name
        if (root / name).exists():
            return root / name                 # not sorted yet
        home = root / HOME.get(first, "output")
        home.mkdir(parents=True, exist_ok=True)
        return home / name

    def glob(self, pattern: str, **kw: Any) -> Iterator[Path]:
        root = Path(self)
        seen: list[Path] = []
        for d in [root / layer for layer in LAYERS] + [root]:
            if d.is_dir():
                for p in d.glob(pattern, **kw):
                    if p.is_file() and p not in seen:
                        seen.append(p)
        return iter(seen)


def load(path: str | Path | None = None) -> Config:
    p = Path(path or os.environ.get("FAMILY_CONFIG", ROOT / "family.toml"))
    if not p.exists():
        status.fail(f"{p} not found", "copy examples/family.example.toml to a family's data "
                    "folder, describe your own kits there, and link it here as family.toml "
                    "(or set FAMILY_CONFIG); docs/data.md")
    p = p.resolve()          # a link in the repository: paths are read from the family's own folder
    cfg = tomllib.loads(p.read_text(encoding="utf-8"))
    cfg["config_file"] = p
    cfg["data_dir"] = DataDir((p.parent / cfg.get("data_dir", "data")).resolve())
    shared = (cfg.get("shared") or {}).get("dir")
    cfg["shared_dir"] = (p.parent / Path(shared).expanduser()).resolve() if shared else None
    cfg["assertions_file"] = _merge(cfg, "assertions.toml", HAND_KEPT)
    cfg["accessions_file"] = _merge(cfg, "accessions.toml", ACCESSIONS)
    people = cfg.get("people", {})
    cfg["children"] = [k for k, v in people.items() if v.get("role") == "child"]
    cfg["mother"] = next((k for k, v in people.items() if v.get("role") == "mother"), None)
    rules.use_local(Path(cfg["data_dir"]) / "rules")     # the family's own rule packs
    return cfg


# sections of notes/assertions.toml (lists of tables)
HAND_KEPT = ("anchors", "endogamy", "identity", "mz_twins", "relation")
# the accession register, notes/accessions.toml (lists of tables): the files
# received, kept apart from family.toml's settings, which change rarely
ACCESSIONS = ("segment_exports", "icw", "gedmatch_pair")


def _merge(cfg: Config, name: str, sections: tuple[str, ...]) -> Path | None:
    """notes/<name>'s sections appended to the same sections of family.toml
    (family.toml first, for older setups); the file, or None without one."""
    p = cfg["data_dir"].layer("notes") / name
    if not p.exists():
        return None
    extra = tomllib.loads(p.read_text(encoding="utf-8"))
    unknown = set(extra) - set(sections)
    if unknown:
        raise SystemExit(f"{p}: unknown section(s) {sorted(unknown)}; known: {list(sections)}")
    for k in sections:
        cfg[k] = cfg.get(k, []) + extra.get(k, [])
    return p


def path(cfg: Config, name: str) -> Path:
    return cfg["data_dir"] / name


def shelf(cfg: Mapping[str, Any]) -> Path:
    """The archive shelf: the shared store's archive/, else <data_dir>/archive."""
    return (cfg.get("shared_dir") or Path(cfg["data_dir"])) / "archive"


def reference(cfg: Mapping[str, Any], rel: str | Path) -> Path:
    """A reference file named in family.toml: absolute as given; relative,
    under the shared store's reference/ if it is there, else under the
    data folder's input/ (where reference files were kept before)."""
    p = Path(rel).expanduser()
    if p.is_absolute():
        return p
    shared = cfg.get("shared_dir")
    if shared and (shared / "reference" / p).exists():
        return shared / "reference" / p
    return cfg["data_dir"].layer("input") / p


def display_name(cfg: Config, subject: str) -> str:
    return cfg.get("people", {}).get(subject, {}).get("name", subject)


GRANDPARENT_DEFAULTS = {"FF": "paternal grandfather", "FM": "paternal grandmother",
                        "MF": "maternal grandfather", "MM": "maternal grandmother"}


def grandparent_label(cfg: Config, code: str) -> str:
    return f"{code} – " + cfg.get("grandparents", {}).get(code, GRANDPARENT_DEFAULTS[code])


PLACEMENT_METHODS = ("copy_model", "painting")


def placement_method(cfg: Config) -> str:
    """Which belief names the grandparent of a placed segment ([placement]
    method in family.toml): "copy_model" (default: the copy model where a
    donor has one, the painting for the rest) or "painting" (as before
    2026-11-10). The other is kept beside it as a check."""
    m = (cfg.get("placement") or {}).get("method", "copy_model")
    if m not in PLACEMENT_METHODS:
        raise SystemExit(f"[placement] method: {m!r}; known: {list(PLACEMENT_METHODS)}")
    return m


def anchor_sources(cfg: Config) -> list[str]:

    """Which lineage assertions name the grandparents in the phasing
    ([phasing] anchors in family.toml). Default: hand-documented anchors
    and tree links; DNA Painter paintings only when listed, so that by
    default they stay an independent check of the placement."""
    src = (cfg.get("phasing") or {}).get("anchors", ["documented", "tree"])
    bad = set(src) - set(assertions.ANCHOR_SOURCES)
    if bad:
        raise SystemExit(f"[phasing] anchors: unknown source(s) {sorted(bad)}; "
                         f"known: {sorted(assertions.ANCHOR_SOURCES)}")
    return list(src)
