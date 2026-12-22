"""Answers from public web services (Riksarkivet, Wikidata, geocoding), one
copy for every checkout and family on the machine: in the shared store's
`cache/` (docs/data.md), so a worktree starts with all that was fetched
before and what it fetches stays for the others.

    d = webcache.load(webcache.path("riksarkivet.json"))
    webcache.save(webcache.path("riksarkivet.json"), d)

Without a shared store, or a family.toml, the caches are in the repository's
`gazetteer/cache/`. A file the shared store lacks is read from there, so the
first save carries it over. Answers for private place strings are not here
but in the family's data folder (geocode_private.json).
"""
from __future__ import annotations

import json
import os
import tomllib
from pathlib import Path
from typing import Any

from sg.common import atomic
from sg.common.config import ROOT

REPO = ROOT / "gazetteer" / "cache"


def folder() -> Path:
    """The shared store's cache/, as the family's config names it (read
    here without config.load(): some tools need no family)."""
    p = Path(os.environ.get("FAMILY_CONFIG", ROOT / "family.toml"))
    if not p.exists():
        return REPO
    p = p.resolve()                 # a link in the repository, as in config.load
    shared = (tomllib.loads(p.read_text(encoding="utf-8")).get("shared") or {}).get("dir")
    return (p.parent / Path(shared).expanduser()).resolve() / "cache" if shared else REPO


def path(name: str) -> Path:
    """Where a cache is written."""
    return folder() / name


def find(p: Path) -> Path:
    """Where a cache is read: itself, else the repository's copy of it."""
    seed = REPO / p.name
    return seed if not p.exists() and p.parent == folder() and seed.exists() else p


def load(p: Path) -> dict[str, Any]:
    p = find(p)
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}


def save(p: Path, data: dict[str, Any], **dumps: Any) -> None:
    """Write the cache with the answers another session saved meanwhile
    kept (for one both have, ours), and only when that changes it."""
    disk = json.loads(p.read_text(encoding="utf-8")) if p.exists() else None
    merged = {**(disk or {}), **data}
    if merged == disk:
        return
    p.parent.mkdir(parents=True, exist_ok=True)
    atomic.write(p, json.dumps(merged, ensure_ascii=False, **dumps))
